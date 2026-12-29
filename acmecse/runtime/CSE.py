#
#	CSE.py
#
#	(c) 2020 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
#	Container that holds references to instances of various managing entities.
#

"""	This module implements various functions for CSE startip, running, resetting, shutdown etc.
	It also provides various global variable that hold fixed configuration values.
	In addition is holds pointers to the various runtime instance of CSE modules, packages etc.
"""

from __future__ import annotations
from typing import Dict, Any, Callable, cast

import atexit, argparse, sys, platform, os, signal, time
from threading import RLock

from ..helpers.BackgroundWorker import BackgroundWorkerPool
from ..etc.Constants import Constants as C, RuntimeConstants as RC
from ..etc.DateUtils import waitFor, utcTime
from ..etc.Utils import runsInIPython
from ..etc.Types import CSEStatus, LogLevel
from ..etc.ResponseStatusCodes import ResponseException

from ..resources.CSEBase import updateCSEBaseAfterStartup


from .CredentialsManager import CredentialsManager
from ..runtime.Configuration import Configuration, ConfigurationError
from ..runtime.ConsoleBase import ConsoleBase
from ..runtime.EventManager import eventManager
from ..runtime.Factory import Factory
from ..runtime.Importer import Importer
from ..runtime.InterceptorManager import interceptorManager
from ..runtime.Logging import Logging as L
from ..runtime.Management import ManagementSupport
from ..runtime.PluginSupport import pluginManager, DependencyError, provide, PluginTimeoutError
from ..runtime.RichViews import RichViews
from ..runtime.ScriptManager import ScriptManager
from ..runtime.Storage import Storage

from ..services.Dispatcher import Dispatcher
from ..services.RequestManager import RequestManager
from ..services.NotificationManager import NotificationManager
from ..services.RegistrationManager import RegistrationManager
from ..services.SecurityManager import SecurityManager
from ..services.Validator import Validator

##############################################################################

# singleton main components. These variables will hold all the various manager
# components that are used throughout the CSE implementation.

console:ConsoleBase = None
""" Runtime instance of the `acmecse.plugins.runtime.Console.Console` or `acmecse.plugins.runtime.MinimalConsole.MinimalConsole`. """

credentialsManager:CredentialsManager = CredentialsManager()
"""	Runtime instance of the `CredentialsManager`. """

dispatcher:Dispatcher = Dispatcher()
"""	Runtime instance of the `Dispatcher`. """

factory:Factory = Factory()
"""	Runtime instance of the resource factory. """

importer:Importer = Importer()
"""	Runtime instance of the `Importer`. """

managementSupport:ManagementSupport = ManagementSupport()
"""	Runtime instance of the `ManagementSupport`. """

richViews:RichViews = RichViews()
"""	Runtime instance of the `RichViews`. """

notification:NotificationManager = NotificationManager()
"""	Runtime instance of the `NotificationManager`. """

registration:RegistrationManager = RegistrationManager()
"""	Runtime instance of the `RegistrationManager`. """

request:RequestManager = RequestManager()
"""	Runtime instance of the `RequestManager`. """

script:ScriptManager = ScriptManager()
"""	Runtime instance of the `ScriptManager`. """

security:SecurityManager = SecurityManager()
"""	Runtime instance of the `SecurityManager`. """

storage:Storage = Storage()
"""	Runtime instance of the `Storage`. """

validator:Validator = Validator()
"""	Runtime instance of the `Validator`. """

# Global variables to hold various (configuation) values.

_cseResetLock = RLock()
""" Internal CSE's lock when resetting. """


##############################################################################


