#
#	TinyDBBufferedStorage.py
#
#	(c) 2023 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
"""	This module provides a storage driver class for TinyDB that implements a buffered and atomic disk write.
"""

import _thread as Thread
import os, json, logging
from threading import Event
from time import sleep
from typing import Optional, Dict, Any, Callable
from tinydb.storages import JSONStorage
from ..etc.Utils import writeFileDurably, fsyncDirectory


class TinyDBBufferedStorage(JSONStorage):
	"""	Storage driver class for TinyDB that implements a buffered disk write.

		The data is kept in memory. Changes are written by a separate thread after a short delay.
		Each write replaces the database file atomically, so that after a crash or a power loss
		the file contains either the previous or the new state, but never a partly written one.

		If a write fails, e.g. because the disk is full, the changes stay in memory and the write
		is retried. The database file is not changed by a failed write.
	"""

	__slots__ = (
		'_writeEvent',
		'_writeDelay',
		'_shutdownLock',
		'_running',
		'_shutting_down',
		'_changed',
		'_data',
		'_path',
		'_encoding',
		'_logger',
		'_writeFailed',
	)
	""" Define slots for instance variables. """

	retryDelay:int = 10
	"""	Time to wait before retrying a failed write, in seconds. """


	def __init__(self, path:str,
			  		   create_dirs:bool = False,
					   encoding:str = None,
					   access_mode:str = 'r+',
					   write_delay:int = 1,
					   logger:Callable[[int, str], None] = logging.log,
					   **kwargs:Any) -> None:
		"""	Initialization of the storage driver.

			This initializer adds the new parameters *write_delay* and *logger* to the initialization of TinyDB's *JSONStorage* base class.

			Args:
				path: Where to store the JSON data.
				access_mode: Mode in which the file is opened.
				encoding: The encoding character set for the database file
				create_dirs: Whether the directory structure to the database file should be created or not.
				write_delay: Time to wait before writing a changed database buffer, in seconds.
				logger: Function to log messages, with a log level of the *logging* module and a message.
				kwargs: Any other argument. These are passed to *json.dumps()* when writing.
		"""
		self._path = path
		""" Path of the database file. """
		self._encoding = encoding
		""" Encoding of the database file. """
		self._logger = logger
		""" Function to log messages. """

		# A temporary file left over from an interrupted write is incomplete. The database file itself
		# is still intact, because it is only replaced after the temporary file was written completely.
		self._removeTempFile()

		super().__init__(path, create_dirs, encoding, access_mode, **kwargs)

		self._shutdownLock = Thread.allocate_lock()
		""" Internal lock when shutting down the database. """
		self._writeEvent = Event()
		""" Event instance to notify when a write happened. """
		self._running = True
		""" Indicating that the database is open and in use. """
		self._shutting_down = False
		""" Indicator that the database is closing. This is different from `_running`. """
		self._changed = False
		""" Indicator that the write buffer is *dirty* and needs to be written. """
		self._writeFailed = False
		""" Indicator that the last write failed. Used to log a failure and the recovery only once. """
		self._writeDelay:int = write_delay
		""" Time to wait before writing a changed database buffer, in seconds. """
		self._data:Dict[str, Dict[str, Any]] = {}
		""" The actual database data, which is also strored in memory as a buffer. """

		# finishing init. Read the data for the first time
		self._data = super().read()

		# The data is kept in memory from now on, and the file is replaced on each write.
		# Close the handle, because on Windows an open file cannot be replaced.
		self._handle.close()
		self._handle = None
		"""	The file handle of TinyDB's *JSONStorage* base class. It is only used to read the database file
			during initialization, and is always *None* afterwards. Writes go through `_writeFile()` instead. """

		# only start the file write thread at all if the access mode is not read only
		if self._mode == 'r+':
			self._shutdownLock.acquire()	# Taken here, so that close() waits even if the thread hasn't started yet. The thread releases it.
			Thread.start_new_thread(self._fileWriter, ())


	def write(self, data:Dict[str, Dict[str, Any]]) -> None:
		"""	Write the current state of the database to the storage.

			This is not done directly, but it is indicated that the data has changed and should be written during
			the next phase of the buffered write.

			Args:
				data: The current state of the database.
		"""
		if not self._mode == "r+":
			raise PermissionError('DB Storage is openend as read-only')
		self._data = data
		self._changed = True
		self._writeEvent.set()


	def _fileWriter(self) -> None:
		"""	Worker for the file writer thread. The shutdown lock is already taken in *__init__()*.
		"""
		try:
			while self._running:
				# Wait for a change. The event is cleared *before* writing, so that a change
				# that happens during a write sets it again and is written in the next round.
				self._writeEvent.wait()
				self._writeEvent.clear()
				if not self._changed:
					continue

				# After a dirty buffer (ie. when the event occurs) there will be
				# a short delay, to prevent trashing.
				for _ in range(int(self._writeDelay)):
					if self._shutting_down:
						break
					sleep(1)

				if not self._writeChanges():
					# Wait before retrying, but not when shutting down
					for _ in range(self.retryDelay):
						if self._shutting_down:
							break
						sleep(1)
					self._writeEvent.set()

			# Last chance to write changes that were made while shutting down, or that failed before
			if self._changed and not self._writeChanges():
				self._logger(logging.ERROR, f'Database file could not be written while shutting down. Changes since the last successful write are lost: {self._path}')
		finally:
			self._shutdownLock.release()


	def _writeChanges(self) -> bool:
		"""	Write the current data to the database file, and handle errors.

			Return:
				True if the data was written, False if writing failed and should be retried.
		"""
		self._changed = False
		try:
			self._writeFile(self._data)
		except RuntimeError:
			# The data was changed by another thread while it was serialized. This is not
			# an error: try again with the next round.
			self._changed = True
			self._writeEvent.set()
			return True
		except Exception as e:
			self._changed = True	# Keep the changes for the next attempt
			if not self._writeFailed:
				self._writeFailed = True
				self._logger(logging.ERROR, f'Cannot write database file: {self._path}: {e}. Changes are kept in memory, retrying every {self.retryDelay} seconds')
			return False
		if self._writeFailed:
			self._writeFailed = False
			self._logger(logging.INFO, f'Database file written again: {self._path}')
		return True


	def _writeFile(self, data:Dict[str, Dict[str, Any]]) -> None:
		"""	Write the data atomically: write it to a temporary file, force it to disk, and
			then replace the database file with it. After a crash or power loss the database
			file contains either the previous or the new state, never a partly written one.

			Args:
				data: The current state of the database.
		"""
		tmpPath = f'{self._path}.tmp'
		writeFileDurably(tmpPath, json.dumps(data, **self.kwargs), self._encoding)	# Same serialization as TinyDB's JSONStorage
		os.replace(tmpPath, self._path)	# Atomic on POSIX and on Windows (same volume)
		fsyncDirectory(os.path.dirname(os.path.abspath(self._path)))	# Make the replacement itself durable


	def snapshot(self) -> str:
		"""	Return the current in-memory state of the database, serialized in the same way as the database file.

			The caller must make sure that the data is not changed while it is serialized, e.g. by holding
			the locks of all tables in this database.

			Return:
				The serialized database.
		"""
		return json.dumps(self._data, **self.kwargs)


	@property
	def encoding(self) -> Optional[str]:
		"""	The encoding of the database file.
		"""
		return self._encoding


	def _removeTempFile(self) -> None:
		"""	Remove a temporary file from an interrupted write, if there is one.
		"""
		try:
			os.remove(f'{self._path}.tmp')
			self._logger(logging.WARNING, f'Removed an incomplete temporary database file from an interrupted write: {self._path}.tmp')
		except FileNotFoundError:
			pass


	def read(self) -> Optional[Dict[str, Dict[str, Any]]]:
		"""	Read the current state.

			This just returns the in-memory representation of the database.

			Return:
				Return the current state.
		"""

		return self._data


	def close(self) -> None:
		"""	Write any dirty database files and close all handles.
		"""
		self._shutting_down = True		# Skip the write delay and retry waits
		self._running = False			# Terminate the _fileWriter loop. It writes pending changes before it ends.
		self._writeEvent.set()			# Wake up the _fileWriter
		self._shutdownLock.acquire()	# Wait for the _fileWriter to finish
		if self._handle is not None:
			self._handle.close()
			self._handle = None
