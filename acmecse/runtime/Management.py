#
#	Management.py
#
#	(c) 2025 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
"""Management module for accessing and managing CSE internal functions.
"""
from __future__ import annotations

from typing import Generator, Optional, Tuple, TextIO, Callable, TYPE_CHECKING
import json, time, socket, platform, os, sys, datetime, threading, csv, io, inspect, hashlib, shutil, pathlib
from urllib.parse import urlparse

from ..etc.Constants import RuntimeConstants as RC, Constants as C
from ..etc.Types import CSEStatus, JSON, JSONLIST, ResourceTypes, resourceTypeDetails, AttributePolicy
from ..etc.Types import LogLevel, CSEType, RequestOptionality, BasicType, BindingType
from ..etc.DateUtils import fromISO8601Date, utcTime, utcDatetime, getResourceDate
from ..etc.IDUtils import isAbsolute, getSPFromID
from ..etc.ResponseStatusCodes import ResponseException
from ..helpers.TextTools import truncateMiddle
from ..helpers.DiskTools import diskUsage
from ..helpers.NetworkTools import getIPAddress
from ..helpers.BackgroundWorker import BackgroundWorkerPool
from ..resources.CSEBase import getCSE

from ..runtime.Configuration import Configuration
from ..runtime.Logging import Logging as L
from ..runtime.PluginSupport import pluginManager, requires, serviceClasses, Interceptor, eventManager, EventData
from ..runtime.InterceptorManager import Interceptor, interceptorManager, interceptorPluginMapping
from ..helpers.Singleton import Singleton

if TYPE_CHECKING:
	from ..resources.Resource import Resource
	from ..runtime.CredentialsManager import CredentialsManager
	from ..runtime.Storage import Storage
	from ..services.Dispatcher import Dispatcher
	from ..services.RequestManager import RequestManager
	from ..services.SecurityManager import SecurityManager
	from ..services.Validator import Validator