def startup(args:argparse.Namespace, **kwargs:Dict[str, Any]) -> bool:
	"""	Startup of the CSE. Initialization of various global variables, creating and initializing of manager instances etc.
	
		Args:
			args: Startup command line arguments.
			kwargs: Optional, additional keyword arguments which are added as attributes to the *args* object.
		Return:
			False if the CSE couldn't initialized and started. 
	"""
	# Set status
	RC.cseStatus = CSEStatus.STARTING

	# Handle command line arguments and load the configuration
	if not args:
		args = argparse.Namespace()		# In case args is None create a new args object and populate it
		args.configfile	= None
		args.resetdb	= False
		args.loglevel	= None
		args.headless	= False
		for key, value in kwargs.items():
			args.__setattr__(key, value)

	if not Configuration.init(args) and not Configuration._tryConfigFallback(args):
		RC.cseStatus = CSEStatus.STOPPED
		return False

	#
	# init Logging
	#
	L.init()
	L.queueOff()				# No queuing of log messages during startup

	if RC.isDebugMode:
		L.consoleBanner('Console input is disabled', 'ACME CSE is running in Debug mode', type=LogLevel.WARNING)

	# Shut down gracefully on SIGTERM, e.g. from "kill", systemd, or "docker stop".
	# Python's default handling of SIGTERM ends the process without running the atexit handler
	# _shutdown(), so pending database writes would be lost.
	try:
		signal.signal(signal.SIGTERM, _handleSIGTERM)
	except ValueError:	# Only possible in the main thread, e.g. not when the CSE is started from another thread
		L.isWarn and L.logWarn('Cannot install the SIGTERM handler outside of the main thread')

	# Log the Version, Python and platform version

	L.log(f'ACME oneM2M CSE Version: {C.version}')
	L.logDebug(f'Python version: {platform.python_version()}')
	L.logDebug(f'Platform: {platform.platform()}')

	# Log the startup message and configuration

	L.log('Starting CSE')
	L.log(f'CSE-Type: {RC.cseType.name}')
	if Configuration._usingFallbackConfig:	# The console panel is not shown in headless mode
		L.logWarn(Configuration._fallbackInfo)
	if args.printconfig:
		for l in Configuration.print().split('\n'):
			L.log(l)
	
	# set the logger for the backgroundWorkers. Add an offset to compensate for
	# this and other redirect functions to determine the correct file / linenumber
	# in the log output
	BackgroundWorkerPool.setLogger(lambda l,m: L.logWithLevel(l, m, stackOffset=2))
	BackgroundWorkerPool.setJobBalance(	balanceTarget=Configuration.cse_operation_jobs_balanceTarget,
										balanceLatency=Configuration.cse_operation_jobs_balanceLatency,
										balanceReduceFactor=Configuration.cse_operation_jobs_balanceReduceFactor)

	# Starting a start-up guard that will check whether the CSE is still starting up after 
	# a certain time and if so, initiates a shutdown.
	# This guard is only started when the guard delay is set to a value greater than 0.

	def _startupGuard() -> None:
		if RC.cseStatus != CSEStatus.RUNNING:
			L.logErr('CSE startup is taking longer than expected, forcing shutdown')
			forceShutdown(hard = True)

	if Configuration.cse_operation_startup_guardDelay > 0:
		BackgroundWorkerPool.newActor(_startupGuard, delay=Configuration.cse_operation_startup_guardDelay, name='StartupGuard').start()


	try:
		# Provide the main components to the plugin manager, so that they can be injected into 
		# plugins and other components. 
		pluginManager.provide('acmecse.runtime.Factory', factory)
		pluginManager.provide('acmecse.runtime.Importer', importer)
		pluginManager.provide('acmecse.runtime.Storage', storage)
		pluginManager.provide('acmecse.runtime.CredentialsManager', credentialsManager)
		pluginManager.provide('acmecse.runtime.InterceptorManager', interceptorManager)		
		pluginManager.provide('acmecse.services.Dispatcher', dispatcher)	
		pluginManager.provide('acmecse.services.NotificationManager', notification)
		pluginManager.provide('acmecse.services.RegistrationManager', registration)
		pluginManager.provide('acmecse.services.RequestManager', request)
		pluginManager.provide('acmecse.services.SecurityManager', security)
		pluginManager.provide('acmecse.services.Validator', validator)
		pluginManager.provide('acmecse.runtime.ScriptManager', script)
		pluginManager.provide('acmecse.runtime.Management', managementSupport)
		pluginManager.provide('acmecse.runtime.RichViews', richViews)


		# TODO provide the eventmanger as well? Check the usage in ACME modules

		# TODO add a FORCESHUTDOWN event

		
		# Initialize the plugin manager
		# This loads, configures and validates the plugins as well
		pluginManager.startup()					# Initialize and starts
		importer.initialize()					# Call the initialize method
		
		# Start the database plugins and the storage first
		pluginManager.start(tags=['acme', 'database'])	

		# Initialize the storage manager
		storage.initialize()					

		# Before initializing other components, import the resource policies
		importer.importResourcePolicies()		

		# Initialize other components
		credentialsManager.initialize()
		registration.initialize()
		validator.initialize()
		dispatcher.initialize()	
		security.initialize()
		request.initialize()
		script.initialize()	
		notification.initialize()
		
		# Start the remaining plugins
		pluginManager.start(tags=['acme', 'binding'])
		pluginManager.start(tags=['acme', 'core'])	
		pluginManager.start(tags=['acme', 'interceptor'])
		pluginManager.start(tags=['acme', 'remote'])
		pluginManager.start(tags=['acme', 'ui'])


		# Check whether all plugin dependencies are resolved. 
		# This is done after starting the plugins to give them a chance to resolve their dependencies. 
		# If this fails, we cannot continue with the CSE startup.
		pluginManager.setupFinished()				
		
		# Import attribute, flexContainer and enum policies, and configuration documentation
		#
		# After this, the CSE reads the scripts from the default and runtime init directories.
		# It also runs the init script, if there is one. 
		#
		# When this fails, we cannot continue with the CSE startup
		if not importer.importPolicies() or not importer.importScripts():
			return False
		
		# At this point we may have to update the <CSEBase> resource because the configuration of the CSE
		# may have changed.
		updateCSEBaseAfterStartup()
		
		# Start any non-ACME plugins 
		pluginManager.start(excludedTags=['acme'])

		# event.cseBootstrap()	# Send an event that the CSE bootstrap finished. This is executed after all components are initialized and started, but before importing policies and scripts.

	# Note: In case of an error the status stays STARTING. When the program ends, _shutdown() then
	# stops the components that were already started, and closes the database.
	except ResponseException as e:
		L.logErr(f'Error during startup: {e.dbg}')
		return False
	except KeyError as e:
		L.logErr(f'Error during startup: {e}')
		return False
	except (DependencyError, ValueError) as e:
		L.logErr(f'Error during startup: {e}')
		return False
	except PluginTimeoutError as e:
		L.logErr(f'Plugin timeout error during startup: {e}')
		RC.cseStatus = CSEStatus.STOPPED
		forceShutdown(hard = True)
	except ConfigurationError as e:
		Configuration._error(str(e))
		return False
	except Exception as e:
		L.logErr(f'Error during startup: {e}', exc=e)
		return False
	except KeyboardInterrupt:
		# Ctrl-C during startup. This is not an error. The status stays STARTING, so that the CSE
		# is shut down properly, and the database is closed, when the program ends.
		L.isInfo and L.log('CSE startup interrupted')
		return False

	# Enable log queuing
	L.queueOn()	


	# Give the CSE a moment (2s) to experience fatal errors before printing the start message

	def _startUpFinished() -> None:
		"""	Internal function to print the CSE startup message after a delay
		"""
		RC.cseStatus = CSEStatus.RUNNING
		RC.startupTime = utcTime()	# Set the startup time when the CSE is fully started and running

		# Send an event that the CSE startup finished
		eventManager.cseStartup()	# type: ignore

		L.console('CSE started')
		L.log('CSE started')

	BackgroundWorkerPool.newActor(_startUpFinished, 
							   	  delay=Configuration.cse_operation_startup_delay if RC.isHeadless else Configuration.cse_operation_startup_delay / 2.0, 
								  name='Delayed_startup_message').start()
	
	return True


