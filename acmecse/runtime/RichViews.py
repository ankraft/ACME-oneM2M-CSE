#
#	RichViews.py
#
#	(c) 2026 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
"""	Rich views of CSE internals for the console and the text UI.

	The data is gathered by `ManagementSupport` and the CSE services. This module
	only renders it as *rich* objects (tables, trees, panels).
"""

from __future__ import annotations

from typing import Optional, Tuple, TYPE_CHECKING
from collections import Counter

from rich.text import Text
from rich.markup import escape
from rich.table import Table
from rich.panel import Panel
from rich.console import Group
from rich.style import Style
from rich.pretty import Pretty
from rich.tree import Tree
from rich import box

from ..etc.Constants import RuntimeConstants as RC, Constants as C
from ..etc.Types import JSON, ResourceTypes, CSEType, Operation, TreeMode, Permission, AccessReason, AccessRule, AccessDecision
from ..etc.ResponseStatusCodes import ResponseException
from ..etc.DateUtils import toISO8601Date
from ..etc.IDUtils import isAbsolute, getSPFromID
from ..helpers.TextTools import simpleMatch, toHumanSize
from ..helpers.OrderedSet import OrderedSet
from ..resources.CSEBase import getCSE
from ..runtime.Configuration import Configuration
from ..runtime.Logging import Logging as L
from ..runtime.PluginSupport import pluginManager, requires
from ..helpers.Singleton import Singleton

if TYPE_CHECKING:
	from ..resources.Resource import Resource
	from ..runtime.Management import ManagementSupport
	from ..runtime.Storage import Storage
	from ..services.Dispatcher import Dispatcher
	from ..services.Validator import Validator
	from ..services.SecurityManager import SecurityManager


# Used in many "rich" functions
_markupText = Text.from_markup


