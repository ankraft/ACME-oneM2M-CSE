#
#	DiskTools.py
#
#	(c) 2026 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
"""	Functions to determine the disk usage and the mount point of a volume.

	On macOS with Python 3.12, ``shutil.disk_usage()`` reports wrong values for volumes larger than 16 TiB. It uses
	``statvfs()``, whose block counts are only 32 bits wide on macOS, so the total size (and the free space, if it is
	larger than 16 TiB) wraps around. For example, a 23 TB network volume was reported with a total size of 5.4 TB,
	but with 9.5 TB free. Therefore, on macOS with Python 3.12 this module calls ``statfs()`` via *ctypes*, which uses
	64-bit block counts (this is also what *df* does). With Python 3.13 or newer, on all other platforms, and if the
	call fails, it uses ``shutil.disk_usage()``.

	Note:
		Python 3.13 fixed ``shutil.disk_usage()`` on macOS (checked with Python 3.13.2 and 3.15.3 on 2026-12-27).
		Python 3.12.1 still has the bug. Remove the macOS-specific code when support for Python 3.12 is dropped.
"""

from __future__ import annotations
from typing import NamedTuple, Optional, Callable, Any
import ctypes, ctypes.util, os, pathlib, platform, shutil, sys


_useDarwinStatfs = sys.platform == 'darwin' and sys.version_info < (3, 13)
""" Whether to determine the disk usage with the macOS *statfs()* function instead of ``shutil.disk_usage()``,
	which reports wrong values for large volumes on macOS before Python 3.13. """


class DiskUsage(NamedTuple):
	"""	Disk usage of a volume.
	"""
	total: int
	""" Total size of the volume in bytes. """
	used: int
	""" Used space in bytes. """
	free: int
	""" Free space in bytes that is available to unprivileged users. """
	mountPoint: str
	""" The mount point of the volume. """


def diskUsage(path: str|pathlib.Path) -> DiskUsage:
	"""	Get the disk usage and the mount point of the volume that holds a path.

		Args:
			path: An existing path on the volume.

		Return:
			The disk usage of the volume.

		Raises:
			OSError: If the disk usage cannot be determined, e.g. because the path does not exist.
	"""
	if _useDarwinStatfs and (usage := _darwinDiskUsage(path)) is not None:
		return usage
	total, used, free = shutil.disk_usage(path)
	return DiskUsage(total, used, free, _findMountPoint(path))


def _findMountPoint(path: str|pathlib.Path) -> str:
	"""	Find the mount point of a path by walking up the directory tree.

		Args:
			path: An existing path.

		Return:
			The mount point. The root directory is always a mount point.
	"""
	mountPoint = pathlib.Path(path).absolute()
	while not os.path.ismount(mountPoint) and mountPoint != mountPoint.parent:
		mountPoint = mountPoint.parent
	return str(mountPoint)


#
#	macOS
#

class _DarwinStatFS(ctypes.Structure):
	"""	The macOS *struct statfs* with 64-bit inodes (the default since macOS 10.6), see *man 2 statfs*.
	"""
	_fields_ = [
		('f_bsize', ctypes.c_uint32),			# fundamental file system block size
		('f_iosize', ctypes.c_int32),			# optimal transfer block size
		('f_blocks', ctypes.c_uint64),			# total data blocks in file system
		('f_bfree', ctypes.c_uint64),			# free blocks in file system
		('f_bavail', ctypes.c_uint64),			# free blocks available to non-superuser
		('f_files', ctypes.c_uint64),			# total file nodes in file system
		('f_ffree', ctypes.c_uint64),			# free file nodes in file system
		('f_fsid', ctypes.c_int32 * 2),			# file system id
		('f_owner', ctypes.c_uint32),			# user that mounted the file system
		('f_type', ctypes.c_uint32),			# type of file system
		('f_flags', ctypes.c_uint32),			# copy of mount exported flags
		('f_fssubtype', ctypes.c_uint32),		# file system subtype
		('f_fstypename', ctypes.c_char * 16),	# file system type name
		('f_mntonname', ctypes.c_char * 1024),	# directory on which the file system is mounted
		('f_mntfromname', ctypes.c_char * 1024),# mounted file system
		('f_flags_ext', ctypes.c_uint32),		# extended flags
		('f_reserved', ctypes.c_uint32 * 7),	# reserved for future use
	]
	"""	The fields of the structure as (name, ctypes type) pairs, as required by *ctypes*.
		Their order and types must match the C structure exactly, because *statfs()* writes into
		the memory at these offsets. Each field is accessible as an attribute of the same name,
		e.g. *f_blocks*. """


_darwinStatfs: Optional[Callable[..., Any]] = None
""" The macOS *statfs()* function, loaded on first use. """

_darwinStatfsLoaded = False
""" Whether loading the macOS *statfs()* function has been attempted. """


def _loadDarwinStatfs() -> Optional[Callable[..., Any]]:
	"""	Load the macOS *statfs()* function with 64-bit inodes from the C library.

		Return:
			The function, or None if it cannot be loaded.
	"""
	try:
		libc = ctypes.CDLL(ctypes.util.find_library('c'), use_errno=True)
		# On Intel Macs the plain "statfs" symbol uses the old structure with 32-bit block counts.
		# The variant with 64-bit inodes and 64-bit block counts is "statfs$INODE64".
		# On Apple Silicon there is only the new variant, named "statfs".
		func = libc['statfs$INODE64'] if platform.machine() == 'x86_64' else libc['statfs']
		func.argtypes = [ ctypes.c_char_p, ctypes.POINTER(_DarwinStatFS) ]
		func.restype = ctypes.c_int
		return func
	except (OSError, AttributeError):
		return None


def _darwinDiskUsage(path: str|pathlib.Path) -> Optional[DiskUsage]:
	"""	Get the disk usage of a volume on macOS with *statfs()*.

		Args:
			path: An existing path on the volume.

		Return:
			The disk usage, or None if the *statfs()* function is not available.

		Raises:
			OSError: If *statfs()* fails, e.g. because the path does not exist.
	"""
	global _darwinStatfs, _darwinStatfsLoaded
	if not _darwinStatfsLoaded:
		_darwinStatfs = _loadDarwinStatfs()
		_darwinStatfsLoaded = True
	if _darwinStatfs is None:
		return None

	result = _DarwinStatFS()
	if _darwinStatfs(os.fsencode(path), ctypes.byref(result)) != 0:
		errno = ctypes.get_errno()
		raise OSError(errno, os.strerror(errno), str(path))

	# Same calculation as shutil.disk_usage()
	return DiskUsage(total=result.f_blocks * result.f_bsize,
					 used=(result.f_blocks - result.f_bfree) * result.f_bsize,
					 free=result.f_bavail * result.f_bsize,
					 mountPoint=os.fsdecode(result.f_mntonname))