@requires(credentialsManager='acmecse.runtime.CredentialsManager')
@requires(storage='acmecse.runtime.Storage')
@requires(dispatcher='acmecse.services.Dispatcher')
@requires(requestManager='acmecse.services.RequestManager')
@requires(securityManager='acmecse.services.SecurityManager')
@requires(validator='acmecse.services.Validator')
@requires(cseForceShutdown='acmecse.runtime.CSE.forceShutdown')
@requires(cseReset='acmecse.runtime.CSE.resetCSE')
class ManagementSupport(metaclass=Singleton):
	"""	Management support class. Provides functions for accessing and managing CSE internal functions.
		Also provides functions for retrieving CSE status, statistics, and runtime information.
		The rich presentation of this information is done in `RichViews`.
	"""

	credentialsManager: CredentialsManager = None
	""" Injected CredentialsManager instance. """

	dispatcher: Dispatcher = None
	""" Injected Dispatcher instance. """

	requestManager: RequestManager = None
	""" Injected RequestManager instance. """

	securityManager: SecurityManager = None
	""" Injected SecurityManager instance. """

	storage: Storage = None
	"""	Injected Storage instance. """

	validator: Validator = None
	""" Injected Validator instance. """

	cseForceShutdown: Callable[[], None] = None
	""" Injected function to shutdown the CSE. """

	cseReset: Callable[[], None] = None
	""" Injected function to reset the CSE. """
	

	# TODO usual life cycle stuff

	#########################################################################
	#
	#	Log related functions
	#	

	def getLogGenerator(self) -> Generator[str, None, None]:
		""" Get a generator that yields log entries as strings.
		
			Returns:
				A generator that yields log entries as strings.
		"""

		def generate() -> Generator[str, None, None]:
			_rb = L.ringBufferHandler
			index = _rb.head	# get the current index of the ring buffer
			try:
				while True:
					if index != _rb.head:
						index = _rb.nextIndex(index)	# increment the index in a circular manner
						yield _rb.getLogEntryAsString(index) + '\n'
					else:
						time.sleep(0.0001)
			except GeneratorExit:
				# This exception happens after the next yield and the connection to the client is closed
				pass
		return generate()


	def getLoglevel(self) -> str:
		"""Get the current log level of the CSE.

			Returns:
				The current log level of the CSE.
		"""
		return L.logLevel.name


	def setLogLevel(self, level:str) -> str:
		"""Set the log level of the CSE.

			Args:
				level: The log level to set. Should be one of the Logging levels.

			Returns:
				A response indicating the result 
		"""
		try:
			newLevel = LogLevel[level.upper()]
			L.setLogLevel(newLevel)
			return newLevel.name
		except KeyError:
			return None


	#########################################################################
	#
	#	Registration related functions
	#	


	def refreshRegistrations(self) -> str:
		""" Force the CSE to immediately check the registrations with the remote registrar(s).

		This is useful for testing purposes, e.g. when the CSE is started and the registration is not done automatically.
		
		Returns:
			A message indicating the result of the registration.
		"""
		if pluginManager.remoteCSEManager is None:
			return 'RemoteCSEManager plugin is disabled, cannot refresh registrations'
		pluginManager.remoteCSEManager.checkConnectionsNow()
		return "Registration(s) refresh triggered."


	def getRegistrations(self) -> str:
		"""Get the current registration status of the CSE as a JSON string.

			Returns:
				The registration status of the CSE in JSON format.
		"""
		return json.dumps(self.getRegistrationStatus(), indent=4)


	def getRegistrationStatus(self) -> JSON:
		"""	Return the registration status of the CSE, and registrations of CSEs and AEs.

			Return:
				A JSON object with the registration status of the CSE, and registrations of CSEs and AEs.
		"""
		status:JSON = {
			'registrar': [],
			'spRegistrations': [],
			'registrees': [],
			'ae': []
		}

		# CSE registrations
		for csr in self.dispatcher.retrieveResourcesByType(ResourceTypes.CSR):
			_e = {
				'CSE-ID': csr.csi,
				'SP-ID': f'//{getSPFromID(csr.csi)}' if isAbsolute(csr.csi) else RC.cseSPid,
				'cseType': CSEType(csr.cst.value if isinstance(csr.cst, CSEType) else csr.cst).name,
				'resourceID': csr.ri,
				'resourceName': csr.rn,
				'supportedReleaseVersions': [] if not csr.srv else csr.srv,
				'requestReachable': csr.rr if csr.rr is not None else '',
				'pointsOfAccess': [] if csr.poa is None else csr.poa,
				'descendantCSEs': [] if csr.dcse is None else csr.dcse,
				'registeredSince': str(fromISO8601Date(csr.ct)),

			}
			if isAbsolute(csr.csi) and getSPFromID(csr.csi) != RC.cseSPIDSlashLess:
				status['spRegistrations'].append(_e)
			else:
				if pluginManager.remoteCSEManager is not None:
					if	pluginManager.remoteCSEManager.registrarConfig and \
						pluginManager.remoteCSEManager.registrarConfig._registrarCSEBaseResource and \
						csr.csi == pluginManager.remoteCSEManager.registrarConfig._registrarCSEBaseResource.csi:

						status['registrar'].append(_e)
					else:
						status['registrees'].append(_e)

		# AE registrations

		for ae in self.dispatcher.retrieveResourcesByType(ResourceTypes.AE):
			status['ae'].append({
				'AE-ID': ae.aei,
				'resourceID': ae.ri,
				'resourceName': ae.rn,
				'App-ID': ae.api,
				'requestReachable': ae.rr,
				'pointsOfAccess': [] if ae.poa is None else ae.poa,
				'registeredSince': str(fromISO8601Date(ae.ct)),
			})

		for n in ('registrar', 'spRegistrations', 'registrees', 'ae'):
			if len(status[n]) == 0:
				del status[n]
		
		return status


	#########################################################################
	#
	#	Requests related functions
	#	

	def getRequests(self) -> Generator[str, None, None]:
		"""Get the current requests of the CSE as a generator of JSON strings.

			Returns:
				A generator that yields JSON strings of the request."""

		def generate() -> Generator[str, None, None]:
			_rb = self.requestManager.requestRingBuffer
			index = _rb.head	# Ensure the ring buffer is initialized
			try:
				while True:
					if index != _rb.head:
						index = _rb.nextIndex(index)	# increment the index in a circular manner
						yield json.dumps(_rb[index], indent=4) + '\n'
					else:
						time.sleep(0.0001)
			except GeneratorExit:
				# This exception happens after the next yield and the connection to the client is closed
				pass

		return generate()


	def setRequestRecording(self, param:str) -> str:
		"""Enable or disable request recording.

			Args:
				param: The parameter to set. Should be 'enable' or 'disable'.
			
			Returns:
				The new status of the request recording.
		"""
		match param.lower():
			case 'enable' | 'on':
				L.isInfo and L.log('Enabling request recording')
				Configuration.cse_operation_requests_enable = True
				self.requestManager.enableRequestRecording = True
				return 'Request recording enabled'
			case 'disable' | 'off':
				L.isInfo and L.log('Disabling request recording')
				Configuration.cse_operation_requests_enable = False
				self.requestManager.enableRequestRecording = False
				return 'Request recording disabled'
			case 'status':
				return 'Request recording is ' + ('enabled' if Configuration.cse_operation_requests_enable else 'disabled')
			case _:
				return 'Invalid parameter. Use "enable", "disable", "status".'


	#########################################################################
	#
	#	Policies related functions
	#	

	def _handleAttributePolicy(self, rt: ResourceTypes|str|None, policy: AttributePolicy) -> JSON:
		"""	Handle an attribute policy and return a JSON representation of it.

			Args:

				policy: The attribute policy to handle.

			Returns:
				A JSON representation of the attribute policy.
		"""
		if isinstance(rt, ResourceTypes):
			_rtname = rt.typeShortname()
			if _rtname is None:
				_rtname = rt.name
		else:
			_rtname = str(rt)

		# Leave out the memberOf field if the resource type is None
		_p: JSON
		if rt is None:
			_p = {	'longName': policy.lname }
		else:
			_p = {	'memberOf': _rtname,
					'longName': policy.lname,
					}
			
		match policy.type:
			case BasicType.list | BasicType.listNE:
				match policy.ltype:
					case BasicType.complex:
						_p['type'] = f'list of {policy.lTypeName if policy.lTypeName else "N/A"}'
					case BasicType.enum:
						_p['type'] = f'list of enum of {policy.etype if policy.etype else "N/A"}'
					case _:
						_p['type'] = f'list of {policy.ltype.name if policy.ltype else "N/A"}'
				if policy.lSize is not None:
					_p['listSize'] = policy.lSize
			case BasicType.enum:
				_p['type'] = f'enum of {policy.etype if policy.etype else "N/A"}'
				_p['enumValues'] = policy.evalues if policy.evalues else None
			case BasicType.complex:
				_p['type'] = policy.typeName if policy.typeName else None
			case _:
				_p['type'] = policy.type.name

		_p.update({
				'cardinality': policy.cardinality.name,
				'optionalCreate': policy.optionalCreate.name,
				'optionalUpdate': policy.optionalUpdate.name,
				'optionalDiscovery': policy.optionalDiscovery.name,
				'announcement': policy.announcement.name,
				})
		if policy.releases is not None:
			_p['releases'] = policy.releases
		return _p


	def getAttributePolicies(self, filter: Optional[str] = None) -> str:
		"""Get the current attribute type policies of the CSE.

			Args:
				filter: An optional filter for the management command.

			Returns:
				The attribute type policies of the CSE in JSON format.
		"""
		result: JSON = {}
		_attributePolicies = self.validator.getAllAttributePolicies()
		_attrRTMap: JSON = {}
		_filter = filter.casefold() if filter else None

		# First we create a map of attribute names to their policies, grouped by resource type.
		for rt, attr in sorted(_attributePolicies.keys(), key=lambda x: x[1]):
			if attr not in _attrRTMap:
				_attrRTMap[attr] = []
			_attrRTMap[attr].append((rt, self.validator.getAttributePolicy(rt, attr)))

		# Itterate over the attribute names and their policies, and create a JSON object for each attribute.
		for attr, policies in _attrRTMap.items():
			_a: JSONLIST = []

			# Check for filter. If present, then attributes matching the filter are included,
			# and all others are skipped.

			for rt, policy in policies:

				if	_filter and \
					_filter not in attr.casefold() and \
					policy.lname and _filter not in policy.lname.casefold():
					continue

				_a.append(self._handleAttributePolicy(rt, policy))

			# Add only if there are policies for this attribute, otherwise skip it.
			if _a:
				result[attr] = _a
			
		return json.dumps(result, indent=4)


	def getFlexContainerPolicies(self, filter: Optional[str] = None) -> str:
		"""Get the current flexcontainer type policies of the CSE.

			Args:
				filter: An optional filter for the management command.

			Returns:
				The flexcontainer type policies of the CSE in JSON format.
		"""
		result: JSON = {}
		_fcntPolicies = self.validator.getAllFlexContainerSpecializations()
		_filter = filter.casefold() if filter else None

		for n in sorted(_fcntPolicies.keys()):
			_policy = _fcntPolicies[n]

			# Check for filter. If present, then resources matching the filter are included,
			# and all others are skipped.
			if	_filter and \
				_filter not in n.casefold() and \
				_filter not in _policy[0].casefold() and \
				_filter not in _policy[1].casefold():
					continue

			_f = {	'type': n,
					'longName': _policy[1],
					'containerDefinition': _policy[0],
					'attributes': { k: self._handleAttributePolicy(None, a) 
									for k, a in self.validator.getFlexContainerAttributesFor(n).items()
					},
					'childSpecializations': _policy[2]
			}
			
			result[n] = _f
		return json.dumps(result, indent=4)


	def getResourceTypePolicies(self, filter: Optional[str] = None) -> str:
		"""Get the current resource type policies of the CSE.

			Args:
				filter: An optional filter for the management command.

			Returns:
				The resource type policies of the CSE in JSON format.
		"""
		result: JSON = {}
		_types = sorted(resourceTypeDetails.keys())
		_filter = filter.casefold() if filter else None

		for t in _types:
			details = resourceTypeDetails[t]
			# inlcude only normal resource types, not internal ones
			if int(t) < 1 or int(t) >= 20001: # or details.isSpecializationBaseResource:
				continue

			# Check for filter. If present, then resources matching the filter are included,
			# and all others are skipped.
			if	_filter and \
				details.typeName and _filter not in details.typeName.casefold() and \
				details.fullName and _filter not in details.fullName.casefold() and \
				_filter != str(details.type):
				continue

			_t: JSON = {
				'name': details.typeName,
				'resourceType': details.type,
				'fullName': details.fullName,
			}
			if details.announcedType is not None:
				_t['announcedType'] =  f'{resourceTypeDetails[details.announcedType].typeName} ({details.announcedType if not details.isMgmtSpecialization else "10013"})'

			_t.update({	'isAnnouncedResource': details.isAnnouncedResource,
				'isSpecializationBaseResource': details.isSpecializationBaseResource,
				'isMgmtSpecialization': details.isMgmtSpecialization,
			})
			if details.isMgmtSpecialization:
				_t['mgmtType'] = details.mgmtType

			_t.update({
				'isInstanceResource': details.isInstanceResource,
				'isContainer': details.isContainer,
				'isRequestCreatable': details.isRequestCreatable,
				'isRequestUpdatable': details.isRequestUpdatable,
				'isRequestDeletable': details.isRequestDeletable,
				'isNotifiable': details.isNotifiable,
				'inheritACP': details.inheritACP,
				'attributes': [ { 'shortName': attr, 
								  'longName': self.validator.getAttributePoliciesByName(attr)[0].lname } 
				   				for attr in details.attributes ]
								if details.attributes else [],
				'childResourceTypes': [ { 'resourceType': crt if crt > 0 else f'N/A', 
							 			   'name': resourceTypeDetails[crt].fullName }
										 for crt in sorted(details.childResourceTypes) ] 
										 if details.childResourceTypes else [],
			})

			result[details.typeName] = _t
		return json.dumps(result, indent=4)


	#########################################################################
	#
	#	General status related functions
	#	

	def getCSEStatus(self) -> str:
		"""Get the current status of the CSE.

			Returns:
				The status of the CSE in JSON format.
		"""
		if (d := self.getCSEStatusAsDict()) is None:
			d = { 'debug': 'Statistics not available' }
		return json.dumps(d, indent=4)


	def getCSEStatusAsDict(self) -> JSON:
		"""	Get the status, statistics, and runtime information of the CSE.

			Return:
				Status as JSON object.
		"""
		try:
			csebase = getCSE()
			try:
				status:JSON = pluginManager.statistics.statsAsDict() # type: ignore [attr-defined]
			except AttributeError as e:
				status = {
					'resources': {},
					'logging': {},
					'operations': {},
				}
				# For example if statistics plugin is not loaded 
				# return None

			status.update({
				'cse': {
					'Type': RC.cseType.name,
					'CSE-ID': RC.cseCsi,
					'CSE-RN': RC.cseRn,
					'SP-ID': csebase.spid if csebase and csebase.spid else RC.cseSPid,
					'IN-CSE-ID': csebase.ici if csebase and csebase.ici else '',
					'M2M-Ext-ID': csebase.mei if csebase and csebase.mei else '',
					'Trigger-Recipient-ID': csebase.tri if csebase and csebase.tri else '',
				},
				'network': {
					'hostname': socket.gethostname(),
					'ipaddress': getIPAddress(),
					'POA': RC.csePOA,
				},
			})

			status['resources'].update({
				'AE': (_cAE := self.dispatcher.countResources(ResourceTypes.AE)),
				'ACP':(_cACP := self.dispatcher.countResources(ResourceTypes.ACP)),
				'ACTR': (_cACTR := self.dispatcher.countResources(ResourceTypes.ACTR)),
				'ALST': (_cALST := self.dispatcher.countResources(ResourceTypes.ALST)),
				'CB': (_cCB := self.dispatcher.countResources(ResourceTypes.CSEBase)),
				'CIN': (_cCIN := self.dispatcher.countResources(ResourceTypes.CIN)),
				'CNT': (_cCNT := self.dispatcher.countResources(ResourceTypes.CNT)),
				'CRS': (_cCRS := self.dispatcher.countResources(ResourceTypes.CRS)),
				'CSR': (_cCSR := self.dispatcher.countResources(ResourceTypes.CSR)),
				'DAC': (_cDAC := self.dispatcher.countResources(ResourceTypes.DAC)),
				'DEPR': (_cDEPR := self.dispatcher.countResources(ResourceTypes.DEPR)),
				'FCNT': (_cFCNT := self.dispatcher.countResources(ResourceTypes.FCNT)),
				'FCI': (_cFCI := self.dispatcher.countResources(ResourceTypes.FCI)),
				'GRP': (_cGRP := self.dispatcher.countResources(ResourceTypes.GRP)),
				'LCP': (_cLCP := self.dispatcher.countResources(ResourceTypes.LCP)),
				'MGMTOBJ': (_cMGMTOBJ := self.dispatcher.countResources(ResourceTypes.MGMTOBJ)),
				'NOD': (_cNOD := self.dispatcher.countResources(ResourceTypes.NOD)),
				'NTP': (_cNTP := self.dispatcher.countResources(ResourceTypes.NTP)),
				'NTPR': (_cNTPR := self.dispatcher.countResources(ResourceTypes.NTPR)),
				'PCH': (_cPCH := self.dispatcher.countResources(ResourceTypes.PCH)),
				'PDR': (_cPDR := self.dispatcher.countResources(ResourceTypes.PDR)),
				'REQ': (_cREQ := self.dispatcher.countResources(ResourceTypes.REQ)),
				'SCH': (_cSCH := self.dispatcher.countResources(ResourceTypes.SCH)),
				'SMD': (_cSMD := self.dispatcher.countResources(ResourceTypes.SMD)),
				'SUB': (_cSUB := self.dispatcher.countResources(ResourceTypes.SUB)),
				'TGR': (_cTGR := self.dispatcher.countResources(ResourceTypes.TGR)),
				'TS': (_cTS := self.dispatcher.countResources(ResourceTypes.TS)),
				'TSB': (_cTSB := self.dispatcher.countResources(ResourceTypes.TSB)),
				'TSI': (_cTSI := self.dispatcher.countResources(ResourceTypes.TSI)),
				'total': _cAE + _cACP + _cACTR + _cALST + _cCB + _cCIN + _cCNT + _cCRS + _cCSR + _cDEPR + _cFCNT + _cFCI + _cGRP + _cLCP + _cMGMTOBJ + _cNOD + _cNTP + _cNTPR + _cPCH + _cPDR + _cREQ + _cSCH + _cSMD + _cSUB + _cTGR + _cTS + _cTSB + _cTSI
			})

			status['runtime'] = {
				'version': C.version,
				'startTime': str(datetime.datetime.fromtimestamp(int(RC.startupTime), tz=None)) if RC.startupTime else None,	# Not set before the CSE is running
				'currentTime': str(utcDatetime()).split('.')[0],
				'uptime': str(datetime.timedelta(seconds=int(utcTime() - int(RC.startupTime)))) if RC.startupTime else None,
				'localTime': str(datetime.datetime.now()).split('.')[0],
				'platform': platform.platform(terse=True) + ' (' + platform.machine() + ')',
				'pythonVersion': f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}',
				'cwd': os.getcwd(),
				'baseDirectory': str(Configuration.baseDirectory),
				'configFile': str(Configuration.configfile) if Configuration.configfile else 'Zookeeper (' + Configuration._args_zkHost + ' - ' + Configuration._args_zkRoot + ')' if Configuration._args_zkHost else 'Unknown',
				'database': {
					'type': Configuration.database_type,
				},
				'load': os.getloadavg() if hasattr(os, 'getloadavg') else [],
				'threads': {
					'running': BackgroundWorkerPool.countJobs()[0],
					'paused': BackgroundWorkerPool.countJobs()[1],
					'native': threading.active_count(),
				},
				'workers': [ {
								'name': w.name,
								'type': 'Actor' if w.maxCount == 1 else 'Worker',
								'interval': float(w.interval) if w.interval > 0.0 else None,
								'runs': w.numberOfRuns if w.interval > 0.0 else None,
							}
							for w in sorted(BackgroundWorkerPool.backgroundWorkers.values(), key = lambda w: w.name.lower()) 
				],
				'uis': {
					'headless': Configuration.console_headless,
					'console': Configuration.console_type,
					'textUI': Configuration.textui_enable if Configuration.textui_enable is not None else False,	# textUI_enable could be None
					'webUI': Configuration.webui_enable if Configuration.webui_enable else False,	# webui_enable could be None
				},
				'numberOfPlugins': len(pluginManager.plugins),
				'numberOfPythonModules': len(sys.modules),
			}
			status['logging'].update({
					'level': L.logLevel.name,
			})
			
			# Add the database type and configuration
			match Configuration.database_type:
				case 'tinydb':
					status['runtime']['database']['tinydb'] = {
						'path': f'./{os.path.relpath(Configuration.database_tinydb_path, Configuration.baseDirectory)}',
					} 
				case 'postgresql':
					status['runtime']['database']['postgresql'] = {
						'host': f'{Configuration.database_postgresql_host}:{Configuration.database_postgresql_port}',
						'role': Configuration.database_postgresql_role,
						'database': Configuration.database_postgresql_database,
						'schema': Configuration.database_postgresql_schema,
					}

			# Add the free space of the volumes that hold the CSE's directories
			status['runtime']['storage'] = self.getStorageUsage()

			return status

		except AttributeError as e:
			L.logErr(f'Error getting CSE status: {e}')
			return None


	def getStorageUsage(self) -> list[JSON]:
		"""	Get the disk usage of the volumes that hold the CSE's directories: the database, the database backups,
			the log files, and the runtime directory (which holds the configuration file, the configuration backups,
			and temporary files such as exports).

			Only the directories that the current configuration uses are included: the database directory only
			for TinyDB, the backup directory only for TinyDB and if backups are enabled, and the log directory
			only if file logging is enabled. The runtime directory is always included.

			Directories on the same volume are combined into one entry, so that each volume is listed and measured
			only once. A directory that does not exist (yet) is measured at its nearest existing parent directory.

			Return:
				A list of volume entries, one per volume. Each entry contains *mountPoint*, the mount point of the
				volume (e.g. */* on Linux and macOS, or the drive root on Windows), *directories*, a dictionary that maps
				the directory names (*database*, *backup*, *log*, *runtime*) to their absolute paths, and the sizes *total*,
				*used* and *free* in bytes, and *percentFree*. If the usage of a volume cannot be determined then the
				entry contains an *error* field with the reason instead of the mount point and the sizes. The list is empty if
				no directory is used.
		"""
		directories:dict[str, str] = {}
		if Configuration.database_type == 'tinydb':
			directories['database'] = Configuration.database_tinydb_path
			if Configuration.database_backupCount > 0:
				directories['backup'] = Configuration.database_backupPath
		if Configuration.logging_enableFileLogging:
			directories['log'] = Configuration.logging_path
		if Configuration.baseDirectory:
			directories['runtime'] = str(Configuration.baseDirectory)

		volumes:dict[int|str, JSON] = {}
		for name, path in directories.items():
			if not path:
				continue
			directory = pathlib.Path(path).absolute()

			# Find the nearest existing directory. The root directory always exists.
			existing = directory
			while not existing.exists() and existing != existing.parent:
				existing = existing.parent

			try:
				key:int|str = existing.stat().st_dev	# The device ID identifies the volume
				if key not in volumes:
					usage = diskUsage(existing)
					volumes[key] = {
						'mountPoint': usage.mountPoint,
						'directories': {},
						'total': usage.total,
						'used': usage.used,
						'free': usage.free,
						'percentFree': round(usage.free / usage.total * 100, 1) if usage.total else 0.0,
					}
			except OSError as e:
				# Only debug, because this may be called periodically. The error is returned in the entry.
				L.isDebug and L.logDebug(f'Cannot determine the disk usage of: {directory}: {e}')
				key = str(directory)
				volumes[key] = {
					'directories': {},
					'error': str(e),
				}
			volumes[key]['directories'][name] = str(directory)

		return list(volumes.values())


	#########################################################################
	#
	#	Structure ouutput
	#

	def getStructurePuml(self, maxLevel: Optional[int] = 0) -> str:
		"""	This function will generate a PlanUML graph of a CSE's structure, including:
				- The CSE, Type, http, port
				- The CSE's resource tree
				- The Registrar CSE (if any)
				- A list of descendant CSE's (if any)
			
			This function calls itself recursively to generate the tree structure.
			
			Args:
				maxLevel:	The maximum level of the tree to print. 0 means all levels.
			
			Return:
				The PlanUML graph as a string.
		"""

		def getChildren(res:Resource, level:int) -> str:
			""" Find and print the children in the tree structure. """
			result = ''
			if maxLevel > 0 and level == maxLevel:
				return result
			chs = self.dispatcher.retrieveDirectChildResources(res.ri)
			for ch in chs:
				result += ' ' * 2 * level + f'|_ {ch.rn} <color:grey>< {ResourceTypes(ch.ty).typeShortname()} ></color>\n'
				result += getChildren(ch, level+1)
			return result

		result = """@startuml
!define lightgrey eeeeee
skinparam defaultTextAlignment center
skinparam note {
BorderColor grey
backgroundColor lightgrey
RoundCorner 25
TextAlignment left
FontSize 10
}
skinparam rectangle {
Shadowing<< CSE >> false
bordercolor<< CSE >> #cccccc
}
skinparam linetype ortho
"""

		# Own CSE node & http interface
		result += 'rectangle << CSE >> {\n'
		address = urlparse(Configuration.http_address)
		(ip, _) = tuple(address.netloc.split(':'))
		result += f'node CSE as "<color:green>{RC.cseCsi[1:]}</color> ({RC.cseType.name})\\n{ip}" #white\n'

		# Own http interface
		http = 'https' if Configuration.http_security_useTLS else 'http'
		result += f'interface "{http}\\n{Configuration.http_port}" as http_own #white\n'

		# MQTT broker connection
		if Configuration.mqtt_enable:
			mqtt = 'mqtts' if Configuration.mqtt_security_useTLS else 'mqtt'
			result += f'interface "{mqtt}\\n{mqtt}://{Configuration.mqtt_address}:{Configuration.mqtt_port}" as mqtt_own #white\n'
		
		# Own CoAP interface
		if Configuration.coap_enable:
			result += f'interface "coap\\n{Configuration.coap_port}" as coap_own #white\n'

		# Own WS interface
		if Configuration.websocket_enable:
			ws = 'wss' if Configuration.websocket_security_useTLS else 'ws'
			result += f'interface "{ws}\\n{Configuration.websocket_port}" as ws_own #white\n'

		# Build Resource Tree
		result += 'note left of CSE\n'
		result += '**Resource Tree**\n\n'
		cse = getCSE()
		result += f'{cse.rn}\n'
		result += getChildren(cse, 0)
		result += 'end note\n'

		# Build Own
		result += 'http_own -[norank]- [CSE] #lightblue\n'
		if Configuration.mqtt_enable:
			result += 'mqtt_own -[norank]- [CSE] #lightblue\n'
		if Configuration.coap_enable:
			result += 'coap_own -[norank]- [CSE] #lightblue\n'
		if Configuration.websocket_enable:
			result += 'ws_own -[norank]- [CSE] #lightblue\n'
		result += '}\n' # rectangle

		# Has parent Registrar CSE?
		if len(Configuration.cse_registrars) > 0:
			for index, registrar in enumerate(Configuration.cse_registrars.values()):
				registrarCSE = registrar._registrarCSEBaseResource
				bg = 'white' if registrarCSE else 'lightgrey'
				color = 'green' if registrarCSE else 'black'
				address = urlparse(registrar.address)
				(ip, port) = tuple(address.netloc.split(':'))
				registrarType = CSEType(registrarCSE.cst).name if registrarCSE else '???'
				result += f'cloud PARENT_{index} as "<color:{color}>{registrar.cseID[1:] if registrar.spID != RC.cseSPid else registrar.spID + registrar.cseID}</color> ({registrarType})\\n{registrar.address}" #{bg}\n'
				result += f'CSE -UP- PARENT_{index}\n'

		
		# Has CSE descendants?
		if RC.cseType != CSEType.ASN:
			cnt = 0
			connections = {}
			if pluginManager.remoteCSEManager is not None:
				for desc in pluginManager.remoteCSEManager.descendantCSR.keys():
					csi = desc[1:]
					(csr, atCsi) = pluginManager.remoteCSEManager.descendantCSR[desc]
					poa = f'\\n{csr.poa}' if csr else ''
					typeShortname = f' ({CSEType(csr.cst).name})' if csr and csr.cst else ''
					shape = 'node' if csr else 'rectangle'
					result += f'{shape} d{cnt} as "<color:green>{csi}</color>{typeShortname}{poa}" #white\n'
					connections[desc] = (cnt, atCsi)
					cnt += 1
			
			for key in connections.keys():
				connection = connections[key]
				nodeNr = connection[0]
				atCsi = connection[1]
				if atCsi == RC.cseCsi:
					result += f'd{nodeNr} -UP- CSE\n'
				else:
					if atCsi in connections:
						subcon = connections[atCsi]
						result += f'd{connection[0]} -UP- d{subcon[0]}\n'

		# end
		result += '@enduml'
		return result


	#########################################################################
	#
	#	Plugin, Interceptors and service related functions
	#	

	def getPlugins(self) -> str:
		"""Get the current loaded plugins of the CSE.

			Returns:
				The loaded plugins of the CSE in JSON format.
		"""
		dg = pluginManager.dependencyGraph()
		dgp = pluginManager.dependencyGraphProvidedInstances()
		try:

			return json.dumps(
				{ 	'unloadedPlugins': sorted(pluginManager.unloadedPlugins, key=lambda p: p.lower()),
					
					'loadedPlugins': sorted([ {
						'module': p.name,
						'class': p.instance.__class__.__name__,
						'instanceName': p.instanceAttributeName,
						'filename': p.fileName,
						'dependencies': [{	('module' if not pluginManager.isProvidedFunction(d.pluginName) else 'function'): d.pluginName, 
											'class': pluginManager.plugins[d.pluginName].pluginClass.__name__ if d.pluginName in pluginManager.plugins else None,
											'attribute': d.attributeName, 
											'required': d.required, 
											'resolved': d.resolved,
											'provided': d.provided,
										}
										for d in dg.get(p.name, [])],
						'requiredBy':	[{	'module': k,
											'class': d.className,
											'attribute': d.attributeName, 
											'required': d.required, 
											'resolved': d.resolved,
										} 
										for k, deps in dg.items() 
											for d in deps if d.pluginName == p.name],
						'priority': p.priority,
						'tags': p.tags,
						'callbacks': [
							name for name, method in (
								('init', p.initMethod),
								('finish', p.finishMethod),
								('start', p.startMethod),
								('stop', p.stopMethod),
								('restart', p.restartMethod),
								('pause', p.pauseMethod),
								('unpause', p.unpauseMethod),
								('configure', p.configureMethod),
								('validate', p.validateMethod),
								('onResolved', p.onResolvedMethod),
								('onUnresolved', p.onUnresolvedMethod),
						) if method is not None],
						'handledEvents': sorted([ event.name
								for _, method in inspect.getmembers(p.instance, predicate=inspect.ismethod) 
								if hasattr(method.__func__, '_onEvents') and method.__func__._onEvents
								for event in method.__func__._onEvents
						]),
						'isInterceptor': isinstance(p.instance, Interceptor),
						'noRestartWhilePaused': p.noRestartWhilePaused,
						'state': p.state.name,
						'doc': p.doc,
					}
					for p in pluginManager.plugins.values()
					], key=lambda p: p['module'].lower()),
				
					'providedDependencies': sorted([ {
						('class' if not moduleName[1] else 'function'): moduleName[0],
						'providedTo': sorted([
								{	'class': f'{mod}.{cls}', 
									'attribute': attr
								} 
								for mod, cls, attr in instances
							], key=lambda d: d['class'].lower())	# type: ignore[index]
						}		
						for moduleName, instances in dgp.items()
					], 
					key=lambda d: d['class'].lower() if 'class' in d else d['function'].lower())

				}, indent=4)
		except Exception as e:
			import traceback
			traceback.print_exc()
			return None


	systemPluginPrefix = 'acmecse.plugins.'
	"""	Package prefix of the plugins that are part of the CSE. """

	userPluginPrefix = 'plugins.'
	"""	Package prefix of the user-provided plugins, loaded from the "plugins" directory in the base directory. """


	def getPluginStatus(self) -> list[JSON]:
		"""	Get a reduced overview of all plugins and their states, including
			plugins that are disabled by the configuration.

			Return:
				A list of dictionaries, one per plugin. System plugins come before
				user-provided plugins. Within each group, enabled plugins are sorted
				by name, followed by the disabled plugins.
		"""

		def _isSystem(name: str) -> bool:
			return name.startswith(self.systemPluginPrefix)

		def _names(values: frozenset) -> list[str]:
			# The ALL value is listed first, the rest sorted by name
			return sorted((v.name for v in values), key=lambda n: (n != 'ALL', n))

		# Collect the triggers (the registered @intercept handlers) of the interceptor plugins
		triggers: dict[str, list[JSON]] = {}
		for handler in interceptorManager._registry:
			triggers.setdefault(interceptorPluginMapping.get(handler.func), []).append({
				'function': handler.func.__name__,
				'phase': _names(handler.phase),
				'operation': _names(handler.operation),
				'resourceTypes': _names(handler.resource),
				'priority': handler.priority,
			})

		result: list[JSON] = [
			{	'name': p.name,
				'system': _isSystem(p.name),
				'state': p.state.name if p.state else 'UNKNOWN',
				'priority': p.priority,
				'tags': p.tags or [],
				'interceptor': isinstance(p.instance, Interceptor),
				'triggers': sorted(triggers.get(p.name, []), key=lambda t: t['priority']),
			}
			for p in pluginManager.plugins.values()
		]
		result += [
			{	'name': name,
				'system': _isSystem(name),
				'state': 'DISABLED',
				'priority': None,
				'tags': [],
				'interceptor': False,
				'triggers': [],
			}
			for name in pluginManager.unloadedPlugins
		]
		return sorted(result, key=lambda p: (not p['system'], p['state'] == 'DISABLED', p['name'].lower()))


	def getInterceptors(self) -> str:
		"""Get the current registered interceptors of the CSE.

			Returns:
				The registered interceptors of the CSE in JSON format.
		"""
		return json.dumps([
			{	'plugin': interceptorPluginMapping.get(i.func),
				'function': i.func.__name__,
				'doc': i.func.__doc__.splitlines()[0].strip() if i.func.__doc__ else '',
				'phase': [p.name for p in i.phase],
				'operation': [o.name for o in i.operation],
				'resourceTypes': [r.name if r else 'ALL' for r in i.resource],
				'priority': i.priority,
			}
			for i in interceptorManager._registry

		], indent=4)


	def getServices(self) -> str:
			"""Get the current registered services and their endpoints of the CSE.

				Returns:
					The registered services and their endpoints of the CSE in JSON format.
			"""
			return json.dumps(
				{ 	name: {
						'endpoints': [{
							'name': endpointName,
							'function': functionName,
							'signature': str(inspect.signature(getattr(endpoints, functionName)))
						}
						for endpointName, functionName in getattr(endpoints, "_pm_endpointMap", {}).items()
						]
					} 
					for name, endpoints in serviceClasses.items()
					if name != 'acmecse.runtime.PluginSupport.ServicePlugin'	# Ignore a helper class that is not a real service
				}, indent=4)


	#########################################################################
	#
	#	Export functions
	#

	def doExportResource(self, ri: str, withChildResources: Optional[bool] = False) -> Tuple[int, str]:
		"""	Export a resource and its children to the tmp directory as a shell script with curl commands.

			Args:
				ri: Resource ID of the resource to export.
				withChildResources: If *True*, also export child resources.

			Return:
				Tuple with the number of resources exported, and the filename of the exported file.
		"""
		try:

			if withChildResources:
				resdis = self.dispatcher.discoverResources(ri, originator=RC.cseOriginator)
				# insert the parent resource at the beginning of the list
				resdis.insert(0, self.dispatcher.retrieveResource(ri))
			else:
				resdis = [self.dispatcher.retrieveResource(ri)]

			# Counter for the number of resources exported
			count = 0

			# Create a temporary directory for the export
			outdir = f'{Configuration.baseDirectory}/tmp'
			os.makedirs(outdir, exist_ok = True)

			filename = f'export-{getResourceDate().rsplit(",", 1)[0]}.sh'
			path = f'{outdir}/{filename}'
			cseUrl = Configuration.http_address
			with open(path, 'w') as f:

				# Write shell file header
				f.write(f'''\
#!/bin/bash
# Exported {ri} from {RC.cseRi} at {getResourceDate()}

cseURL={cseUrl}

function uniqueNumber() {{
	unique_number=""
	for i in {{1..10}}
	do
		unique_number+=$RANDOM
	done
	unique_number=${{unique_number:0:10}}
	echo "$unique_number"
}}

function createResource() {{
	printf '\\nCreating child resource under %s\\n' $cseURL/$4
	printf 'Result: '		  
	curl -X POST -H "X-M2M-Origin: $1" -H "X-M2M-RVI: {RC.releaseVersion}" -H "X-M2M-RI: $(uniqueNumber)" -H "Content-Type: application/json;ty=$2" -d "$3" $cseURL/$4
	printf '\\n'
}}
			
''')

				# Write createResource commands for all resources
				for r in resdis:
					typeShortname = r.typeShortname
					attributes = {}
					for attr in r.attributeNames():
						policy = self.validator.getAttributePolicy(r.ty, attr)
						if policy.optionalCreate != RequestOptionality.NP:
							attributes[attr] = r[attr]
					
					# Special handling for some attributes
					if 'et' in attributes:
						del attributes['et']

					attributes = { typeShortname : attributes }
					parentSrn = r.getSrn().rsplit('/', 1)[0]
					# f.write(f'createResource {r.getOriginator()} {r.ty} \'{json.dumps(attributes).replace("\'", "\\\'")}\' \'{parentSrn}\'\n')
					f.write('createResource ' + r.getOriginator() + ' ' + str(r.ty) +' \'' + json.dumps(attributes).replace("\'", "\\\'") + '\' \'' + parentSrn + '\'\n')
					count += 1
			L.console(f'Exported {count} resource(s) to {path}')

		except ResponseException as e:
			L.console(e.dbg, isError = True)
			return 0, e.dbg
		
		return count, f'tmp/{filename}'


	def doExportInstances(self, ri: str, asString: Optional[bool] = False) -> Tuple[int, str]:
		"""	Export instances of a container resource to a CSV file in the tmp directory, or return as a string.

			Args:
				ri: Resource ID of the container resource.
				asString: Return the CSV string instead of writing to a file.

			Return:
				Tuple with the number of instances exported, and the filename of the exported file or the CSV string.

		"""
		_instanceMapping = {
			ResourceTypes.CNT: ResourceTypes.CIN,
			ResourceTypes.CNTAnnc: ResourceTypes.CINAnnc,
			ResourceTypes.FCNT: ResourceTypes.FCI,
			ResourceTypes.TS: ResourceTypes.TSI,
			ResourceTypes.TSAnnc: ResourceTypes.TSIAnnc
		}

		count:int = 0

		def _writeTo(f: TextIO, instances: list[Resource]) -> None:
			nonlocal count

			writer = csv.writer(f)
			# Write CIN and TSI instances
			writer.writerow(['ri', 'st', 'ct', 'con', 'cnf', 'structured_resource_identifier'])
			for instance in instances:
				writer.writerow([instance.ri, instance.st, instance.ct, instance.con, instance.cnf, instance.getSrn()])
				count += 1


		try:
			L.console('Export Instance Resources', isHeader=True)
			container = self.dispatcher.retrieveResource(ri)
			if container.ty in [ResourceTypes.FCNT, ResourceTypes.FCNTAnnc]:
				# TODO FCNT export not supported at the moment
				return 0, L.console(f'Export of FCNT {ri} not supported', isError=True)

			if not ResourceTypes.isContainerResource(container.ty):
				return 0, L.console(f'{ri} is not a container resource', isError=True)
			if not (instances := self.dispatcher.retrieveDirectChildResources(ri, _instanceMapping[container.ty])):
				L.console(f'No instances found under {ri}', isError=True)
				return 0, f'No instances found under {ri}'

			else:
				if not asString:
					# Create a temporary directory for the export
					outdir = f'{Configuration.baseDirectory}/tmp'
					os.makedirs(outdir, exist_ok=True)

					# get the filename and open the file for writing
					filename = f'instances-{getResourceDate().rsplit(",", 1)[0]}.csv'
					path = f'{outdir}/{filename}'
					with open(path, 'w') as f:
						_writeTo(f, instances)
					L.console(f'Exported {count} instances to {filename}')
					return count, f'tmp/{filename}'
				
				# return the CSV string
				else:
					with io.StringIO() as csvString:
						_writeTo(csvString, instances)
						return count, csvString.getvalue()
		except Exception as e:
			if hasattr(e, 'dbg'):
				L.console(e.dbg, isError=True)
				return 0, e.dbg
			else:
				L.console(str(e), isError=True)
				return 0, str(e)
		

	#########################################################################
	#
	#	Management functions
	#	


	def getConfig(self) -> str:
		"""Get the current configuration of the CSE as a JSON string.

			Returns:
				The configuration of the CSE in JSON format.
		"""
		return json.dumps(Configuration.all(), indent=4)


	def uploadConfigFile(self, content: str, occasion: str = 'upload') -> str:
		"""	Replace the CSE's configuration file with the given content.

			The current configuration file is kept as the newest of the rotated backups, and the hash of the new
			content is recorded, so that `Configuration._tryConfigFallback()` can fall back to a backup if the
			new file fails to load at the next startup.

			If the backup fails, the *backupFailed* event is raised, and the configuration file is not replaced.

			Args:
				content: The new configuration file content.
				occasion: Why the configuration file is replaced: *upload* or *restore*. This is passed to the
					*backupFailed* event.

			Returns:
				A JSON string with a success message.

			Raises:
				Exception: If the backup or the configuration file could not be written.
		"""
		backupDir = Configuration.configBackupDirectory()
		if (count := Configuration.cse_operation_startup_configBackupCount) == 0:
			# Backups are disabled: remove this configuration file's backups, and the parent directory if empty
			shutil.rmtree(backupDir, ignore_errors = True)
			try:
				backupDir.parent.rmdir()
			except OSError:	# Not empty (other configuration files' backups) or doesn't exist
				pass
		else:
			try:
				os.makedirs(backupDir, exist_ok = True)

				# Remove the oldest backup, and all beyond the limit in case configBackupCount was lowered.
				# Then rotate the backups. config-1.ini is the newest one
				for backupFile in backupDir.glob(C.configBackupFile.format('*')):
					if self._configBackupNumber(backupFile) >= count:
						backupFile.unlink()
				for i in range(count - 1, 0, -1):
					if (backupFile := backupDir / C.configBackupFile.format(i)).exists():
						backupFile.replace(backupDir / C.configBackupFile.format(i + 1))
				if os.path.exists(Configuration.configfile):
					shutil.copyfile(Configuration.configfile, backupDir / C.configBackupFile.format(1))

				# Record the hash of the uploaded content. Only this exact file may be replaced by a backup at startup.
				with open(backupDir / C.configBackupStateFile, 'w', encoding = 'utf-8') as f:
					json.dump({	'lastUploadHash': hashlib.sha256(content.encode('utf-8')).hexdigest(),
								'lastUploadTime': utcDatetime().isoformat() }, f, indent = 4)
			except Exception as e:
				eventManager.backupFailed(EventData(payload={	# type: ignore [attr-defined]
					'type': 'configuration',
					'occasion': occasion,
					'directory': str(backupDir.absolute()),
					'error': str(e),
					'timestamp': utcTime(),
				}))
				raise

		# newline='' so that the bytes on disk match the recorded hash on every OS
		with open(Configuration.configfile, 'w', encoding = 'utf-8', newline = '') as f:
			f.write(content)
		return '{ "message": "Configuration file uploaded successfully. Don\'t forget to restart the CSE for changes to take effect." }'


	@staticmethod
	def _configBackupNumber(path: pathlib.Path) -> int:
		"""	Return the number of a numbered configuration file backup, e.g. 3 for *config-3.ini*.

			Args:
				path: The path of the backup file.

			Returns:
				The backup number, or 0 if the file name doesn't contain a number.
		"""
		n = path.stem.rsplit('-', 1)[-1]
		return int(n) if n.isdigit() else 0


	def getConfigBackups(self) -> str:
		"""	Get information about the backups of the current configuration file.

			Returns:
				A JSON string with the backup directory, the last upload time, the fallback status, and the
				backup and broken files.
		"""
		backupDir = Configuration.configBackupDirectory()

		def _fileInfo(path: pathlib.Path) -> JSON:
			st = path.stat()
			return { 'name': path.name,
					 'size': st.st_size,
					 'modified': datetime.datetime.fromtimestamp(st.st_mtime, tz = datetime.timezone.utc).isoformat() }

		try:
			lastUploadTime = json.loads((backupDir / C.configBackupStateFile).read_text(encoding = 'utf-8')).get('lastUploadTime')
		except Exception:	# No upload yet, or no readable state
			lastUploadTime = None

		# Sort numerically, so that config-10.ini comes after config-9.ini
		backups = sorted(backupDir.glob(C.configBackupFile.format('*')), key = self._configBackupNumber)
		return json.dumps({ 'directory': str(backupDir),
							'backupCount': Configuration.cse_operation_startup_configBackupCount,
							'lastUploadTime': lastUploadTime,
							'fallbackActive': Configuration._usingFallbackConfig,
							'fallbackInfo': Configuration._fallbackInfo,
							'backups': [ _fileInfo(p) for p in backups ],
							'broken': [ _fileInfo(p) for p in sorted(backupDir.glob('broken-*.ini')) ] },
						  indent = 4)


	def getConfigBackupFile(self, number: str) -> Optional[str]:
		"""	Get the content of a numbered configuration file backup.

			Args:
				number: The number of the backup, as in *config-<number>.ini*. 1 is the newest backup.

			Returns:
				The content of the backup file, or None if *number* is not a positive integer or the backup does not exist.
		"""
		if not number.isdigit() or int(number) < 1:	# Only plain numbers, so that no other file can be accessed
			return None
		try:
			return (Configuration.configBackupDirectory() / C.configBackupFile.format(int(number))).read_text(encoding = 'utf-8')
		except FileNotFoundError:
			return None


	def restoreConfigBackup(self, number: str) -> Optional[str]:
		"""	Restore a numbered configuration file backup as the current configuration file.

			This works like an upload of the backup's content: the current configuration file becomes
			the newest backup, and the fallback still applies if the restored file fails to load.

			Args:
				number: The number of the backup, as in *config-<number>.ini*. 1 is the newest backup.

			Returns:
				A JSON string with a success message, or None if the backup does not exist.
		"""
		# Read the content before uploading, because the upload renumbers the backups
		if (content := self.getConfigBackupFile(number)) is None:
			return None
		self.uploadConfigFile(content, 'restore')
		return f'{{ "message": "Configuration file backup {number} restored successfully. Don\'t forget to restart the CSE for changes to take effect." }}'


	def resetCSE(self) -> None:
		"""Reset the CSE to its initial state.
		"""
		self.cseReset()


	def restartCSE(self) -> None:
		"""Restart the CSE.

			This is done by setting the CSE status to SHUTTINGDOWNRESTART and calling the forceShutdown method.
		"""
		RC.cseStatus = CSEStatus.SHUTTINGDOWNRESTART
		self.cseForceShutdown()	# This might not return (e.g. under Windows)


	def shutdownCSE(self) -> None:
		"""Shutdown the CSE.
		"""
		self.cseForceShutdown()	# This might not return (e.g. under Windows)


	#########################################################################
	#
	#	Credential functions
	#	

	def reloadCredentials(self) -> str:
		"""Reload the credentials from the credential storage.
		"""
		try:
			self.securityManager.initAuthInformation()
			return 'Credentials reloaded successfully'
		except Exception as e:
			return 'Error reloading credentials: ' + str(e)


	def  _checkBindingPlugins(self, ty: BindingType) -> Optional[str]:
		"""Check if the required binding plugins are enabled.

			Args:
				ty: The type of binding to check.
			Returns:
				None if the required binding plugins are enabled, or an error message if not.
		"""
		match ty:
			case BindingType.HTTP if not pluginManager.httpServer:
				return '{ "error": "HTTP server plugin is not enabled" }'
			case BindingType.WS if not pluginManager.webSocketServer:
				return '{ "error": "WebSocket server plugin is not enabled" }'
		return None

	
	def getBasicCredentials(self, ty: BindingType) -> str:
		"""Get the current HTTP or WS credentials of the CSE.

			Args:
				ty: The type of credentials to retrieve.
			Returns:
				The HTTP or WScredentials of the CSE in JSON format, 
				or an error message if the HTTP server plugin is not enabled.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		match ty:
			case BindingType.HTTP:
				creds = self.credentialsManager.httpBasicAuthData.items()
			case BindingType.WS:
				creds = self.credentialsManager.wsBasicAuthData.items()
			case _:
				return '{ "error": "Invalid binding type" }'
		return json.dumps({ u: truncateMiddle(p) for u, p in creds }, indent=4)


	def addBasicCredentials(self, jsn: JSON, ty: BindingType) -> str:
		"""Add new HTTP or WebSocket Basic credentials to the CSE.

			Args:
				jsn: A JSON object containing the new credentials in the format { "username": "password" }.
				ty: The type of credentials to add.

			Returns:
				A JSON object with a message indicating success or failure.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		try:
			# content check: must be a dict with exactly 2 keys: "username" and "password"
			if not isinstance(jsn, dict) or len\
				(jsn) != 2 or \
				(u := jsn.get("username")) is None or (p := jsn.get("password")) is None:
					return '{ "error": "Invalid JSON format. Expected a JSON object with {\"username\": \"<username>\", \"password\": \"<password>\"}." }'
			self.credentialsManager.addBasicAuthEntry(u, p, ty)
		except Exception as e:
			return '{ "error": "Error adding credentials: ' + str(e) + '" }'

		return '{ "message": "Credentials added successfully" }'


	def updateBasicCredentials(self, jsn: JSON, ty: BindingType) -> str:
		"""Update existing HTTP or WebSocket Basic credentials in the CSE.

			Args:
				jsn: A JSON object containing the updated credentials in the format { "username": "password" }.
				ty: The type of credentials to update.

			Returns:
				A JSON object with a message indicating success or failure.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		try:
			# content check: must be a dict with exactly 2 keys: "username" and "password"
			if not isinstance(jsn, dict) or len(jsn) != 2 or (u := jsn.get("username")) is None or (p := jsn.get("password")) is None:
				return '{ "error": "Invalid JSON format. Expected a JSON object with {\"username\": \"<username>\", \"password\": \"<password>\"} pairs." }'
			self.credentialsManager.updateBasicAuthEntry(u, p, ty)
		except Exception as e:
			return '{ "error": "Error updating credentials: ' + str(e) + '" }'

		return '{ "message": "Credentials updated successfully" }'


	def deleteBasicCredentials(self, username: str, ty: BindingType) -> str:
		"""Delete HTTP or WebSocket Basic credentials from the CSE.

			Args:
				username: The username of the credentials to delete.
				ty: The type of credentials to delete.
				
			Returns:
				A JSON object with a message indicating success or failure.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		try:
			self.credentialsManager.deleteBasicAuthEntry(username, ty)
		except Exception as e:
			return '{ "error": "Error deleting credentials: ' + str(e) + '" }'

		return '{ "message": "Credentials deleted successfully" }'


	def getTokenCredentials(self, ty: BindingType) -> str:
		"""Get the current HTTP or WebSocket Bearer credentials of the CSE.

			Args:
				ty: The type of credentials to retrieve.

			Returns:
				The HTTP or WebSocket Bearer credentials of the CSE in JSON format, 
				or an error message if the corresponding server plugin is not enabled.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		match ty:
			case BindingType.HTTP:
				creds = self.credentialsManager.httpTokenAuthData 
			case BindingType.WS:
				creds = self.credentialsManager.wsTokenAuthData 
			case _:
				return '{ "error": "Invalid binding type" }'
		return json.dumps([	truncateMiddle(t) for t in creds ], indent=4)


	def addTokenCredentials(self, jsn: JSON, ty: BindingType) -> str:
		"""Add new HTTP or WebSocket Token credentials to the CSE.

			Args:
				jsn: A JSON object containing the new credentials in the format { "username": "password" }.
				ty: The type of credentials to add.

			Returns:
				A JSON object with a message indicating success or failure.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		try:
			# content check: must be a dict with exactly 1 key: "token"
			if not isinstance(jsn, dict) or len(jsn) != 1 or (t := jsn.get("token")) is None:
				return '{ "error": "Invalid JSON format. Expected a JSON object with {\"token\": \"<token>\"}." }'
			self.credentialsManager.addTokenEntry(t, ty)
		except Exception as e:
			return '{ "error": "Error adding credentials: ' + str(e) + '" }'
		return '{ "message": "Credentials added successfully" }'


	def updateTokenCredentials(self, jsn: JSON, ty: BindingType) -> str:
		"""Update existing HTTP or WebSocket Token credentials in the CSE.

			Args:
				jsn: A JSON object containing the updated credentials in the format { "token": "<token>" }.
				ty: The type of credentials to update.

			Returns:
				A JSON object with a message indicating success or failure.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		try:
			# content check: must be a dict with exactly 2 keys: "token" and "new"
			if not isinstance(jsn, dict) or len(jsn) != 2 or (t := jsn.get("token")) is None or (nt := jsn.get("new")) is None:
				return '{ "error": "Invalid JSON format. Expected a JSON object with {\"token\": \"<token>\", \"new\": \"<new token>\"}." }'
			self.credentialsManager.updateTokenEntry(t, nt, ty)
		except Exception as e:
			return '{ "error": "Error updating credentials: ' + str(e) + '" }'

		return '{ "message": "Credentials updated successfully" }'


	def deleteTokenCredentials(self, token: str, ty: BindingType) -> str:
		"""Delete HTTP or WebSocket Token credentials from the CSE.

			Args:
				token: The token of the credentials to delete.
				ty: The type of credentials to delete.
				
			Returns:
				A JSON object with a message indicating success or failure.
		"""
		if (error := self._checkBindingPlugins(ty)) is not None:
			return error
		try:
			self.credentialsManager.deleteTokenEntry(token, ty)
		except Exception as e:
			return '{ "error": "Error deleting credentials: ' + str(e) + '" }'

		return '{ "message": "Credentials deleted successfully" }'