@provide('acmecse.runtime.CSE.shutdown')
def shutdown() -> None:
	"""	Gracefully shutdown the CSE programmatically. This will end the main console loop
		to terminate.

		The actual shutdown happens in the _shutdown() method.
	"""
	if RC.cseStatus in [ CSEStatus.SHUTTINGDOWN, CSEStatus.STOPPED ]:
		return
	
	# indicating the shutting down status. When running in another environment the
	# atexit-handler might not be called. Therefore, we need to set it here
	if RC.cseStatus != CSEStatus.SHUTTINGDOWNRESTART:	# only set this if we are not restarting
		RC.cseStatus = CSEStatus.SHUTTINGDOWN
	if console:
		console.stop()				# This will end the main run loop.
	
	if runsInIPython():
		L.console('CSE shut down complete', nlb=True)


def _handleSIGTERM(signum: int, frame: Any) -> None:
	"""	Handle SIGTERM like the quit command of the console: raise *SystemExit* in the main thread.
		This also interrupts a blocking console key read. The atexit handler `_shutdown()` then
		shuts down the CSE and closes the databases.

		Args:
			signum: The signal number.
			frame: The current stack frame. Ignored.
	"""
	L.isInfo and L.log('Received SIGTERM')
	_waitForReset()	# Wait here, before the interpreter shuts down, so that a running reset can still finish normally
	sys.exit(0)


def _waitForReset() -> None:
	"""	Wait until a running CSE reset has finished.

		The lock is reentrant, so this doesn't block if the reset runs in the current thread,
		e.g. when the reset itself ended the program.
	"""
	if RC.cseStatus == CSEStatus.RESETTING:
		L.isInfo and L.log('Waiting for the CSE reset to finish')
		with _cseResetLock:
			pass