@requires(managementSupport='acmecse.runtime.Management')
@requires(storage='acmecse.runtime.Storage')
@requires(dispatcher='acmecse.services.Dispatcher')
@requires(validator='acmecse.services.Validator')
@requires(securityManager='acmecse.services.SecurityManager')
class RichViews(metaclass=Singleton):
	"""	Rich views of the CSE status, registrations, requests, resource tree, and plugins.
	"""

	managementSupport: ManagementSupport = None
	""" Injected ManagementSupport instance. """

	dispatcher: Dispatcher = None
	""" Injected Dispatcher instance. """

	storage: Storage = None
	"""	Injected Storage instance. """

	validator: Validator = None
	""" Injected Validator instance. """

	securityManager: SecurityManager = None
	""" Injected SecurityManager instance. """


	def getRegistrationsRich(self,
							style: Optional[Style] = Style(), 
							textStyle: Optional[Style] = None) -> Table:
		"""	Create and return an overview about the registrar, registrees, and
			descendant CSE's.

			Args:
				style: Style for the general output.
				textStyle: Style for the text.

			Return:
				Rich formatted string.
		"""

		# Assign the text style if not None.
		if textStyle is None:
			textStyle = style

		def _addCSERow(table: Table, 
						style: Style, 
						cse: Resource, 
						registrarCSE: Resource, 
						registrees: list[str]) -> None:
			table.add_row(cse.csi, 
							CSEType(cse.cst.value if isinstance(cse.cst, CSEType) else cse.cst).name, 
							cse.ri, 
							'' if not cse.srv else ', '.join(cse.srv),
							str(cse.rr) if cse.rr is not None else '', 
							'' if cse.poa is None else ', '.join(cse.poa),
							'' if not registrarCSE else registrarCSE.csi,
							'' if not registrees else ', '.join(registrees),
							style = style)

		cse = getCSE()

		tableCSE = Table(row_styles=[ '', L.tableRowStyle], box=None, expand=True)
		tableCSE.add_column(_markupText('[u]CSE-ID[/u]\n', style=textStyle), no_wrap=True)
		tableCSE.add_column(_markupText('[u]Type[/u]\n', style=textStyle), no_wrap=True)
		tableCSE.add_column(_markupText('[u]Resource ID[/u]\n', style=textStyle), width=12, no_wrap=True)
		tableCSE.add_column(_markupText('[u]Release[/u]\n', style=textStyle), no_wrap=False)
		tableCSE.add_column(_markupText('[u]Reachable[/u]\n', style=textStyle), no_wrap=True)
		tableCSE.add_column(_markupText('[u]POA[/u]\n', style=textStyle), no_wrap=False)
		tableCSE.add_column(_markupText('[u]Registrar[/u]\n', style=textStyle), no_wrap=True)
		tableCSE.add_column(_markupText('[u]Registrees[/u]\n', style=textStyle), no_wrap=False)

		# one row for the CSE itself
		if pluginManager.remoteCSEManager is not None:
			_addCSERow(tableCSE, 
						Style.combine((Style(italic=True, bold=True), textStyle)), 
						cse, 
						pluginManager.remoteCSEManager.registrarConfig._registrarCSEBaseResource if pluginManager.remoteCSEManager.registrarConfig else None, 
						pluginManager.remoteCSEManager.descendantCSR.keys()) #type:ignore[arg-type]
		else:
			_addCSERow(tableCSE, 
				Style.combine((Style(italic=True, bold=True), textStyle)), 
				cse, 
				None, 
				[]) #type:ignore[arg-type]


		spCsr:list[Resource] = []
		if pluginManager.remoteCSEManager is not None:
			for csr in self.dispatcher.retrieveResourcesByType(ResourceTypes.CSR):
				if isAbsolute(csr.csi) and getSPFromID(csr.csi) != RC.cseSPIDSlashLess:	# store the CSR for other SP for later
					spCsr.append(csr)
					continue
				if pluginManager.remoteCSEManager.registrarConfig and \
					pluginManager.remoteCSEManager.registrarConfig._registrarCSEBaseResource and \
					csr.csi == pluginManager.remoteCSEManager.registrarConfig._registrarCSEBaseResource.csi:

					_addCSERow(tableCSE, textStyle, csr, None, [cse.csi] + csr.dcse)
				else:
					_addCSERow(tableCSE, textStyle, csr, cse, csr.dcse)

		panelCSE = Panel(tableCSE, 
							box=box.ROUNDED, 
							title=_markupText('[b]CSE - Common Services Entities[/b]'), 
							title_align='left', 
							padding = (1, 0, 0, 0),
							expand=True,
							style=style)

		if spCsr:

			tableSPCSE = Table(row_styles=[ '', L.tableRowStyle], box=None, expand=True)
			tableSPCSE.add_column(_markupText('[u]SP-ID[/u]\n', style=textStyle), no_wrap=True)
			tableSPCSE.add_column(_markupText('[u]CSE-ID[/u]\n', style=textStyle), no_wrap=True)
			tableSPCSE.add_column(_markupText('[u]Resource ID[/u]\n', style=textStyle), no_wrap=True)
			tableSPCSE.add_column(_markupText('[u]Release[/u]\n', style=textStyle), no_wrap=False)
			tableSPCSE.add_column(_markupText('[u]POA[/u]\n', style=textStyle), no_wrap=False)

			for csr in spCsr:
				tableSPCSE.add_row(f'//{getSPFromID(csr.csi)}',
								csr.csi,
								csr.ri, 
								'' if not csr.srv else ', '.join(csr.srv),
								'' if csr.poa is None else ', '.join(csr.poa),
								style=textStyle)
			
			panelSPCSE = Panel(tableSPCSE, 
							box=box.ROUNDED, 
							title=_markupText("[b]SP CSE - Services Providers via Mcc'[/b]"), 
							title_align='left', 
							padding=(1, 0, 0, 0),
							expand=True,
							style=style)
		

		tableAE = Table(row_styles=[ '', L.tableRowStyle], box=None, expand=True)
		tableAE.add_column(_markupText('[u]AE-ID[/u]\n', style=textStyle), width=10, no_wrap=True)
		tableAE.add_column(_markupText('[u]Name[/u]\n', style=textStyle), width=10, no_wrap=True)
		tableAE.add_column(_markupText('[u]Resource ID[/u]\n', style=textStyle), width=10, no_wrap=True)
		tableAE.add_column(_markupText('[u]APP-ID[/u]\n', style=textStyle), width=10, no_wrap=True)
		tableAE.add_column(_markupText('[u]Reachable[/u]\n', style=textStyle), width=5, no_wrap=True)
		tableAE.add_column(_markupText('[u]POA[/u]\n', style=textStyle), width=15, no_wrap=False)

		for ae in self.dispatcher.retrieveResourcesByType(ResourceTypes.AE):
			tableAE.add_row(ae.aei, 
							ae.rn, 
							ae.ri, 
							ae.api, 
							str(ae.rr), 
							'' if ae.poa is None else ', '.join(ae.poa),
							style=textStyle)

		panelAE = Panel(tableAE, 
						box=box.ROUNDED, 
						title=_markupText('[b]AE - Application Entities[/b]'), 
						title_align='left', 
						padding=(1, 0, 0, 0),
						expand=True,
						style=style)

		result = Table.grid(expand=True)
		result.add_column()
		result.add_row(panelCSE)
		if spCsr:
			result.add_row(panelSPCSE)
		result.add_row(panelAE)

		return result


	def getRequestsRich(self, id: Optional[str] = None) -> Tuple[Table, str]:
		"""	Generate a Rich table with all requests and a PlantUML sequence diagram.

			Args:
				id: If set, then only the requests for this resource ID are returned.
			
			Return:
				A tuple with a Rich Table object and a PlantUML sequence diagram string.
		"""

		table = Table(row_styles=[ '', L.tableRowStyle],  expand=True)
		table.add_column(_markupText('[u]Timestamp[/u]\n'), no_wrap=True)
		table.add_column(_markupText('[u]Originator[/u]\n'), no_wrap=True)
		table.add_column(_markupText('[u]Operation[/u]\n'), no_wrap=True)
		if not id:
			table.add_column(_markupText('[u]Resource ID[/u]\n'), no_wrap=True)
		table.add_column(_markupText('[u]Request[/u]\n'))
		table.add_column(_markupText('[u]Response[/u]\n'))

		uml = """\
@startuml
hide footbox
!theme plain
skinparam backgroundcolor transparent
skinparam BoxPadding 60

"""

		participants = OrderedSet()
		targets = OrderedSet()
		seqs = ''
		origPrefix = '<originator>\\n'

		for r in self.storage.getRequests(id, sortedByOt=True):
			req = r['req']
			op = req['op']
			to = None

			ri = r.get('ri', '(unknown)')
			to = req.get('to', '(unknown)')
			if op == Operation.NOTIFY:
				if '/' in ri:	
					ri = ri.rsplit('/', 1)[-1]
				ri = f'"{origPrefix}{ri}"'
			else:
				ri = f'"{ri}"'

			org = r['org']
			if org == RC.cseCsi or org == f'{RC.cseSPid}/{RC.cseCsi}':
				participants.add(orig := f'"{org[1:]}"')	# CSI without the leading /
			else:
				participants.add(orig := f'"{origPrefix}{org}"')
			

			ty = req.get('ty') if op == 1 else None

			if id:
				table.add_row(toISO8601Date(r['ts']), 
							org,
							Operation(op).name, 
							Pretty(req, indent_size=2),
							Pretty(r['rsp'], indent_size=2))
			else:
				table.add_row(toISO8601Date(r['ts']), 
							org,
							Operation(op).name, 
							ri,
							Pretty(req, indent_size=2),
							Pretty(r['rsp'], indent_size=2))

			if ri not in participants:
				targets.add(ri)
			
			tyn = ResourceTypes(ty).name if ResourceTypes.has(ty) else f'UNKNOWN_TYPE_{ty}'
			rsc = r['rsp']['rsc']
			color = 'green' if rsc < 3000 else 'red'
			seqs += f'{orig} -> {ri}: <b>{Operation(op).name} {"<" + tyn + ">" if ty else ""}</b>\\n<i>{to}</i>\n'
			seqs += f'{orig} <-[#{color}] {ri}: RSC: {rsc} \n'
		

		uml += '\n'.join([f'participant {p}' for p in participants]) + '\n'
		uml += f'box "CSE {RC.cseCsi}" #f8f8f8\n'
		uml += '\n'.join([f'participant {p}' for p in targets]) + '\n'
		uml += 'end box\n'
		uml += seqs
		uml += '@enduml\n'

		return (table, uml)


	# TODO events transit requests
	# TODO notifications
	def getStatusRich(self,
				   	  style: Optional[Style] = Style(), 
					  withProgress: Optional[bool] = True,
					  textStyle: Optional[Style] = None) -> Table:
		"""	Generate an overview about various resources, event counts, and more.

			Args:
				style: Rich style.
				withProgress: Display with progress indicator.
				textStyle: Rich text style. If this is not set then the style is used for the text as well.
			
			Return:
				Rich Table object.
		"""

		if (status := self.managementSupport.getCSEStatusAsDict()) is None:
			L.console('Statistics not available', isError=True)
			return Table()

		def _stats() -> Table:
			#
			#	Right columns
			#

			#
			#	Misc
			#

			# Calculate some values upfront
			try:
				_ipAddress = status['network']['ipaddress']
			except Exception as e:
				_ipAddress = 'N/A'

			_poas = status['network']['POA']
			_poa = _poas[0] if _poas[0] else 'N/A'
			if len(_poas) > 1:
				_poa += '\n' + '\n'.join([f'                    {poa}' for poa in _poas[1: ]])
			
			_load = 'N/A | N/A | N/A'
			if len((_loadValues := status['runtime']['load'])) == 3:
				_load = f'{_loadValues[0]:.2f} | {_loadValues[1]:.2f} | {_loadValues[2]:.2f}'

			miscLeft  = Text(style = textStyle) + \
