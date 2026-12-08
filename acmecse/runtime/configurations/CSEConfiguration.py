#
#	CSEConfiguration.py
#
#	(c) 2024 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
""" CSE configurations"""

from __future__ import annotations
from logging import config
from typing import Optional, cast

import configparser, re
from ...etc.Types import CSEType, ContentSerializationType
from ...etc.Constants import RuntimeConstants as RC, Constants as C
from ...helpers.NetworkTools import getMACAddress
from ...etc.IDUtils import isValidCSI
from ...runtime.Configuration import Configuration, ConfigurationError
from ...runtime.configurations.ModuleConfiguration import ModuleConfiguration


class CSEConfiguration(ModuleConfiguration):
	""" CSE configurations
	"""

	def readConfiguration(self, parser:configparser.ConfigParser, config:Configuration) -> None:
		#	CSE

		config.cse_asyncSubscriptionNotifications = parser.getboolean('cse', 'asyncSubscriptionNotifications', fallback=True)
		config.cse_checkExpirationsInterval = parser.getint('cse', 'checkExpirationsInterval', fallback=60)		# Seconds
		config.cse_cseID = parser.get('cse', 'cseID', fallback='/id-in')
		config.cse_defaultSerialization = parser.get('cse', 'defaultSerialization', fallback='json')
		config.cse_enableRemoteCSE = parser.getboolean('cse', 'enableRemoteCSE', fallback=True)
		config.cse_enableResourceExpiration = parser.getboolean('cse', 'enableResourceExpiration', fallback=True)
		config.cse_enableSubscriptionVerificationRequests = parser.getboolean('cse', 'enableSubscriptionVerificationRequests', fallback=True)
		config.cse_flexBlockingPreference = parser.get('cse', 'flexBlockingPreference', fallback='blocking')
		config.cse_m2mExtID = parser.get('cse', 'm2mExtID', fallback=getMACAddress(colons=False) + '@' + C.exampleDomain)
		config.cse_maxExpirationDelta = parser.getint('cse', 'maxExpirationDelta', fallback=60*60*24*365*5)	# 5 years, in seconds
		config.cse_originator = parser.get('cse', 'originator', fallback='CAdmin')
		config.cse_poa = parser.getlist('cse', 'poa', fallback=['http://127.0.0.1:8080'])	 # type: ignore [attr-defined]
		config.cse_releaseVersion = parser.get('cse', 'releaseVersion', fallback='4')
		config.cse_requestExpirationDelta = parser.getfloat('cse', 'requestExpirationDelta', fallback=10.0)	# 10 seconds
		config.cse_resourcesPath = parser.get('cse', 'resourcesPath', fallback='./init')
		config.cse_resourceID = parser.get('cse', 'resourceID', fallback='id-in')
		config.cse_resourceName = parser.get('cse', 'resourceName', fallback='cse-in')
		config.cse_sendToFromInResponses = parser.getboolean('cse', 'sendToFromInResponses', fallback=True)
		config.cse_sortDiscoveredResources = parser.getboolean('cse', 'sortDiscoveredResources', fallback=True)
		config.cse_supportedReleaseVersions = parser.getlist('cse', 'supportedReleaseVersions', fallback=['2a', '3', '4', '5']) # type: ignore [attr-defined]
		config.cse_serviceProviderID = parser.get('cse', 'serviceProviderID', fallback='//acme.example.com')
		config.cse_triggerRecipientID = parser.getint('cse', 'triggerRecipientID', fallback=10275)
		config.cse_type = parser.get('cse', 'type', fallback='IN')		# IN, MN, ASN
		config.cse_idLength = parser.getint('cse', 'idLength', fallback=10)

		#	CSE Operation : Jobs

		config.cse_operation_jobs_balanceLatency = parser.getint('cse.operation.jobs', 'jobBalanceLatency', fallback=1000)
		config.cse_operation_jobs_balanceReduceFactor = parser.getfloat('cse.operation.jobs', 'jobBalanceReduceFactor', fallback=2.0)
		config.cse_operation_jobs_balanceTarget = parser.getfloat('cse.operation.jobs', 'jobBalanceTarget', fallback=3.0)

		#	CSE Operation : Requests

		config.cse_operation_requests_enable = parser.getboolean('cse.operation.requests', 'enable', fallback=False)
		config.cse_operation_requests_size = parser.getint('cse.operation.requests', 'size', fallback=1000)

		#	CSE Operation : Plugins
		
		config.cse_operation_plugins_disabledPlugins = parser.getlist('cse.operation.plugins', 'disabledPlugins', fallback=[])  # type: ignore [attr-defined]
		config.cse_operation_plugins_replace = parser.getboolean('cse.operation.plugins', 'replace', fallback=False)
		config.cse_operation_plugins_timeout = parser.getfloat('cse.operation.plugins', 'timeout', fallback=1.0)

		#	CSE Operation : Startup
		config.cse_operation_startup_delay = parser.getfloat('cse.operation.startup', 'delay', fallback=2.0)
		config.cse_operation_startup_guardDelay = parser.getfloat('cse.operation.startup', 'guardDelay', fallback=60.0)
		config.cse_operation_startup_configBackupCount = parser.getint('cse.operation.startup', 'configBackupCount', fallback=5)

		# Derive enabled components from the configuration. This is used to determine which plugins to load.
		# Create a dictionary with names starting and ending with _/ and \_ to avoid conflicts with actual 
		# configuration options. 
		# The _/ and \_ are stripped when checking the configuration in the PluginManager.
		
		_ec = {}
		for o in parser.options('cse.operation.plugins'):
			if o.startswith('_/') and o.endswith('\\_') and len(o) > 4:
				try:
					_ec[o[2:-2]] = parser.getboolean('cse.operation.plugins', o) 
				except ValueError:
					config._warning(fr'Invalid boolean value for [i]\[cse.operation.plugins]:{o}[/i]: {parser.get("cse.operation.plugins", o)}. Defaulting to False.')
					_ec[o[2:-2]] = False
		config._cse_operation_plugins_enabledComponents = _ec

		
	def validateConfiguration(self, config:Configuration, initial:Optional[bool]=False) -> None:
		# override configuration with command line arguments
		if Configuration._args_initDirectory is not None:
			Configuration.cse_resourcesPath = Configuration._args_initDirectory
		if Configuration._args_remoteCSEEnabled is not None:
			Configuration.cse_enableRemoteCSE = Configuration._args_remoteCSEEnabled
		if Configuration._args_statisticsEnabled is not None:
			Configuration.cse_statistics_enable = Configuration._args_statisticsEnabled

		# CSE type
		if isinstance(config.cse_type, str):
			config.cse_type = config.cse_type.lower()
			match config.cse_type:
				case 'asn':
					config.cse_type = CSEType.ASN
				case 'mn':
					config.cse_type = CSEType.MN
				case 'in':
					config.cse_type = CSEType.IN
				case _:
					raise ConfigurationError(fr'Unsupported \[cse]:type: {config.cse_type}')

		# CSE Serialization
		if isinstance(config.cse_defaultSerialization, str):
			config.cse_defaultSerialization = ContentSerializationType.getType(config.cse_defaultSerialization)
			if config.cse_defaultSerialization == ContentSerializationType.UNKNOWN:
				raise ConfigurationError(fr'Unsupported \[cse]:defaultSerialization: {config.cse_defaultSerialization}')
			
		# Operation
		if config.cse_operation_jobs_balanceTarget <= 0.0:
			raise ConfigurationError(fr'[i]\[cse.operation.jobs]:balanceTarget[/i] must be > 0.0')
		if config.cse_operation_jobs_balanceLatency < 0:
			raise ConfigurationError(fr'[i]\[cse.operation.jobs]:balanceLatency[/i] must be >= 0')
		if config.cse_operation_jobs_balanceReduceFactor < 1.0:
			raise ConfigurationError(fr'[i]\[cse.operation.jobs]:balanceReduceFactor[/i] must be >= 1.0')
		# check the csi format and value
		if not isValidCSI(config.cse_cseID):
			raise ConfigurationError(fr'Wrong format for [i]\[cse]:cseID[/i]: {config.cse_cseID}')
		if config.cse_cseID[1:] == config.cse_resourceName:
			raise ConfigurationError(fr'[i]\[cse]:cseID[/i] must be different from [i]\[cse]:resourceName[/i]')

		# Check flexBlocking value
		config.cse_flexBlockingPreference = config.cse_flexBlockingPreference.lower()
		if config.cse_flexBlockingPreference not in ['blocking', 'nonblocking']:
			raise ConfigurationError(r'[i]\[cse]:flexBlockingPreference[/i] must be "blocking" or "nonblocking"')

		# Check release versions
		if len(config.cse_supportedReleaseVersions) == 0:
			raise ConfigurationError(r'[i]\[cse]:supportedReleaseVersions[/i] must not be empty')
		if len(config.cse_releaseVersion) == 0:
			raise ConfigurationError(r'[i]\[cse]:releaseVersion[/i] must not be empty')
		if config.cse_releaseVersion not in config.cse_supportedReleaseVersions:
			raise ConfigurationError(fr'[i]\[cse]:releaseVersion[/i]: {config.cse_releaseVersion} not in [i]\[cse].supportedReleaseVersions[/i]: {config.cse_supportedReleaseVersions}')
		
		# Check various intervals
		if config.cse_checkExpirationsInterval <= 0:
			raise ConfigurationError(r'[i]\[cse]:checkExpirationsInterval[/i] must be > 0')
		if config.cse_maxExpirationDelta <= 0:
			raise ConfigurationError(r'[i]\[cse]:maxExpirationDelta[/i] must be > 0')


		# Check ID Length
		if config.cse_idLength < 1:
			raise ConfigurationError(r'[i]\[cse]:idLength[/i] must be > 0')


		# Already assign some Constants

		# Initialize configurable constants
		RC.supportedReleaseVersions = config.cse_supportedReleaseVersions
		RC.cseType = cast(CSEType, config.cse_type)
		RC.cseCsi = config.cse_cseID
		RC.cseRn = config.cse_resourceName
		RC.cseRi = config.cse_resourceID
		RC.cseCsiSlash = f'{RC.cseCsi}/'
		RC.cseCsiSlashLen = len(RC.cseCsiSlash)
		RC.cseCsiSlashLess = RC.cseCsi[1:]
		RC.cseSPid = config.cse_serviceProviderID
		RC.cseSPidSlash = f'{RC.cseSPid}/'
		RC.cseSPIDSlashLess = RC.cseSPid[2:] 
		RC.cseSPCsi = f'{RC.cseSPid}{RC.cseCsi}'
		RC.cseSPCsiSlash = f'{RC.cseSPCsi}/'
		RC.cseSPRelative = f'{RC.cseCsi}/{RC.cseRn}'
		RC.cseAbsolute = f'{RC.cseSPid}{RC.cseSPRelative}'
		RC.cseAbsoluteSlash = f'{RC.cseAbsolute}/'
		RC.cseOriginator = config.cse_originator
		RC.spRelativeCseOriginator = f'{RC.cseCsi}/{RC.cseOriginator}'
		RC.absoluteCseOriginator = f'{RC.cseSPid}{RC.spRelativeCseOriginator}'
		RC.cseOriginators = [ RC.cseOriginator, RC.spRelativeCseOriginator, RC.absoluteCseOriginator ]
		RC.cseIDs = [ RC.cseCsi, RC.cseSPCsi ]

		RC.defaultSerialization = cast(ContentSerializationType, Configuration.cse_defaultSerialization)
		RC.releaseVersion = Configuration.cse_releaseVersion
		
		# Other configuration values
		RC.idLength = Configuration.cse_idLength

		# Add some configurations here that will not be set because the plugins will not be loaded
		if not hasattr(config, 'cse_statistics_enable'):
			config.cse_statistics_enable = False
		
		# Check whether any binding is enabled, if not, raise an error
		if not any([config._cse_operation_plugins_enabledComponents['http_enable'],
		   			config._cse_operation_plugins_enabledComponents['mqtt_enable'],
		   			config._cse_operation_plugins_enabledComponents['websocket_enable'],
		   			config._cse_operation_plugins_enabledComponents['coap_enable']]):
			raise ConfigurationError('At least one binding must be enabled (http, mqtt, websocket, or coap)')
		

		# Check that remoteCSEManager is enabled if AnnouncementManager is enabled
		if config._cse_operation_plugins_enabledComponents['announcementManager_enable'] and not config._cse_operation_plugins_enabledComponents['remoteCSEManager_enable']:
			raise ConfigurationError('AnnouncementManager plugin requires RemoteCSEManager plugin to be enabled. Either enable the RemoteCSEManager plugin or disable the AnnouncementManager plugin.')
		
		# Check startup delays
		if config.cse_operation_startup_delay <= 0:
			raise ConfigurationError(rf'Invalid \[cse.operation.startup]:delay: {config.cse_operation_startup_delay}.'+'\nMust be > 0')
		if config.cse_operation_startup_guardDelay <= 0:
			raise ConfigurationError(rf'Invalid \[cse.operation.startup]:guardDelay: {config.cse_operation_startup_guardDelay}.'+'\nMust be > 0')
		if config.cse_operation_startup_configBackupCount < 0:
			raise ConfigurationError(rf'Invalid \[cse.operation.startup]:configBackupCount: {config.cse_operation_startup_configBackupCount}.'+'\nMust be >= 0')
		
		# Check plugin values
		if config.cse_operation_plugins_timeout < 0:
			raise ConfigurationError(rf'Invalid \[cse.operation.plugins]:timeout: {config.cse_operation_plugins_timeout}.'+'\nMust be >= 0')

		# Check other formats
		from ...services.Validator import _idDomainRegex
		config.cse_m2mExtID = config.cse_m2mExtID.strip()
		if not re.match(_idDomainRegex, config.cse_m2mExtID):
			raise ConfigurationError(rf'Invalid \[cse]:m2mExtID: {config.cse_m2mExtID}.'+'\nMust be in the format "<ID>@<domain.name>"')
		if not (0 <= config.cse_triggerRecipientID <= 65535):
			raise ConfigurationError(rf'Invalid \[cse]:triggerRecipientID: {config.cse_triggerRecipientID}.'+'\nMust be in the range of 0 to 65535')