@atexit.register
def _shutdown() -> None:
	"""	Shutdown the CSE, e.g. when receiving a keyboard interrupt or at the end of the programm run.
	"""
	if RC.cseStatus not in [CSEStatus.RUNNING, CSEStatus.SHUTTINGDOWNRESTART, CSEStatus.STARTING, CSEStatus.RESETTING]:
		# Nothing to shut down, e.g. after a failed startup or a completed shutdown. 
		# But write the log messages that are still in the queue.
		L.logger and L.finit()
		return

	# Let a running reset finish first, so that it doesn't work on a database that is being closed.
	_waitForReset()

	L.console('CSE shutting down now', nlb=True)
	
	# The status STOPPINGRESTART is used to indicate that the CSE is shutting down to restart.
	# This is a normal shutdown but in the end the CSE process will return with a special exit code
	# to indicate that the CSE is restarting. This code is 82 (ASCII code for 'R').
	_cseStatus = RC.cseStatus	
	RC.cseStatus = CSEStatus.SHUTTINGDOWN
	L.queueOff()
	L.isInfo and L.log('CSE shutting down')

	def _step(name:str, func:Callable[[], Any]) -> None:
		"""	Run a single shutdown step. An error in one step must not prevent the following steps, 
			especially closing the database. This happens e.g. when the CSE is stopped during startup
			and some components aren't initialized yet.
		"""
		try:
			func()
		except Exception as e:
			if _cseStatus == CSEStatus.STARTING:
				L.isDebug and L.logDebug(f'Error during shutdown ({name}) while starting up: {e}')
			else:
				L.logErr(f'Error during shutdown ({name}): {e}', exc=e)

	if eventManager:	# send shutdown event
		_step('shutdown event', eventManager.cseShutdown) 	# type: ignore
	
	if pluginManager:
		# Indicate the pluginManager that we are now shutting down
		_step('plugins', pluginManager.shutdownStarted)

		# Shutdown any non-ACME plugins
		_step('plugins', lambda: pluginManager.stop(excludedTags=['acme']))

		# Stop all the plugins, except the database plugins, which are needed during shutdown 
		# This leaves only the database plugins running
		_step('plugins', lambda: pluginManager.stop(tags=['acme', 'ui']))
		_step('plugins', lambda: pluginManager.stop(tags=['acme', 'remote']))
		_step('plugins', lambda: pluginManager.stop(tags=['acme', 'interceptor']))
		_step('plugins', lambda: pluginManager.stop(tags=['acme', 'core']))

	# Shutdown the services and the storage
	for service in (script, notification, request, dispatcher, security, validator, registration, storage):
		if service:
			_step(type(service).__name__, service.shutdown)

	if pluginManager:
		_step('plugins', lambda: pluginManager.stop(tags=['acme', 'database']))
		_step('plugins', lambda: pluginManager.stop(tags=['acme', 'bindings']))

		# This shutdowns all plugins, stopping the ones that are still running
		_step('plugins', pluginManager.shutdown)

	L.isInfo and L.log('CSE shut down complete')
	L.console('CSE shut down complete', nlb=True)

	L.finit()
	RC.cseStatus = CSEStatus.STOPPED

	# If the CSE is stopping to restart, we exit with a special exit code
	if _cseStatus == CSEStatus.SHUTTINGDOWNRESTART:
		os._exit(82) 


@provide('acmecse.runtime.CSE.forceShutdown')
def forceShutdown(hard:bool = False) -> None:
	"""	Force shutdown the CSE.

		This is different for different platforms. On Windows, we send a SIGINT to the process,
		while on other platforms we raise a SIGINT signal. This is to ensure that the CSE can
		shutdown gracefully, even if the main thread is blocked or busy.

		This function might not return, e.g. when running under Windows, where the process is killed.

		Args:
			hard: If True, then on non-Windows platforms the process exits immediately with exit code 1,
				without a graceful shutdown. This is for situations where a graceful shutdown might hang
				as well, e.g. when the startup takes too long or a plugin timed out.
	"""
	_platform = platform.system()
	L.isDebug and L.logDebug(f'Forcing CSE shutdown (Platform: {_platform})')

	if pluginManager.textUI and pluginManager.textUI.tuiApp:	# Shutdown the TextUI first
		pluginManager.textUI.shutdown()	
		import time as _time
		_time.sleep(1)	 			# Give the TextUI a moment to shutdown

	# Platform specific shutdown
	# On Windows, we send a SIGINT to the process, which will be caught by the main thread
	match _platform:
		case 'Windows':
			_shutdown()
			os.kill(os.getpid(), signal.SIGINT)
		case _:
			if hard:
				os._exit(1)		# Exit with a non-zero code to indicate failure. This is especially important when running in a containerized environment, where the process might be automatically restarted.
			# Shutdown the CSE gracefully. Prefer SIGTERM, which is handled by our own handler. SIGINT is ignored
			# when the CSE was started in the background by a non-interactive shell (e.g. "acmecse &" in a script).
			# SIGINT is only used if the SIGTERM handler could not be installed, e.g. when the CSE is not running
			# in the main thread.
			signal.raise_signal(signal.SIGTERM if signal.getsignal(signal.SIGTERM) is _handleSIGTERM else signal.SIGINT)