f'''
CSE-ID | CSE-Name : {status['cse']['CSE-ID']}  |  {status['cse']['CSE-RN']}
Type              : {status['cse']['Type']}
SP-ID             : {status['cse']['SP-ID']}
IN-CSE-ID         : {status['cse']['IN-CSE-ID']}
Hostname          : {status['network']['hostname']}
IP-Address        : {_ipAddress}
PoA               : {_poa}

CWD               : {status['runtime']['cwd']}
Runtime Directory : {status['runtime']['baseDirectory']}
Config Source     : {status['runtime']['configFile']}

StartTime         : {status['runtime']['startTime'] or '-'} (UTC)
Uptime            : {status['runtime']['uptime'] or '-'}

Load              : {_load}

Platform          : {status['runtime']['platform']}
Python Version    : {status['runtime']['pythonVersion']}
ACME CSE Version  : {status['runtime']['version']}'''

			miscHeight = len(miscLeft.split('\n', allow_blank=True))
			panelMiscLeft = Panel(miscLeft, 
									box=box.ROUNDED, 
									title=_markupText('[b]Misc[/b]'), 
									title_align='left', 
									padding=(1, 1, 0, 1),
									expand=True,
									style=style)

			#
			#	Request stats
			#
			if Configuration.cse_statistics_enable:
				_st = status['operations']
				resourceOps = _markupText('[u]Operations[/u]', style=textStyle) + \
f'''
				
Created  : {_st["created"]}
Retrieved: {_st["retrieved"]}
Updated  : {_st["updated"]}
Deleted  : {_st["deleted"]}
Notified : {_st["notified"]}
Expired  : {_st["expired"]}

''' 
				resourceOps += _markupText(f'[dim]Includes virtual\nresources[/dim]')
				opsHeight = len(resourceOps.split('\n', allow_blank=True))

				# Construct the protocol stats columns for all the protocols and request types
				protColumns = []
				for _prot, _title in [('coap', 'CoAP'), ('http', 'HTTP'), ('mqtt', 'MQTT'), ('ws', 'WS')]:
					for _type, _h in [('received', 'R'), ('sent', 'S')]:
						_st = status['requests'][_prot][_type]
						protColumns.append(_markupText(f'[u]{_title}:{_h}[/u]\n', style=textStyle) + \
f'''
C: {_st["create"]}
R: {_st["retrieve"]}
U: {_st["update"]}
D: {_st["delete"]}
N: {_st["notify"]}
''')


				#
				#	Logs
				#

				miscLogs  = Text(style=textStyle) + \
