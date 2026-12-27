#
#	TinyDBBinding.py
#
#	(c) 2024 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
#	Database Binding for TinyDB.
#
"""	This module implements the TinyDB binding to the database. It is used by the Storage class.
"""

from __future__ import annotations
from typing import Optional, Callable, Sequence, Tuple, cast

import os, re, shutil
from datetime import datetime, timezone
from threading import Lock

from acmecse.etc.Types import JSON, ResourceTypes, OriginatorType
from acmecse.etc.Constants import RuntimeConstants as RC
from acmecse.etc.Utils import writeFileDurably, fsyncDirectory
from acmecse.etc.DateUtils import utcTime
from acmecse.helpers.TinyDBBufferedStorage import TinyDBBufferedStorage
from acmecse.helpers.TinyDBBetterTable import TinyDBBetterTable
from acmecse.helpers.BackgroundWorker import BackgroundWorkerPool

from acmecse.runtime.DBBinding import DBBinding
from acmecse.runtime.Logging import Logging as L
from acmecse.runtime.Configuration import Configuration
from acmecse.runtime.PluginSupport import plugin, init, start, configure, validate, eventManager, EventData

from tinydb import TinyDB, Query
from tinydb.table import Document
from tinydb.storages import MemoryStorage
from tinydb.operations import delete 


# Constants for database and table names
_resources = 'resources'
""" Name of the resources table. """

_identifiers = 'identifiers'
""" Name of the identifiers table. """

_children = 'children'
""" Name of the children table. """

_subscriptions = 'subscriptions'
""" Name of the subscriptions table. """

_batchNotifications = 'batchNotifications'
""" Name of the batchNotifications table. """

_statistics = 'statistics'
""" Name of the statistics table. """

_actions = 'actions'
""" Name of the actions table. """

_requests = 'requests'
""" Name of the requests table. """

_schedules = 'schedules'
""" Name of the schedules table. """

_backupNamePattern = re.compile(r'^\d{8}T\d{6}Z(-\d+)?$')
""" Pattern for the names of the backup directories, e.g. *20261130T142530Z*. A suffix is added if a name already exists. """

_backupWorkerName = 'databaseBackupWorker'
""" Name of the background worker for periodic database backups. """