@provide('acmecse.runtime.CSE.resetCSE')
def resetCSE() -> None:
	""" Reset the CSE: Clear databases and import the resources again.
	"""
	with _cseResetLock:
		RC.cseStatus = CSEStatus.RESETTING
		L.isWarn and L.logWarn('Resetting CSE started')
		L.enableScreenLogging = Configuration.logging_enableScreenLogging	# Set screen logging to the originally configured values

		L.setLogLevel(cast(LogLevel, Configuration.logging_level))
		L.queueOff()	# Disable log queuing for restart
		
		# Pause all binding plugins to stop receiving requests during reset.
		pluginManager.pausePlugins(tags=['acme', 'binding'])
		# Restart all plugins, except core plugins. They are restarted via an event
		pluginManager.restartPlugins(tags=['acme', 'core'])	
		pluginManager.restartPlugins(tags=['acme', 'ui'])	

		storage.purge()

		pluginManager.restartPlugins(excludedTags=['acme'])

		# The following event is executed synchronously to give every component
		# a chance to finish
		eventManager.cseReset()	# type: ignore [attr-defined]

		# We only import policies, documentation and scripts during restart
		# But we don't import the resource policies again.
		if not importer.importPolicies() or not importer.importScripts():
			pluginManager.textUI and pluginManager.textUI.shutdown()
			L.logErr('Error during import')
			sys.exit()	# what else can we do?

		# Update the <CSEBase> resource after startup to reflect any configuration changes
		updateCSEBaseAfterStartup()

		# Unpause all binding plugins to start receiving requests again after reset.
		pluginManager.unpausePlugins(tags=['acme', 'binding'])	

		# Restart remote plugins after the main
		pluginManager.restartPlugins(tags=['acme', 'remote'])	


		# Enable log queuing again
		L.queueOn()

		# Send restarted event
		eventManager.cseRestarted()	# type: ignore [attr-defined]   

		RC.cseStatus = CSEStatus.RUNNING
		RC.startupTime = utcTime()	# Set the startup time when the CSE is fully started and running
		L.isWarn and L.logWarn('Resetting CSE finished')


def restartCSE() -> None:
	"""	Restart the CSE. This actually shuts down and terminates the CSE but with a special exit code 
		to indicate that the CSE should be restarted. 
	"""
	if RC.cseStatus != CSEStatus.RUNNING:
		L.logErr('CSE is not running, cannot restart')
		return
	L.isWarn and L._log(LogLevel.WARNING, 'Restarting CSE', immediate=True)
	if console:
		console.stop()
	_shutdown()
	RC.cseStatus = CSEStatus.SHUTTINGDOWNRESTART


def run() -> None:
	"""	Run the CSE.

		Raises:
			TimeoutError: If the CSE does not start within the specified time.
	"""
	timeout = Configuration.cse_operation_startup_delay * 3
	startTime = time.time()
	if waitFor(timeout, lambda: RC.cseStatus==CSEStatus.RUNNING):
		if console:
			console.run()
	elif time.time() - startTime < timeout:
		# waitFor() only returns early when it was interrupted, e.g. by Ctrl-C. This is not an error.
		# The CSE is shut down when the program ends.
		L.isInfo and L.log('CSE startup interrupted')
	else:
		raise TimeoutError(L.logErr(f'CSE did not start within {timeout} seconds'))


@provide('acmecse.runtime.CSE.setConsole')
def setConsole(consoleInstance: ConsoleBase) -> None:
	"""	Set the console instance for the CSE. This is used to set the console instance from the main console plugin.

		Args:
			consoleInstance: The console instance to set.
	"""
	global console
	console = consoleInstance


# @event.cseStartup
# def testEvent(name: str) -> None:
# 	print(f'Event {name} received')