f'''
LogLevel : {status["logging"]["level"]}
Errors   : {status["logging"]["errors"]}
Warnings : {status["logging"]["warnings"]}\
'''

			else:
				# Statistics are disabled
				resourceOps  = _markupText('[dim]Statistics are disabled[/dim]\n', style=textStyle)
				protColumns = [ _markupText('', style=textStyle) for _ in range(8)]
				miscLogs = _markupText('\n[dim]Statistics are disabled[/dim]\n\n', style=textStyle)
				opsHeight = 2


			#
			#	Database
			#

			_dbType = status["runtime"]["database"]["type"]
			miscDB = Text(style=textStyle)
			match _dbType:
				case 'postgresql':
					_db = status["runtime"]["database"]["postgresql"]
					miscDB += \
f'''
Type     : {_dbType}
Host     : {_db["host"]}
Role     : {_db["role"]}
Database : {_db["database"]}
Schema   : {_db["schema"]}'''
				
				case 'tinydb':
					_db = status["runtime"]["database"]["tinydb"]						
					miscDB += \
f'''
Type     : {_dbType}
Path     : {_db["path"]}


'''
					
				case 'memory':
					miscDB += \
f'''
Type     : {_dbType}



'''				
			dbHeight = 6


			#
			#	Storage (free space of the volumes of the CSE's directories)
			#

			_storage:dict[str, str] = {}
			for _volume in status['runtime'].get('storage', []):
				_free = 'N/A' if 'error' in _volume else f'{_volume["percentFree"]:.0f}% ({toHumanSize(_volume["free"])})'
				for _name in _volume['directories']:
					_storage[_name] = _free
			_storageLines = [ f'{_label:<9}: {_storage[_name]}'
							  for _name, _label in (('database', 'Database'), ('backup', 'Backups'), ('log', 'Logs'), ('runtime', 'Runtime'))
							  if _name in _storage ]
			if _storageLines:
				# Don't wrap the lines in narrow terminals, otherwise the panel heights don't match anymore
				miscStorage = Text('\n' + '\n'.join(_storageLines), style=textStyle, no_wrap=True, overflow='ellipsis')
			else:
				miscStorage = _markupText('\n[dim]No directories in use[/dim]', style=textStyle)
			storageHeight = max(len(_storageLines), 1) + 3	# lines + empty first line + border


			#
			#	Construct the panels for the right column
			#
			panelMiscLogs = Panel(miscLogs, 
									box=box.ROUNDED, 
									title=_markupText('[b]Logs[/b]'), 
									title_align='left', 
									padding=(0, 1, 0, 1),
									expand=True,
									style=style)
			logsHeight = 4

			panelMiscStorage = Panel(miscStorage,
									box=box.ROUNDED,
									title=_markupText('[b]Free Storage[/b]'),
									title_align='left',
									padding=(0, 1, 0, 1),
									expand=True,
									style=style)

			tableWorkers = Table(expand=True, row_styles=[ '', L.tableRowStyle], box=None, padding=(0, 0, 0, 1))
			tableWorkers.add_column(_markupText('[u]Name[/u]\n', style=textStyle), no_wrap=True)
			tableWorkers.add_column(_markupText('[u]Type[/u]\n', style=textStyle), no_wrap=True)
			tableWorkers.add_column(_markupText('[u]Intvl (s)[/u]\n', style=textStyle), no_wrap=True, justify='right')
			tableWorkers.add_column(_markupText('[u]#Runs[/u]\n', style=textStyle), no_wrap=True, justify='right')
			for w in status['runtime']['workers']:
				tableWorkers.add_row(w['name'], 
										w['type'], 
										str(w['interval']) if w['interval'] is not None else '', 
										str(w['runs']) if w['runs'] is not None else '', 
										style = textStyle)

			# for w in sorted(BackgroundWorkerPool.backgroundWorkers.values(), key = lambda w: w.name.lower()):
			# 	a = 'Actor' if w.maxCount == 1 else 'Worker'
			# 	tableWorkers.add_row(w.name, a, str(float(w.interval)) if w.interval > 0.0 else '', str(w.numberOfRuns) if w.interval > 0.0 else '', style = textStyle)
			
			panelWorkers = Panel(tableWorkers, 
									box=box.ROUNDED, 
									title=_markupText('[b]Workers[/b]'), 
									title_align='left', 
									padding=(1, 1, 0, 1),
									expand=True,
									style=style)
			workersHeight = len(tableWorkers.rows) + 3	# table rows + header

			tableThreads = Text(style=textStyle) + \