@plugin(property='tinyDBBinding', tags=['acme', 'database'])
class TinyDBBinding(DBBinding):
	"""	This class implements the TinyDB binding to the database. It is used by the Storage class.
	"""

	__slots__ = (
		'path',
		'cacheSize',
		'writeDelay',
		'postfix',
		
		'lockResources',
		'lockIdentifiers',
		'lockChildResources',
		'lockStructuredIDs',
		'lockSubscriptions',
		'lockBatchNotifications',
		'lockStatistics',
		'lockActions',
		'lockRequests',
		'lockSchedules',
		'lockOriginators',
		'lockBackup',
		'closed',

		'fileResources',
		'fileIdentifiers',
		'fileSubscriptions',
		'fileBatchNotifications',
		'fileStatistics',
		'fileActions',
		'fileRequests',
		'fileSchedules',
		
		'dbResources',
		'dbIdentifiers', 		
		'dbSubscriptions', 	
		'dbBatchNotifications',
		'dbStatistics',
		'dbActions',	
		'dbRequests',	
		'dbSchedules',	

		'tabResources',
		'tabIdentifiers',
		'tabChildResources',
		'tabStructuredIDs',
		'tabSubscriptions',
		'tabBatchNotifications',
		'tabStatistics',
		'tabActions',
		'tabRequests',
		'tabSchedules',

		'resourceQuery',
		'identifierQuery',
		'subscriptionQuery',
		'batchNotificationQuery',
		'actionsQuery',
		'requestsQuery',
		'schedulesQuery',
	)
	""" Define slots for instance variables. """


	@init
	def init(self) -> None:
		""" Callback method for the initialization phase of the plugin lifecycle. 
		"""
		
		#
		#	Create transaction locks
		#

		self.lockResources = Lock()
		""" Lock for the resources table."""

		self.lockIdentifiers = Lock()
		""" Lock for the identifiers table."""

		self.lockChildResources = Lock()
		""" Lock for the childResources table."""

		self.lockStructuredIDs = Lock()
		""" Lock for the structuredIDs table."""

		self.lockSubscriptions = Lock()
		""" Lock for the subscriptions table."""

		self.lockBatchNotifications	= Lock()
		""" Lock for the batchNotifications table."""

		self.lockStatistics = Lock()
		""" Lock for the statistics table."""

		self.lockActions = Lock()
		""" Lock for the actions table."""

		self.lockRequests = Lock()
		""" Lock for the requests table."""

		self.lockSchedules = Lock()
		""" Lock for the schedules table."""

		self.lockOriginators = Lock()
		""" Lock for the originators. """

		self.lockBackup = Lock()
		""" Lock to prevent that two backups run at the same time, and that the DB is closed during a backup. """

		self.closed = False
		""" Indicator that the databases are closed. """

		L.isInfo and L.log('TinyDBBinding initialized')


	@start
	def start(self) -> None:
		""" Callback method for the start phase of the plugin lifecycle. 
		"""

		self.path = None if Configuration.database_type == 'memory' else Configuration.database_tinydb_path
		""" Path to the database directory. """

		self.postfix = f'{RC.cseSPIDSlashLess}-{RC.cseCsiSlashLess}' # add SP-ID + CSE CSI as postfix
		""" Postfix for the database file names. """

		self.cacheSize = Configuration.database_tinydb_cacheSize
		""" Size of the cache for the TinyDB tables. """

		self.writeDelay = Configuration.database_tinydb_writeDelay
		""" Delay for writing to the database. """

		L.isDebug and L.logDebug(f'Cache Size: {self.cacheSize:d}')

		# All databases/tables will use the smart query cache
		if not self.path:
			L.isInfo and L.log('DB in memory')

			self.dbResources = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the resources table."""

			self.dbIdentifiers = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the identifiers table."""

			self.dbSubscriptions = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the subscriptions table."""

			self.dbBatchNotifications = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the batchNotifications table."""

			self.dbStatistics = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the statistics table."""

			self.dbActions = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the actions table."""

			self.dbRequests = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the requests table."""
			
			self.dbSchedules = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the schedules table."""

			self.dbOriginators = TinyDB(storage=MemoryStorage)
			""" The TinyDB database for the originators table."""

		else:	# path is set

			L.isInfo and L.log('DB in file system. Data directory: ' + self.path)
			os.makedirs(self.path, exist_ok=True)
			
			#
			#	Assign file names
			#

			self.fileResources = f'{self.path}/{_resources}-{self.postfix}.json'
			""" Filename for the resources table."""

			self.fileIdentifiers = f'{self.path}/{_identifiers}-{self.postfix}.json'
			""" Filename for the identifiers table."""

			self.fileSubscriptions = f'{self.path}/{_subscriptions}-{self.postfix}.json'
			""" Filename for the subscriptions table."""

			self.fileBatchNotifications = f'{self.path}/{_batchNotifications}-{self.postfix}.json'
			""" Filename for the batchNotifications table."""

			self.fileStatistics = f'{self.path}/{_statistics}-{self.postfix}.json'
			""" Filename for the statistics table."""

			self.fileActions = f'{self.path}/{_actions}-{self.postfix}.json'
			""" Filename for the actions table."""

			self.fileRequests = f'{self.path}/{_requests}-{self.postfix}.json'
			""" Filename for the requests table."""

			self.fileSchedules = f'{self.path}/{_schedules}-{self.postfix}.json'
			""" Filename for the schedules table."""

			self.fileOriginators = f'{self.path}/originators-{self.postfix}.json'
			""" Filename for the originators table."""

			#
			#	Open/Create databases
			#

			self.dbResources = TinyDB(self.fileResources, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the resources table."""

			self.dbIdentifiers = TinyDB(self.fileIdentifiers, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the identifiers table."""

			self.dbSubscriptions = TinyDB(self.fileSubscriptions, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the subscriptions table."""

			self.dbBatchNotifications = TinyDB(self.fileBatchNotifications, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the batchNotifications table."""

			self.dbStatistics = TinyDB(self.fileStatistics, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the statistics table."""

			self.dbActions = TinyDB(self.fileActions, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the actions table."""

			self.dbRequests = TinyDB(self.fileRequests, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the requests table."""

			self.dbSchedules = TinyDB(self.fileSchedules, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the schedules table."""

			self.dbOriginators = TinyDB(self.fileOriginators, storage=TinyDBBufferedStorage, write_delay=self.writeDelay, logger=self._storageLogger)
			""" The TinyDB database for the originators table."""

		
		#
		#	Open/Create tables
		#
		self.tabResources = self.dbResources.table(_resources, cache_size=self.cacheSize)
		""" The TinyDB table for the resources table."""
		TinyDBBetterTable.assign(self.tabResources)
		
		self.tabIdentifiers = self.dbIdentifiers.table(_identifiers, cache_size=self.cacheSize)
		""" The TinyDB table for the identifiers table."""
		TinyDBBetterTable.assign(self.tabIdentifiers)

		self.tabChildResources = self.dbIdentifiers.table(_children, cache_size=self.cacheSize)
		""" The TinyDB table for the childResources table."""
		TinyDBBetterTable.assign(self.tabChildResources)

		self.tabStructuredIDs = self.dbIdentifiers.table('srn', cache_size=self.cacheSize)
		""" The TinyDB table for the structuredIDs table."""
		TinyDBBetterTable.assign(self.tabStructuredIDs)
		
		self.tabSubscriptions = self.dbSubscriptions.table(_subscriptions, cache_size=self.cacheSize)
		""" The TinyDB table for the subscriptions table."""
		TinyDBBetterTable.assign(self.tabSubscriptions)
		
		self.tabBatchNotifications = self.dbBatchNotifications.table(_batchNotifications, cache_size=self.cacheSize)
		""" The TinyDB table for the batchNotifications table."""
		TinyDBBetterTable.assign(self.tabBatchNotifications)
		
		self.tabStatistics = self.dbStatistics.table(_statistics, cache_size=self.cacheSize)
		""" The TinyDB table for the statistics table."""
		TinyDBBetterTable.assign(self.tabStatistics)

		self.tabActions = self.dbActions.table(_actions, cache_size=self.cacheSize)
		""" The TinyDB table for the actions table."""
		TinyDBBetterTable.assign(self.tabActions)

		self.tabRequests = self.dbRequests.table(_requests, cache_size=self.cacheSize)
		""" The TinyDB table for the requests table."""
		TinyDBBetterTable.assign(self.tabRequests)

		self.tabSchedules = self.dbSchedules.table(_schedules, cache_size=self.cacheSize)
		""" The TinyDB table for the schedules table."""
		TinyDBBetterTable.assign(self.tabSchedules)

		self.tabOriginators = self.dbOriginators.table('originators', cache_size=self.cacheSize)
		""" The TinyDB table for the originators table."""
		TinyDBBetterTable.assign(self.tabOriginators)

		#
		#	Create the Queries
		#

		self.resourceQuery = Query()
		""" The TinyDB query object for the resources table."""

		self.identifierQuery = Query()
		""" The TinyDB query object for the identifiers table."""

		self.subscriptionQuery = Query()
		""" The TinyDB query object for the subscriptions table."""

		self.batchNotificationQuery = Query()
		""" The TinyDB query object for the batchNotifications table."""

		self.actionsQuery = Query()
		""" The TinyDB query object for the actions table."""
		
		self.requestsQuery = Query()
		""" The TinyDB query object for the requests table."""

		self.schedulesQuery = Query()
		""" The TinyDB query object for the schedules table."""

		self.originatorsQuery = Query()
		""" The TinyDB query object for the originators table."""

		#
		#	Backups
		#

		if self._backupEnabled():
			self._checkBackupDirectory(Configuration.database_backupPath)

			# Start periodic backups. The first backup is made by the Storage manager at startup.
			if Configuration.database_backupInterval > 0:
				L.isDebug and L.logDebug(f'Starting periodic database backups every {Configuration.database_backupInterval} minutes')
				BackgroundWorkerPool.newWorker(Configuration.database_backupInterval * 60, 
											   self._backupWorker, 
											   _backupWorkerName, 
											   startWithDelay=True).start()


	def _storageLogger(self, level:int, msg:str) -> None:
		"""	Log a message from the TinyDB storage driver.

			Args:
				level: The log level of the *logging* module.
				msg: The message.
		"""
		L.logWithLevel(level, msg, stackOffset=2)


	def closeDB(self) -> None:
		if self.closed:	# Already closed, e.g. after a failed startup backup. Closing twice would block.
			return
		L.isInfo and L.log('Closing DBs')
		BackgroundWorkerPool.stopWorkers(_backupWorkerName)
		with self.lockBackup:	# Wait for a running backup to finish
			if self.closed:		# Closed by another thread in the meantime
				return
			self.closed = True
			with self.lockResources:
				self.dbResources.close()
			with self.lockIdentifiers:
				self.dbIdentifiers.close()
			with self.lockSubscriptions:
				self.dbSubscriptions.close()
			with self.lockBatchNotifications:
				self.dbBatchNotifications.close()
			with self.lockStatistics:
				self.dbStatistics.close()
			with self.lockActions:
				self.dbActions.close()
			with self.lockRequests:
				self.dbRequests.close()
			with self.lockSchedules:
				self.dbSchedules.close()
			with self.lockOriginators:
				self.dbOriginators.close()


	def purgeDB(self) -> None:
		L.isInfo and L.log('Purging DBs')
		with self.lockResources:
			self.tabResources.truncate()
		with self.lockIdentifiers:
			self.tabIdentifiers.truncate()
		with self.lockChildResources:
			self.tabChildResources.truncate()
		with self.lockStructuredIDs:
			self.tabStructuredIDs.truncate()
		with self.lockSubscriptions:
			self.tabSubscriptions.truncate()
		with self.lockBatchNotifications:
			self.tabBatchNotifications.truncate()
		with self.lockStatistics:
			self.tabStatistics.truncate()
		with self.lockActions:
			self.tabActions.truncate()
		with self.lockRequests:
			self.tabRequests.truncate()
		with self.lockSchedules:
			self.tabSchedules.truncate()
		with self.lockOriginators:
			self.tabOriginators.truncate()
	

	#
	#	Backups
	#

	def backupDB(self, dir:str, occasion:str) -> bool:
		"""	Create a backup of the database in a new sub-directory of the backup directory.

			The backup is first written to a temporary directory, which is renamed when the
			backup is complete. Afterwards, the oldest backups are removed so that only
			*[database]:backupCount* backups are kept.

			If the backup fails, the *backupFailed* event is raised.

			Args:
				dir: The backup directory. It is created if it does not exist.
				occasion: Why the backup is made: *startup*, *periodic*, or *purge*.

			Return:
				Boolean indicating the success of the backup operation. If backups are disabled
				or the database is in memory, True is returned.
		"""
		if not self._backupEnabled():
			return True
		
		with self.lockBackup:
			if self.closed:
				return True
			tmpDir = None
			try:
				os.makedirs(dir, exist_ok=True)
				self._removeIncompleteBackups(dir)

				# Determine a new, unique name for the backup directory
				name = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
				backupDir = os.path.join(dir, name)
				count = 0
				while os.path.exists(backupDir) or os.path.exists(f'{backupDir}.tmp'):
					count += 1
					backupDir = os.path.join(dir, f'{name}-{count}')
				tmpDir = f'{backupDir}.tmp'

				# Write the backup into the temporary directory, then rename it
				L.isDebug and L.logDebug(f'Creating database backup: {backupDir}')
				os.makedirs(tmpDir)
				self._writeBackup(tmpDir)
				os.rename(tmpDir, backupDir)
				tmpDir = None
				fsyncDirectory(dir)
				L.isInfo and L.log(f'Database backup created: {backupDir}')

			except Exception as e:
				L.logErr(f'Cannot create database backup in {dir}: {e}', exc=e)
				if tmpDir:
					shutil.rmtree(tmpDir, ignore_errors=True)
				eventManager.backupFailed(EventData(payload={	# type: ignore [attr-defined]
					'type': 'database',
					'occasion': occasion,
					'directory': os.path.abspath(dir),
					'error': str(e),
					'timestamp': utcTime(),
				}))
				return False

			self._removeOldBackups(dir, Configuration.database_backupCount)
			return True


	def _backupEnabled(self) -> bool:
		"""	Check whether database backups are enabled. Backups are only supported for the
			file-based database, not for the in-memory database.

			Return:
				True if backups should be made.
		"""
		return Configuration.database_backupCount > 0 and bool(self.path)


	def _backupWorker(self) -> bool:
		"""	Background worker for periodic database backups.

			Return:
				Always True, so that the worker continues even if a backup failed.
		"""
		self.backupDB(Configuration.database_backupPath, 'periodic')
		return True


	def _writeBackup(self, dir:str) -> None:
		"""	Write the backup files of all databases to a directory.

			The data is taken from memory, not copied from the database files. All table locks are
			held while the data is serialized, so that the backup files belong to the same moment.
			The files are written after the locks are released.

			Args:
				dir: The existing, empty directory to write the backup files to.

			Raises:
				Exception: Any error while writing the files.
		"""
		databases = [ (self.fileResources, self.dbResources),
					  (self.fileIdentifiers, self.dbIdentifiers),
					  (self.fileSubscriptions, self.dbSubscriptions),
					  (self.fileBatchNotifications, self.dbBatchNotifications),
					  (self.fileStatistics, self.dbStatistics),
					  (self.fileActions, self.dbActions),
					  (self.fileRequests, self.dbRequests),
					  (self.fileSchedules, self.dbSchedules),
					  (self.fileOriginators, self.dbOriginators) ]

		# Take all table locks, always in this order. No other method holds more than one
		# of these locks at a time, so this cannot deadlock.
		locks = [ self.lockResources,
				  self.lockIdentifiers,
				  self.lockChildResources,
				  self.lockStructuredIDs,
				  self.lockSubscriptions,
				  self.lockBatchNotifications,
				  self.lockStatistics,
				  self.lockActions,
				  self.lockRequests,
				  self.lockSchedules,
				  self.lockOriginators ]
		snapshots:list[Tuple[str, str, Optional[str]]] = []	# filename, data, encoding
		for lock in locks:
			lock.acquire()
		try:
			for fn, db in databases:
				storage = cast(TinyDBBufferedStorage, db.storage)
				snapshots.append((fn, storage.snapshot(), storage.encoding))
		finally:
			for lock in reversed(locks):
				lock.release()

		# Write the files outside of the locks
		for fn, data, encoding in snapshots:
			writeFileDurably(os.path.join(dir, os.path.basename(fn)), data, encoding)
		fsyncDirectory(dir)


	def _listBackups(self, dir:str) -> list[str]:
		"""	Return the names of the complete backups in the backup directory.

			Args:
				dir: The backup directory.

			Return:
				The names of the backup directories, oldest first.
		"""
		return sorted([ entry.name 
				  		for entry in os.scandir(dir) 
						if entry.is_dir() and _backupNamePattern.match(entry.name) ])


	def _removeOldBackups(self, dir:str, keep:int) -> None:
		"""	Remove the oldest backups, so that only *keep* backups remain.

			Errors are logged, but don't fail the backup.

			Args:
				dir: The backup directory.
				keep: The number of backups to keep.
		"""
		try:
			backups = self._listBackups(dir)
		except Exception as e:
			L.logErr(f'Cannot list database backups in {dir}: {e}', exc=e)
			return
		for name in backups[:-keep]:
			L.isDebug and L.logDebug(f'Removing old database backup: {name}')
			try:
				shutil.rmtree(os.path.join(dir, name))
			except Exception as e:
				L.logErr(f'Cannot remove old database backup {name}: {e}', exc=e)


	def _removeIncompleteBackups(self, dir:str) -> None:
		"""	Remove temporary backup directories from interrupted backups.

			Args:
				dir: The backup directory.
		"""
		for entry in os.scandir(dir):
			if entry.is_dir() and entry.name.endswith('.tmp') and _backupNamePattern.match(entry.name[:-4]):
				L.isWarn and L.logWarn(f'Removing incomplete database backup from an interrupted backup: {entry.name}')
				shutil.rmtree(entry.path, ignore_errors=True)


	def _checkBackupDirectory(self, dir:str) -> None:
		"""	Log a warning if the backup directory contains files or directories that are not
			managed by the CSE, e.g. a backup made by an older version of the CSE. They are not
			changed or removed.

			Args:
				dir: The backup directory.
		"""
		try:
			if not os.path.isdir(dir):
				return
			unknown = sorted([ entry.name 
							   for entry in os.scandir(dir) 
							   if not (entry.is_dir() and _backupNamePattern.match(entry.name.removesuffix('.tmp'))) ])
		except Exception as e:
			L.logErr(f'Cannot check the database backup directory {dir}: {e}', exc=e)
			return
		if unknown:
			names = ', '.join(unknown[:5]) + (f', ... ({len(unknown)} in total)' if len(unknown) > 5 else '')
			L.isWarn and L.logWarn(f'The database backup directory contains files or directories that are not managed by the CSE: {names}. They may be from an older version of the CSE. They are not changed or removed. Backup directory: {dir}')


	#
	#	Configuration
	#

	@configure
	def configure(self, config: Configuration) -> None:
		""" Callback method for the configuration phase of the plugin lifecycle.

			Args:
				config: The configuration object containing the configuration settings for the plugin.
		"""
		parser = config.configParser

		config.database_tinydb_path = parser.get('database.tinydb', 'path', fallback='./data')
		config.database_tinydb_cacheSize = parser.getint('database.tinydb', 'cacheSize', fallback=0)		# Default: no caching
		config.database_tinydb_writeDelay = parser.getint('database.tinydb', 'writeDelay', fallback=1)		# Default: 1 second


	@validate
	def validate(self, config: Configuration) -> None:
		""" Callback method for the validation phase of the plugin lifecycle. 
		
			Args:
				config: The configuration object containing the configuration settings for the plugin.
		"""
		# override configuration with command line arguments
		if config._args_DBDataDirectory is not None:
			config.database_tinydb_path = config._args_DBDataDirectory


	#########################################################################

	#
	#	Resources
	#

	def insertResource(self, resource:JSON, ri:str) -> None:
		with self.lockResources:
			self.tabResources.insert(Document(resource, ri))	# type:ignore[arg-type]
	

	def upsertResource(self, resource:JSON, ri:str) -> None:
		#L.logDebug(resource)
		with self.lockResources:
			# Update existing or insert new when overwriting
			self.tabResources.upsert(Document(resource, doc_id = ri))	# type:ignore[arg-type]
	

	def updateResource(self, resource:JSON, ri:str) -> JSON:
		#L.logDebug(resource)
		with self.lockResources:

			# TinyDB update() updates the record, but does not remove fields that are None. It also
			# updates the fields and doesnot update the whole document.
			self.tabResources.update(resource, doc_ids = [ri])	# type:ignore[call-arg, list-item]

			# remove nullified fields from db and resource
			for k in list(resource):
				if resource[k] is None:	# only remove the real None attributes, not those with 0 or zero length
					# The delete() method removes a field from the document
					self.tabResources.update(delete(k), doc_ids = [ri])	# type: ignore[no-untyped-call, call-arg, list-item]
					del resource[k]
			return resource


	def deleteResource(self, ri:str) -> None:
		with self.lockResources:
			self.tabResources.remove(doc_ids = [ri])	# type:ignore[arg-type, list-item]
	

	def searchResources(self, ri:Optional[str] = None, 
							  csi:Optional[str] = None, 
							  srn:Optional[str] = None, 
							  pi:Optional[str] = None, 
							  ty:Optional[int] = None, 
							  aei:Optional[str] = None) -> list[JSON]:

		if not srn:
			with self.lockResources:
				if ri:
					_r = self.tabResources.get(doc_id = ri)	# type:ignore[arg-type, call-overload]
					return [_r] if _r else [] 	# type:ignore[list-item]
				elif csi:
					return cast(list[JSON], self.tabResources.search(self.resourceQuery.csi == csi))
				elif pi:
					if ty is not None:	# ty is an int
						return cast(list[JSON], self.tabResources.search((self.resourceQuery.pi == pi) & (self.resourceQuery.ty == ty)))
					return cast(list[JSON], self.tabResources.search(self.resourceQuery.pi == pi))
				elif ty is not None:	# ty is an int
					return cast(list[JSON], self.tabResources.search(self.resourceQuery.ty == ty))
				elif aei:
					return cast(list[JSON], self.tabResources.search(self.resourceQuery.aei == aei))
		
		else:
			# for SRN find the ri first and then try again recursively (outside the lock!!)
			if len((identifiers := self.searchIdentifiers(srn = srn))) == 1:
				return self.searchResources(ri = identifiers[0]['ri'])

		return []


	def discoverResourcesByFilter(self, func:Callable[[JSON], bool]) -> list[JSON]:
		with self.lockResources:
			return cast(list[JSON], self.tabResources.search(func))	# type: ignore [arg-type]


	def hasResource(self, ri:Optional[str] = None, 
						  srn:Optional[str] = None,
						  ty:Optional[int] = None) -> bool:
		if not srn:
			with self.lockResources:
				if ri:
					return self.tabResources.contains(doc_id = ri)	# type: ignore [arg-type]
				elif ty is not None:	# ty is an int
					return self.tabResources.contains(self.resourceQuery.ty == ty)
		else:
			# find the ri first and then try again recursively
			if len((identifiers := self.searchIdentifiers(srn = srn))) == 1:
				return self.hasResource(ri = identifiers[0]['ri'])
		return False


	def countResources(self) -> int:
		with self.lockResources:
			return len(self.tabResources)


	def searchByFragment(self, dct:dict) -> list[JSON]:
		with self.lockResources:
			return cast(list[JSON], self.tabResources.search(self.resourceQuery.fragment(dct)))

	#
	#	Identifiers, Structured RI, Child Resources
	#

	def upsertIdentifier(self, identifierMapping:JSON, structuredPathMapping:JSON, ri:str, srn:str) -> None:
		with self.lockIdentifiers:
			self.tabIdentifiers.upsert(Document(identifierMapping, ri))	# type:ignore[arg-type]
		with self.lockStructuredIDs:
			self.tabStructuredIDs.upsert(Document(structuredPathMapping, srn))	# type:ignore[arg-type]


	def deleteIdentifier(self, ri:str, srn:str) -> None:
		with self.lockIdentifiers:
			self.tabIdentifiers.remove(doc_ids = [ri])		# type:ignore[arg-type,list-item]
		with self.lockStructuredIDs:
			self.tabStructuredIDs.remove(doc_ids = [srn])	# type:ignore[arg-type,list-item]


	def searchIdentifiers(self, ri:Optional[str] = None, 
								srn:Optional[str] = None) -> list[JSON]:
		_r:Document

		# First, find the ri for the srn if one is given. This overrides the ri parameter.
		if srn:
			if (_r := self.tabStructuredIDs.get(doc_id = srn)):	# type:ignore[arg-type, call-overload, assignment]
				ri = _r['ri'] if _r else None 
			else:
				return []
		if ri:
			with self.lockIdentifiers:
				_r = self.tabIdentifiers.get(doc_id = ri)	# type:ignore[arg-type, call-overload, assignment]
				return cast(list[JSON], [_r]) if _r else []
		return []


	def upsertChildResource(self, childResource:JSON, ri:str) -> None:
		# L.isDebug and L.logDebug(f'insertChildResource ri:{ri}')

		with self.lockChildResources:

			# First add a new record
			self.tabChildResources.upsert(Document(childResource, ri))	# type:ignore[arg-type]

			# Then add the child ri to the parent's record
			_pi = childResource['pi']
			if _pi:	# ATN: CSE has no parent
				_r:Document
				_r = self.tabChildResources.get(doc_id = _pi) # type:ignore[arg-type, assignment]
				_ch = _r['ch']
				if not any(ri == _slist[0] for _slist in _ch):
					_ch.append( [ri, childResource['ty']] )
					_r['ch'] = _ch
					self.tabChildResources.update(_r, doc_ids = [_pi])	# type:ignore[arg-type, list-item]

			
	def removeChildResource(self, ri:str, pi:str) -> None:

		# L.isDebug and L.logDebug(f'removeChildResource ri:{ri} pi:{pi}')		
		with self.lockChildResources:

			# First remove the record
			self.tabChildResources.remove(doc_ids = [ri])	# type:ignore[arg-type, list-item]

			# Remove (ri, ty) tuple from parent record, for the given ri
			_r:Document = self.tabChildResources.get(doc_id = pi) # type:ignore[arg-type, call-overload, assignment]
			_ch = _r['ch']
			for _slist in _ch:
				if _slist[0] == ri:
					_ch.remove(_slist)
					_r['ch'] = _ch
					# L.isDebug and L.logDebug(f'removeChildResource _r:{_r}')		
					self.tabChildResources.update(_r, doc_ids = [pi])	# type:ignore[arg-type, list-item]
					break


	def searchChildResourceIDsByParentRIAndType(self, pi:str, ty:Optional[ResourceTypes|list[ResourceTypes]] = None) -> list[str]:
		# First convert ty to a list if it is just an int
		if isinstance(ty, int):
			ty = [ty]
		_r:Document = self.tabChildResources.get(doc_id = pi) #type:ignore[arg-type, call-overload, assignment]
		if _r:
			if ty is None:	# optimization: only check ty once for None (meaining all types are valid)
				return [ c[0] for c in _r['ch'] ]
			return [ c[0] for c in _r['ch'] if c[1] in ty]	# c is a tuple (ri, ty)
		return []

	#
	#	Subscriptions
	#

	def searchSubscriptionReprs(self, ri:Optional[str] = None, 
								  pi:Optional[str] = None) -> Optional[list[JSON]]:
		with self.lockSubscriptions:
			if ri:
				_r:Document = self.tabSubscriptions.get(doc_id =  ri)	# type:ignore[arg-type, call-overload, assignment]
				return cast(list[JSON], [_r]) if _r else []
			if pi:
				return cast(list[JSON], self.tabSubscriptions.search(self.subscriptionQuery.pi == pi))
			return None


	def upsertSubscriptionRepr(self, subscription:JSON, ri:str) -> bool:
		with self.lockSubscriptions:
			return self.tabSubscriptions.upsert(Document(subscription, ri)) is not None 	# type:ignore[arg-type]


	def removeSubscriptionRepr(self, ri:str) -> bool:
		with self.lockSubscriptions:
			return len(self.tabSubscriptions.remove(doc_ids = [ri])) > 0	# type:ignore[arg-type, list-item]


	#
	#	BatchNotifications
	#

	def addBatchNotification(self, batchRecord:JSON) -> bool:
	# def addBatchNotification(self, ri:str, nu:str, notificationRequest:JSON) -> bool:
		with self.lockBatchNotifications:
			return self.tabBatchNotifications.insert(batchRecord) is not None


	def countBatchNotifications(self, ri:str, nu:str) -> int:
		with self.lockBatchNotifications:
			return self.tabBatchNotifications.count((self.batchNotificationQuery.ri == ri) & (self.batchNotificationQuery.nu == nu))


	def getBatchNotifications(self, ri:str, nu:str) -> list[JSON]:
		with self.lockBatchNotifications:
			return cast(list[JSON], self.tabBatchNotifications.search((self.batchNotificationQuery.ri == ri) & (self.batchNotificationQuery.nu == nu)))


	def removeBatchNotifications(self, ri:str, nu:str) -> bool:
		with self.lockBatchNotifications:
			return len(self.tabBatchNotifications.remove((self.batchNotificationQuery.ri == ri) & (self.batchNotificationQuery.nu == nu))) > 0


	#
	#	Statistics
	#

	def searchStatistics(self) -> JSON:
		with self.lockStatistics:
			stats = self.tabStatistics.all()
			return stats[0] if stats else None


	def upsertStatistics(self, stats:JSON) -> bool:
		with self.lockStatistics:
			if len(self.tabStatistics) > 0:
				doc_id = self.tabStatistics.all()[0].doc_id
				return self.tabStatistics.update(stats, doc_ids = [doc_id]) is not None
			else:
				return self.tabStatistics.insert(stats) is not None


	def purgeStatistics(self) -> None:
		with self.lockStatistics:
			self.tabStatistics.truncate()


	#
	#	Actions
	#

	def getAllActionReprs(self) -> list[JSON]:
		with self.lockActions:
			actions = self.tabActions.all()
			return cast(list[JSON], actions) if actions else None
	

	def getActionRep(self, ri:str) -> Optional[JSON]:
		with self.lockActions:
			return cast(list[JSON], self.tabActions.get(doc_id = ri))	# type:ignore[arg-type, call-overload, return-value]


	def searchActionsReprsForSubject(self, subjectRi:str) -> Sequence[JSON]:
		with self.lockActions:
			return self.tabActions.search(self.actionsQuery.subject == subjectRi)
	

	def upsertActionRepr(self, actionRepr:JSON, ri:str) -> bool:
		with self.lockActions:
			return self.tabActions.upsert(Document(actionRepr, ri)) is not None	# type:ignore[arg-type]


	def updateActionRepr(self, actionRepr:JSON) -> bool:
		with self.lockActions:
			return self.tabActions.update(actionRepr, doc_ids = [actionRepr['ri']]) is not None	# type:ignore[arg-type]


	def removeActionRepr(self, ri:str) -> bool:
		with self.lockActions:
			if self.tabActions.get(doc_id = ri):	# type:ignore[arg-type, call-overload]
				return len(self.tabActions.remove(doc_ids = [ri])) > 0	# type:ignore[arg-type, list-item]
			return False


	#
	#	Requests
	#

	def insertRequest(self, req:JSON, ts:float) -> bool:
		with self.lockRequests:
			try:
				# Insert the request, using the timestamp as the document id
				self.tabRequests.insert(Document(req, self.tabRequests.document_id_class(ts)))	# type:ignore[arg-type]

			except Exception as e:
				L.logErr(f'Exception inserting request/response for ts: {ts}', exc = e)
				return False
		return True
	

	def removeOldRequests(self, maxRequests:int) -> None:
		with self.lockRequests:
			# Remove the oldest requests if we have more than maxRequests
			# We could use the len() function instead of retrieving all requests, but 
			# this would actually create a small overhead because most of the time we have 
			# to retrieve all requests anyway.
			if (_a := self.tabRequests.all()):
				if len(_a) >= maxRequests:
					self.tabRequests.remove(doc_ids = [_a[0].doc_id])
	

	def getRequests(self, ri:Optional[str] = None) -> list[JSON]:
		with self.lockRequests:
			if not ri:
				return cast(list[JSON], self.tabRequests.all())
			return cast(list[JSON], self.tabRequests.search(self.requestsQuery.ri == ri))


	def deleteRequests(self, ri:Optional[str] = None) -> None:
		if ri:
			with self.lockRequests:
				self.tabRequests.remove(self.requestsQuery.ri == ri)
		else:
			with self.lockRequests:
				self.tabRequests.truncate()

	#
	#	Schedules
	#

	def getSchedules(self) -> list[JSON]:
		with self.lockSchedules:
			return cast(list[JSON], self.tabSchedules.all())


	def getSchedule(self, ri:str) -> Optional[JSON]:
		with self.lockSchedules:
			return cast(list[JSON], self.tabSchedules.get(doc_id = ri))	# type:ignore[arg-type, call-overload, return-value]
	

	def searchSchedulesForParent(self, pi:str) -> list[JSON]:
		with self.lockSchedules:
			return cast(list[JSON], self.tabSchedules.search(self.schedulesQuery.pi == pi))
	

	def upsertSchedule(self, schedule:JSON, ri:str) -> bool:
		with self.lockSchedules:
			return self.tabSchedules.upsert(Document(schedule, ri)) is not None	# type:ignore[arg-type]


	def removeSchedule(self, ri:str) -> bool:
		with self.lockSchedules:
			return len(self.tabSchedules.remove(doc_ids = [ri])) > 0	# type:ignore[arg-type, list-item]
		


	#
	#	Originators
	#

	def getOriginator(self, originator: str) -> Optional[Tuple[str, OriginatorType]]:
		with self.lockOriginators:
			return cast(Optional[Tuple[str, OriginatorType]], self.tabOriginators.get(doc_id=originator))	# type:ignore[arg-type, call-overload]


	def addOriginator(self, originatorStructure: JSON, originator: str) -> bool:
		with self.lockOriginators:
			return self.tabOriginators.insert(Document(originatorStructure, doc_id=originator)) is not None 	# type:ignore[arg-type]

	
	def removeOriginator(self, originator: str) -> bool:
		with self.lockOriginators:
			return len(self.tabOriginators.remove(doc_ids=[originator])) > 0	# type:ignore[arg-type, list-item]