f'''
Running  : {status['runtime']["threads"]["running"]}
Paused   : {status['runtime']["threads"]["paused"]}
Native   : {status['runtime']["threads"]["native"]}'''
				
			panelThreads = Panel(tableThreads, 
							box=box.ROUNDED, 
							title=_markupText('[b]Threads[/b]'), 
							title_align='left', 
							padding=(0, 1, workersHeight-4, 1),
							expand=True,
							style=style)
			threadsHeight = workersHeight

			# Last Panel that needs to be adapted in height 
			panelMiscDB = Panel(miscDB, 
								box=box.ROUNDED, 
								title=_markupText('[b]Database[/b]'), 
								title_align='left', 
								padding=(0, 1, max(0, miscHeight - (logsHeight + storageHeight + dbHeight + 1)), 1),	# adapt height accoring to misc panel height
								expand=True,
								style=style)

			#
			#	Construct the requests panel with all the protocol stats
			#
			requestsGrid = Table.grid(expand=True)
			requestsGrid.add_column(ratio=28)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_column(ratio=12)
			requestsGrid.add_row(resourceOps, *protColumns)

			panelRequests = Panel(requestsGrid, 
									box=box.ROUNDED, 
									title=_markupText('[b]Requests[/b]'), 
									title_align='left', 
									padding=(1, 0, 0, 1),
									expand=True,
									style=style)

			panelMiscRight = Table.grid(expand=True,)
			panelMiscRight.add_column()
			panelMiscRight.add_row(panelMiscLogs)
			panelMiscRight.add_row(panelMiscStorage)
			panelMiscRight.add_row(panelMiscDB)

			infoGrid = Table.grid(expand=True, padding=(0, 1, 0, 0))
			infoGrid.add_column(ratio=70, no_wrap=True)
			infoGrid.add_column(ratio=30)
			infoGrid.add_row(panelMiscLeft, panelMiscRight)

			workerGrid = Table.grid(expand=True, padding=(0, 1, 0, 0))
			workerGrid.add_column(ratio=70)
			workerGrid.add_column(ratio=30)
			workerGrid.add_row(panelWorkers, panelThreads)

			rightGrid = Table.grid(expand=True)
			rightGrid.add_column()
			rightGrid.add_row(panelRequests)
			rightGrid.add_row(workerGrid)
			rightGrid.add_row(infoGrid)

			#
			#	Left column
			#

			_cts = status["resources"]
			_lines = '\n'.join(f'{k:<8}: {v}' 
					  			  for k, v in _cts.items() 
								  if k not in ('total', 'counts'))
			resourceTypes = Text(style=textStyle) + f'\n{_lines}\n\n'
			resourceTypes += _markupText(f'[b]Total   : {_cts["total"]}[/b]')

			# Not sure why rich does not use 1 per line for padding. For some unknown reasons
			# we need to multiply the number of lines with 2 to get the correct padding.
			# _padding = 9 + (miscHeight - 15) * 2
			_padding = opsHeight + workersHeight + miscHeight +6 - len(resourceTypes.split('\n', allow_blank=True))
			
			panelResources = Panel(resourceTypes, 
									box=box.ROUNDED, 
									title=_markupText('[b]Resources[/b]'), 
									title_align='left', 
									padding=(0, 0, _padding, 1),
									expand=True,
									style=style)

			result = Table.grid(expand=True, padding=(0, 1, 0, 0))
			result.add_column(width=15)
			result.add_column()
			result.add_row(panelResources, rightGrid )

			return result

		# Assign the text style if not None.
		if textStyle is None:
			textStyle = style
		if withProgress:
			with L.consoleStatusWait('Collecting...'):
				return _stats()
		else:
			return _stats()


	def getResourceTreeText(self, maxLevel: int = 0) -> str:
		"""	This function will generate a Text tree of a CSE's resource structure.

			Args: 
				maxLevel: Maximum tree level to render. Currently not supported.
			
			Return:
				Pure text rendering of the resource tree.

			Todo:
				Support the *maxLevel* parameter.
		"""
		from rich.console import Console as RichConsole

		console = RichConsole(color_system=None)
		console.begin_capture()
		console.print(self.getResourceTreeRich(maxLevel=maxLevel, withProgress=False))
		return '\n'.join([item.rstrip() for item in console.end_capture().splitlines()])


	def getResourceTreeRich(self, 
							maxLevel: int = 0, 
							parent: Optional[str] = None, 
							style: Optional[Style] = Style(),
							withProgress: Optional[bool] = True,
							treeMode: Optional[TreeMode] = TreeMode.NORMAL) -> Tree:
		"""	This function will generate a Rich tree structure of a CSE's resource structure.

			Args:
				maxLevel: The maximum level for the result tree.
				parent: The resource ID from where to start the tree. The default is the CSEBase.
				style: The Rich Style to use.
				withProgress: Display a progress indicator while gathering the tree.
			Return:
				Return a Rich Tree object.
		"""

		def info(res: Resource) -> str:
			"""	Retrieve further information about the current resource.
			
				This depends on the current `treeMode` mode.
				
				Args:
					res: The resource to handle.
			"""

			# Determine extra infos
			extraInfo = ''
			if treeMode not in [ TreeMode.COMPACT, TreeMode.CONTENTONLY ]: 
				# if res.ty in [ T.FCNT, T.FCI] :
				# 	extraInfo = f' (cnd={res.cnd})'
				match res.ty:
					case ResourceTypes.FCNT | ResourceTypes.FCI:
						extraInfo = f' ({res.cnf})' if res.cnf else ''
					case ResourceTypes.CSEBase | ResourceTypes.CSEBaseAnnc | ResourceTypes.CSR:
						extraInfo = f' (csi={res.csi})'

			# Determine content
			contentInfo = ''
			if treeMode in [ TreeMode.CONTENT, TreeMode.CONTENTONLY ]:
				match res.ty:
					case ResourceTypes.CIN | ResourceTypes.TSI:
						contentInfo = f'{res.con}' if res.con else ''
					case ResourceTypes.FCNT | ResourceTypes.FCI:
						contentInfo = ', '.join([ f'{attr}={str(res[attr])}' for attr in res.dict if self.validator.isExtraResourceAttribute(attr, res) ])

			# construct the info
			info = ''
			match treeMode:
				case TreeMode.COMPACT:
					info = f'-> {res[C.attrRtype]}'
				case TreeMode.CONTENT:
					if len(contentInfo) > 0:
						info = f'-> {res[C.attrRtype]}{extraInfo} | {contentInfo}'
					else:
						info = f'-> {res[C.attrRtype]}{extraInfo}'
				case TreeMode.CONTENTONLY:
					if len(contentInfo) > 0:
						info = f'-> {contentInfo}'
				case _: # treeMode == NORMAL
					if res.isVirtual():
						info = f'-> {res[C.attrRtype]}{extraInfo} (virtual)'
					else:
						info = f'-> {res[C.attrRtype]}{extraInfo} | ri={res.ri}'

			return f'{res.rn} [dim]{info}[/dim]'


		def getChildren(res:Resource, tree:Tree, level:int) -> None:
			""" Recursively find and print the children in the tree structure. 

				Args:
					res: Current resource to handle.
					tree: The current Rich Tree node.
					level: The current resource tree level.
			"""
			if maxLevel > 0 and level == maxLevel:
				return
			chs = self.dispatcher.retrieveDirectChildResources(res.ri)
			for ch in chs:
				if ch.isVirtual() and not Configuration.console_treeIncludeVirtualResource:	# Ignore virual resources
					continue
				# Ignore resources/resource patterns 
				ri = ch.ri
				if len([ p for p in Configuration.console_hideResources if simpleMatch(p, ri) ]) > 0:
					continue
				branch = tree.add(info(ch))
				getChildren(ch, branch, level+1)
		

		def getTree() -> Optional[Tree]:
			"""	Build and return the resource tree.

				Return:
					A Rich Tree object, or *None*.
			"""
			if parent:
				if not (res := self.dispatcher.retrieveResource(parent)):
					return None
			else:
				res = getCSE()
			if not res:
				return None
			tree = Tree(info(res), style=style, guide_style=style)
			getChildren(res, tree, 0)
			return tree

		if withProgress:
			with L.consoleStatusWait('Collecting...'):
				tree = getTree()
		else:
			tree = getTree()

		return tree


	_pluginStateStyles: dict[str, str] = {
		'RUNNING':		'green',
		'PAUSED':		'yellow',
		'STOPPED':		'yellow',
		'UNRESOLVED':	'red',
		'ERROR':		'bold red',
		'DISABLED':		'dim',
	}
	"""	Display styles for plugin states. States not listed here use the default style. """


	def getPluginStatusRich(self,
							style: Optional[Style] = Style(),
							textStyle: Optional[Style] = None) -> Panel:
		"""	Create and return an overview of the plugins and their states,
			in separate sections for system and user-provided plugins.
			The triggers of interceptor plugins are shown in indented lines
			below the plugin.

			Args:
				style: Style for the general output.
				textStyle: Style for the text.

			Return:
				A rich Panel with the plugin overview and a summary of the states.
		"""
		if textStyle is None:
			textStyle = style

		plugins = self.managementSupport.getPluginStatus()
		systemPlugins = [ p for p in plugins if p['system'] ]
		userPlugins = [ p for p in plugins if not p['system'] ]
		disabledStyle = Style.combine((textStyle, Style(dim=True)))

		def _displayName(p: JSON) -> str:
			prefix = self.managementSupport.systemPluginPrefix if p['system'] else self.managementSupport.userPluginPrefix
			return f'  {p["name"].removeprefix(prefix)}'	# indented below the section title

		def _trigger(t: JSON) -> str:
			# e.g. "PRE_PROCESSING: CREATE, UPDATE on CNT, CIN" or "POST_PROCESSING: ALL on ALL"
			def _join(names: list[str]) -> str:
				return 'ALL' if 'ALL' in names else ', '.join(names)
			return f'{_join([ p.removeprefix("REQUEST_") for p in t["phase"] ])}: {_join(t["operation"])} on {_join(t["resourceTypes"])}'

		# A rich Table cannot span a cell over several columns. Therefore every plugin
		# is rendered as its own one-row grid with fixed column widths, so that the
		# columns stay aligned, and the trigger lines can use the full width.
		nameWidth = max([ len(_displayName(p)) for p in plugins ] + [ len('System Plugins') ])
		stateWidth = max([ len(p['state']) for p in plugins ] + [ len('State') ])

		def _grid(fullWidth: bool = False) -> Table:
			grid = Table.grid(expand=True, padding=(0, 1), pad_edge=True)
			if fullWidth:	# a single column over the full width
				grid.add_column(ratio=1)
				return grid
			grid.add_column(width=nameWidth, no_wrap=True)
			grid.add_column(width=stateWidth, no_wrap=True)
			grid.add_column(width=len('Priority'), no_wrap=True, justify='right')
			grid.add_column(ratio=1)	# Tags take the remaining width
			return grid

		# Header
		header = _grid()
		header.add_row(*[ _markupText(f'[u]{h}[/u]', style=textStyle) for h in ('Plugin', 'State', 'Priority', 'Tags') ], style=textStyle)
		header.add_row(style=textStyle)
		lines: list[Table] = [ header ]

		def _addSection(title: str, sectionPlugins: list[JSON], isLast: bool) -> None:
			sectionTitle = _grid()
			sectionTitle.add_row(_markupText(f'[b]{title}[/b]', style=textStyle), style=textStyle)
			if not sectionPlugins:
				sectionTitle.add_row(_markupText('  [i]none[/i]', style=disabledStyle), style=textStyle)
			lines.append(sectionTitle)

			for i, p in enumerate(sectionPlugins):
				rowStyle = Style.combine((disabledStyle if p['state'] == 'DISABLED' else textStyle, 
										  L.tableRowStyle if i % 2 else Style()))
				row = _grid()
				row.add_row(_displayName(p),
							Text(p['state'], style=self._pluginStateStyles.get(p['state'], '')),
							'' if p['priority'] is None else str(p['priority']),
							', '.join(p['tags']),
							style=rowStyle)
				lines.append(row)

				# The triggers of an interceptor plugin, one per line over the full width
				if p['triggers']:
					triggers = _grid(fullWidth=True)
					for t in p['triggers']:
						triggers.add_row(Text(f'    ↳ {_trigger(t)}', style=Style(dim=True)), style=rowStyle)
					lines.append(triggers)

			if not isLast:
				spacer = _grid()
				spacer.add_row(style=textStyle)	# empty line between the sections
				lines.append(spacer)

		_addSection('System Plugins', systemPlugins, False)
		_addSection('User Plugins', userPlugins, True)

		# Summary, e.g. "24 plugins (22 system, 2 user): 20 running, 2 disabled, 1 paused, 1 unresolved"
		counts = Counter(p['state'] for p in plugins)
		summary = ', '.join(f'{n} {state.lower()}' for state, n in counts.most_common())

		return Panel(Group(*lines),
					 box=box.ROUNDED,
					 title=_markupText('[b]Plugins[/b]'),
					 title_align='left',
					 subtitle=_markupText(f'{len(plugins)} plugins ({len(systemPlugins)} system, {len(userPlugins)} user): {summary}'),
					 subtitle_align='right',
					 padding=(1, 0, 0, 0),
					 expand=True,
					 style=style)


	#########################################################################
	#
	#	Access rights
	#

	_permissionLetters: tuple[tuple[Permission, str], ...] = (
		(Permission.CREATE, 'C'),
		(Permission.RETRIEVE, 'R'),
		(Permission.UPDATE, 'U'),
		(Permission.DELETE, 'D'),
		(Permission.NOTIFY, 'N'),
		(Permission.DISCOVERY, 'F'),
	)
	"""	Short letters for the permissions, in the order of their bits. F is DISCOVERY ("find"). """

	_accessSourceWidth = 20
	"""	Width of the *Source* column in the access view. It is fixed, so that the columns don't move
		when another resource is shown. Longer resource IDs wrap. """


	def _permissionString(self, permissions: int) -> str:
		"""	Return the permissions as a fixed-width string of letters, e.g. "CR-D--".

			Args:
				permissions: The permissions as a bitfield.

			Return:
				The permissions as a string.
		"""
		return ''.join(letter if permissions & permission else '-' for permission, letter in self._permissionLetters)


	def _ruleConditions(self, acr: JSON) -> str:
		"""	Return the conditions of an access control rule in a short form.

			Args:
				acr: The access control rule.

			Return:
				The conditions, or an empty string if there are none.
		"""
		conditions = []
		if (acco := acr.get('acco')):
			windows = [ window for context in acco for window in (context.get('actw') or []) ]
			conditions.append(f'time windows: {", ".join(windows)}' if windows else 'contexts')
		if acr.get('acaf'):
			conditions.append('authenticated')
		if (aca := acr.get('aca')):
			conditions.append(f'attributes: {", ".join(aca)}')
		if (acod := acr.get('acod')):
			for details in acod:
				if (chty := details.get('chty')):
					conditions.append(f'child types: {", ".join(self._typeName(ty) for ty in chty)}')
				if (ty := details.get('ty')) is not None:
					conditions.append(f'type: {self._typeName(ty)}')
		return '; '.join(conditions)


	def _typeName(self, ty: int) -> str:
		"""	Return the short name of a resource type, or the number if it is unknown.

			Args:
				ty: The resource type.

			Return:
				The short name of the resource type.
		"""
		try:
			return ResourceTypes(ty).name
		except ValueError:
			return str(ty)


	def getAccessRich(self, 
					  ri: str, 
					  originator: Optional[str] = None,
					  style: Optional[Style] = Style(),
					  textStyle: Optional[Style] = None) -> Panel:
		"""	Create and return an overview of the access rights to a resource: the entries that can 
			grant access, and, if an originator is given, which permissions it has and why.

			The decisions for an originator are made without a request, see `SecurityManager.explainAccess()`.

			Args:
				ri: The resource ID of the resource.
				originator: The originator to show the permissions for. If *None* or empty, only the entries are shown.
				style: Style for the general output.
				textStyle: Style for the text.

			Return:
				A rich Panel with the overview, or with an error message if the resource cannot be retrieved.
		"""
		if textStyle is None:
			textStyle = style

		try:
			resource = self.dispatcher.retrieveResource(ri)
		except ResponseException as e:
			return Panel(Text(e.dbg or f'Resource not found: {ri}', style='red'), box=box.ROUNDED, title=_markupText('[b]Access[/b]'), title_align='left', style=style)

		rules = self.securityManager.getAccessRules(resource)
		decisions = self.securityManager.explainAccess(originator, resource) if originator else {}

		# Rules
		inheritedFrom = { rule.inheritedFrom for rule in rules if rule.inheritedFrom }
		tableRules = Table(row_styles=[ '', L.tableRowStyle ], box=None, expand=True, padding=(0, 1))
		tableRules.add_column(_markupText('[u]Source[/u]', style=textStyle), width=self._accessSourceWidth, overflow='fold')	# longer IDs, e.g. remote ACPs, wrap
		tableRules.add_column(_markupText('[u]#[/u]', style=textStyle), width=2, no_wrap=True, justify='right')
		tableRules.add_column(_markupText('[u]Originators[/u]', style=textStyle), no_wrap=False, ratio=2)
		tableRules.add_column(_markupText('[u]CRUDNF[/u]', style=textStyle), width=6, no_wrap=True)
		tableRules.add_column(_markupText('[u]Conditions[/u]', style=textStyle), no_wrap=False, ratio=2)
		if decisions:
			tableRules.add_column(_markupText('[u]Grants[/u]', style=textStyle), width=6, no_wrap=True)

		def _decidedBy(rule: AccessRule, decision: AccessDecision) -> bool:
			"""	Return whether the rule decided the decision. """
			match rule.reason:
				case AccessReason.ACP_SELF_PRIVILEGES:
					return False	# The deciding self-privileges rule is not known
				case AccessReason.CUSTODIAN | AccessReason.CREATOR:
					return decision.reason == rule.reason
				case AccessReason.DYNAMIC_AUTHORIZATION:
					return decision.source == rule.source
				case _:
					return decision.source == rule.source and decision.ruleIndex == rule.ruleIndex

		def _grants(rule: AccessRule) -> str:
			"""	Return the permissions that the rule granted to the originator. """
			permissions = sum(permission for permission, decision in decisions.items() if decision.allowed and _decidedBy(rule, decision))
			return self._permissionString(permissions) if permissions else ''

		for rule in rules:
			source = escape(rule.source or '')
			match rule.reason:
				case AccessReason.CUSTODIAN | AccessReason.CREATOR:
					row = [ source, '', escape(rule.originator or ''), self._permissionString(Permission.ALL), rule.reason.value ]
				case AccessReason.DYNAMIC_AUTHORIZATION:
					row = [ source, '', '[dim]decided by the DAS for each request[/dim]', '', rule.reason.value ]
				case _ if rule.error:
					row = [ source, '', f'[red]{escape(rule.error)}[/red]', '', rule.reason.value ]
				case _:
					acr = rule.acr or {}
					conditions = escape(self._ruleConditions(acr))
					if rule.reason != AccessReason.ACCESS_CONTROL_RULE:
						conditions = f'{rule.reason.value}; {conditions}' if conditions else rule.reason.value
					row = [ source, str(rule.ruleIndex), escape(', '.join(acr.get('acor') or [])) or '[dim]none[/dim]', self._permissionString(acr.get('acop', 0)), conditions ]
			if decisions:
				row.append(_grants(rule))
			tableRules.add_row(*[ _markupText(cell) if cell else '' for cell in row ])

		renderables: list = []
		if inheritedFrom:
			renderables.append(Text(f'Inherited from: {", ".join(sorted(inheritedFrom))}\n', style=textStyle))
		renderables.append(tableRules if rules else _markupText('[dim]No entries grant access to this resource.[/dim]', style=textStyle))

		# Decisions for the originator
		if decisions:
			tableDecisions = Table(row_styles=[ '', L.tableRowStyle ], box=None, expand=True, padding=(0, 1))
			tableDecisions.add_column(_markupText('[u]Permission[/u]', style=textStyle), width=10, no_wrap=True)
			tableDecisions.add_column(_markupText('[u]Access[/u]', style=textStyle), width=7, no_wrap=True)
			tableDecisions.add_column(_markupText('[u]Reason[/u]', style=textStyle), no_wrap=False, ratio=1)
			for permission, decision in decisions.items():
				if decision.reason == AccessReason.ACCESS_CONTROL_ATTRIBUTES_UNCHECKED:
					access = '[yellow]partial[/yellow]'
				else:
					access = '[green]yes[/green]' if decision.allowed else '[red]no[/red]'
				reason = decision.reason.value
				if decision.source:
					reason += f' ({decision.source}' + (f' #{decision.ruleIndex}' if decision.ruleIndex is not None else '') + ')'
				if decision.attributes:
					reason += f': {", ".join(decision.attributes)}'
				if decision.inheritedFrom:
					reason += f', inherited from {decision.inheritedFrom}'
				tableDecisions.add_row(permission.name, _markupText(access), Text(reason))
			renderables.append(_markupText(f'\n[b]Access for {escape(originator)}[/b]', style=textStyle))
			renderables.append(tableDecisions)

		subtitle = 'CRUDNF = CREATE, RETRIEVE, UPDATE, DELETE, NOTIFY, DISCOVERY'
		if Configuration.cse_security_fullAccessAdmin:
			subtitle = f'{RC.cseOriginator} has full access | {subtitle}'
		return Panel(Group(*renderables),
					 box=box.ROUNDED,
					 title=_markupText(f'[b]Access - {escape(resource.ri)}[/b] ({self._typeName(resource.ty)}, {escape(resource.getSrn())})'),
					 title_align='left',
					 subtitle=subtitle,
					 subtitle_align='right',
					 padding=(1, 1, 0, 1),
					 expand=True,
					 style=style)
