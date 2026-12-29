[← README](README.md) 


# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Calendar Versioning](https://calver.org).


## [2027.DEV] - unreleased 

### Added

### Experimental

### Changed

### Fixed

### Removed


## [2026.12] - 2026-12-29

### Added
- [CSE] Added support for the notification's *subscribedTo* attribute.
- [CSE] Added timeout support for plugin methods. The timeout can be configured globally in the configuration file or set individually for each plugin method via the plugin decorators.
- [CSE] Added first support for intercepting requests and responses in the CSE. This allows to hook into the CSE's request processing and to modify requests and responses before they are processed by the CSE or sent to a target. This is an ESTIMED project contribution.
- [CSE] Moved common pre-processing logic to an interceptor plugin.
- [CSE] Moved request recording to an interceptor plugin.
- [CSE] Added support for the &lt;container> *maxByteSizePerInstance* (mbis) attribute.
- [CSE] Added support for the JSON-path content filter query in discovery requests. This allows to filter &lt;CIN> resources based on their content attribute.
- [CSE] Added initial support for validating attributes based on the release version indicator (rvi) in requests. This allows to validate whether an attribute is allowed for a specific release version of the oneM2M standard.
- [CSE] Added support for Trigger Requests and a TriggerManager that handles requests through plugins. A default TriggerRequestHandler plugin is provided that supports testing the trigger request functionality. This is an ESTIMED project contribution.
- [CSE] Added validation of *m2m:externalID* types, e.g. for M2M-EXT-ID attributes.
- [CSE] Added support for the *m2m:triggerRecipientID* types, e.g. for triggerRecipientID attributes.
- [CSE] Added first support for Dynamic Authorization and the &lt;DAC> resource. This is not yet fully implemented.
- [CSE] Added support for importing resource type policies from the user-provided *init* directory. If a resource type definition in the user-provided *init* directory uses the same resource type name as one already defined in the primary *init* directory, the user-provided definition replaces the existing one.
- [CSE] Added support for outgoing HTTP connection pooling, including configuration of the number of distinct peer hosts and the maximum number of connections per host. This reduces the overhead of repeatedly establishing connections to the same peers.
- [CSE] Added update of some attributes of the &lt;CSEBase> resource after startup or reset to reflect any configuration changes. Thanks to SeungMyeong Jeong for the idea.
- [CSE] Added and much improved support for release version indicator (rvi) based attribute validation, including recursive removal of invalid attributes from sent requests and responses. This is an ESTIMED project contribution.
- [CSE] Added validation for point-of-access (poa) attributes to ensure it contains a valid POA URL.
- [CSE] Added the *backupFailed* event, which is raised when a backup of the database or of the configuration file fails, so that plugins can react, e.g. by sending a notification.
- [DATABASE] Much improved handling of database backups and backup generations, including support for periodic backups and removal of old backups. This is an ESTIMED project contribution.
- [DATABASE] Added the configuration settings [database] *backupCount* and *backupInterval*. This is an ESTIMED project contribution.
- [DATABASE] Improved support for atomic *TinyDB* database file writes. This is an ESTIMED project contribution.
- [DATABASE] Database files that could not be written, e.g. because the disk is full, are kept in memory and the write is retried periodically. This is an ESTIMED project contribution.
- [MGMT] Added reloading of HTTP and WebSocket authentication credentials to the management API.
- [MGMT] Added support for retrieving basic and auth token information via the management API.
- [MGMT] Added return of attribute, resource type, and flexcontainer policies to the management API.
- [MGMT] Added support for setting HTTP and WS credentials (basic and auth token) via the management API.
- [MGMT] Added specific support for username / token authentication for management and structure endpoints.
- [MGMT] Added support for updating the configuration file via the management interface, with automatic backups and fallback to the last working configuration. Backups can be listed, retrieved, and restored via the management interface. This is an ESTIMED project contribution.
- [MGMT] Added support for retrieving storage usage information via the management API.
- [CONSOLE] Added support for displaying plugin informations in the console output.
- [CONSOLE] Added support to display access information for individual resources in the console output.
- [TUI] Updated the TUI to display plugin informations in a status sub-tab.
- [TUI] Added sub-tab for displaying access information for individual resources in the TUI.
- [TESTS] Added printing of the current resource tree to verbose output of requests.
- [TESTS] Added hurl request files for simple (performance) testing.
- [TESTS] Added support for wildcards in test case names for the `--run-tests` command line argument. This allows to run all test cases that match a certain pattern.
- [MISC] Added a startup guard for the CSE to force a shutdown if the CSE does not start within a certain time. 
- [MISC] Added a helper module to send push notifications via the Pushover service.
- [MISC] Implemented a first version of a Dynamic Authorization Service (DAS) server, including basic handling of dynamic authorization requests and responses. This needs further development to fully support all required functionality. It lives in the *tools/DAS Server* directory.

### Experimental
- [CSE] Added support for the [storage] ManagementObject specialization. This implementation is preliminary and may change depending on the final definition of the storage ManagementObject specialization in TS-0001 and TS-0004.
- [CSE] Added *M2M-Ext-ID* and *Trigger-Recipient-ID* attributes to the &lt;CSEBase> resource. The reason to add these attributes is to have a place for these values because they are needed when creating a &lt;remoteCSE> resource. 
- [CSE] Added experimental support to allow the &lt;CNT> and &lt;LCP> resource types under &lt;NOD> resources. This is an ESTIMED project contribution.

### Changed
- [CSE] Fixed wrong file names for TinyDB database files. This was introduced in the last release. THIS IS A BREAKING CHANGE. Old database files must be renamed to the correct format which is `<db>-<SP-ID>-<CSE-ID>.json`. 
- [CSE] The onboarding process now gives every CSE access for registering to a CSE. The value for the [cse.registration].allowedCSROriginators setting is now `/*`.
- [CSE] Refactored the security access checking mechanism to use the new `checkAccess` method that simplifies checks by using exceptions instead of manual conditionals.
- [CSE] Updated &lt;SUB> CREATE and UPDATE procedures to validate the *enableEventNotificationOriginator* attribute correctly.
- [DATABASE] Database backups are now stored in sub-directories of the backup directory, named by the UTC time of the backup. This is an ESTIMED project contribution.
- [MGMT] Management commands that change the CSE's state must now be sent as POST requests: *reset*, *restart*, *shutdown*, *loglevel/&lt;level>*, *requests/enable*, *requests/disable*, *registrations/refresh*, and *creds/reload*. GET requests are now only used to retrieve information. THIS IS A BREAKING CHANGE.
- [MISC] Python 3.12 is now the minimum required version to run the CSE, because some libraries no longer provide security fixes for Python 3.11. The Docker image now uses Python 3.13.

### Fixed
- [CSE] Fixed &lt;ACP> *accessControlOriginators* wildcard matching to follow TS-0003's rules: a "*" no longer matches across a "/", and matching is now aware of absolute, SP-relative, and CSE-relative addressing. Added validation to reject a "*" that is not the last character of a segment. Added test cases for this.
- [CSE] Fixed the access check for inherited ACPs, which did not pass the request and the target resource to the parent's check.
- [CSE] Fixed validation of the *resourceName*, *resourceID*, and *parentID* attributes to reject invalid characters.
- [CSE] Fixed AE-ID recognition to allow "/Sabc" as a valid AE-ID, but not "/Cabc". 
- [CSE] Fixed missing RETRIEVE permission check when creating a &lt;subscription> resource. Added a test case for this.   
- [CSE] Improved validation of MgmtObj resources (missing or wrong mgd, or wrong resource type).
- [CSE] Fixed a rare race conditions when running jobs with a background worker, which could lead to an unpredictable premature running of a job before its time.
- [CSE] Improved detection of invalid HTTP Content-Type and Accept headers. Now returning an appropriate error response. Thanks to Yann Garcia for reporting this issue.
- [CSE] Fixed a potential crash of an IN-CSE instance when a child CSE is unregistering.
- [CSE] Fixed potential crash when using interpolation variables in the configuration file that target undefined or missing options. Thanks to Likhith Kanigolla for reporting this issue.
- [CSE] Corrected the wrong string enum format for the *contentSerialization* attribute in the &lt;CSEBase> and &lt;remoteCSE> resources. Improved validation and handling of this attribute throughout the CSE. Thanks to Likhith Kanigolla for reporting this issue.
- [CSE] Fixed the validation of the year in schedule (cron) patterns to accept any year.
- [CSE] Fixed wrongly assigned *writeDelay* configuration setting.
- [CSE] Fixed that the CSE was not shut down properly, and the database not closed, when it was stopped during startup, during a reset, or after a startup error. A SIGTERM during a reset could leave a database from which the CSE could not start anymore.
- [CSE] The *actw* attribute is now correctly validated.
- [DATABASE] Fixed several issues in the buffered TinyDB storage: a change right after opening a database, or during a write, could be written late, and closing a database used a busy wait. This is an ESTIMED project contribution.
- [MGMT] Fixed that JSON payloads for adding and updating credentials via the management API were rejected as invalid when sent without a JSON Content-Type header (e.g. with *curl -d*).
- [MGMT] Fixed that the management API's *status* command returned an error while the CSE was still starting. The *startTime* and *uptime* values are now empty until the CSE is running.
- [WEB] Fixed wrong handling of the http root path in the web UI and especially in the REST UI. Thanks to Yann Garcia for reporting this issue.
- [MISC] Improved handling of console command exceptions and better SIGTERM signal handling to ensure graceful shutdown of the CSE. This is an ESTIMED project contribution.


## [2026.05.3] - 2026-10-12

### Fixed
- [MISC] Added missing changes.


## [2026.05.2] - 2026-10-12

### Fixed
- [CSE] Fixed potential crash when sending requests over MQTT.
- [CSE] Fixed problem with argument parsing of HTTP content-type headers.


## [2026.05.1] - 2026-05-26

### Fixed
- [CSE] Fixed startup problem when bash underscore environment variable is present


## [2026.05] - 2026-05-24

### Added
- [CSE] Added support for &lt;dynamicAuthorizationConsultation> resource type. However, the actual dynamic authorization consultation functionality is not implemented yet.
- [CSE] Added new Uper Tester command "getConfig" to retrieve configuration settings from the CSE via the Upper Tester interface.
- [CSE] Added support for new *SP-ID* attribute in &lt;CSEBase> and &lt;remoteCSE> resources.
- [CSE] Added functionality to disable or enable removing registrations when stopping the CSE. This can be configured via the new configuration setting *cse.registration.unregisterWhenStopping*. By default, registrations are removed when stopping the CSE (the old behavior).
- [CSE] Added resource type definition file to define the resource types and their attributes in an external JSON file. 
- [CSE] Increased performance when registering a large number of &lt;AE> resources by adding a database table for registered originators.
- [CSE] Added validation of received response, e.g. in transfer rerequests. 
- [CSE] Added a minimal console with only a few basic commands. This can be used when the CSE is running in headless mode or where access to the console is not possible.
- [CSE] Added support for new *spi* and *ici* attributes in &lt;CSEBase> and &lt;remoteCSE> resources. Both attributes are updated automatically in registree CSEs throughout a oneM2M deployment tree. This is an ESTIMED project contribution.
- [CSE] Added support for decorating event handlers.
- [CSE] Added support for Python code plugins to extend the CSE's functionality. This is an ESTIMED project contribution.
- [WEB] Added support for external root path for the web UI. This allows to run the web UI behind a reverse proxy under a specific path or a Kubernetes ingress path. Thanks to Mudassar Khan (xFlow) for the idea. This is an ESTIMED project contribution.
- [TUI] Added support for displaying the originator of a resource in the text UI. The originator is now shown in the resource subtitle in the resource view. Clicking on it copies the originator to the clipboard.
- [MISC] Published the API documentation to the project website at [https://api.acmecse.net](https://api.acmecse.net). The API documentation is generated from the source code using *pydoctor*.


### Changed
- [MISC] The main package of the project is now called *acmecse* instead of *acme* to avoid confusion while working with the published *acmecse* package from PyPi.
- [CSE] Major internal code restructuring to move most of the CSE's functionality, bindings, database connectors, Uis, HTTP server extensions etc to plugins. This allows for better modularity and extensibility of the CSE's functionality. 
- [CSE] Internal restructuring how resource types are configured. The resource types are now defined by an external JSON file that is loaded during CSE initialization.
- [CSE] Changed the internal handling of resource instantiation and optimized the resource factory.
- [CSE] For location handling the *content* attributes of &lt;contentInstance> resources support now now integer or JSON objects, not strings anymore. The work-around using a string representation was necessary because the *content* attribute was only supporting string values before.
- [CSE] Certain ID-related attributes are now converted to SP-relative or Absolute format when responding via Mcc and Mcc'. 
- [HTTP] The HTTP binding can now be enabled or disabled as well via configuration settings. 

### Fixed
- [CSE] Fixed missing validation of mandatory list attributes (1L) when updating resources.
- [CSE] Fixed a format issue with http and websocket authentication headers (basic and bearer). Thanks to Aaron Wiwior for reporting this issue.
- [CSE] Improved detection of illegal trailing slashes in "to" identifiers. Thanks to Aaron Wiwior for reporting this issue.
- [CSE] Fixed crash when forwarding a http DISCOVERY request to another CSE. Thanks to Aaron Wiwior for reporting this issue. 


## [2025.11] - 2025-11-23

### Added
- [CSE] Added support for notification target removal.
- [CSE] Added new resource types *&lt;notificationTargetPolicy>*, *&lt;notificationTargetSelfReference>*, *&lt;notificationTargetMgmtPolicyRef>*, and *&lt;policyDeletionRules>*.
- [CSE] Added tests for deletion notifications (*creator* attribute).
- [CSE] Added support for xs:token type in attribute policies and validation.
- [CSE] Added validation support for fixed list lengths in attribute policies.
- [CSE] Added validation support for choices in attribute policies, when only one of the marked attributes is allowed.
- [CSE] Added *UtTriggerPrimitive* and *UtTriggerAckPrimitive* support to the Upper Tester interface.
- [CSE] Added support for Mcc': Registering to another service providers IN-CSE.
- [CSE] Added announcement via Mcc'.
- [CSE] Added *location* attribute as a copied attribute for *&lt;flexContainerInstance>* resources.
- [CSE] Added new *management* interface for the CSE. It is accessible via http(s). Thanks to Egan Perais for the idea.
- [CSE] Added onboarding support for Service Provider registrations and storing the config settings in a Zookeeper service.
- [CSE] Added .env file support to set environment variables for configuration settings.
- [MQTT] Added support for MQTT over WebSockets. This is an ESTIMED project contribution. Thanks to Mudassar Khan.
- [SCRIPTS] Added "T" symbol to the script interpreter.
- [SCRIPTS] Spaces in script arguments are now preserved when passing them in double quotes to the script interpreter.
- [SCRIPTS] Added *base64-decode*, *shutdown-cse*, *restart-cse*, *refresh-registrations* and *tui-confirm* functions to the script interpreter.
- [MISC] Added support to retrieve configuration settings from a Zookeeper service. This is an alternative to the *acme.ini* configuration file.
- [MISC] Added the *zk-tool* to manage the Zookeeper configuration data. This tool is used to create, delete, and list nodes in Zookeeper as well as to store and retrieve configuration data in INI format.
- [MISC] Added exiting the CSE with an exit code of 82 when the CSE is shutdown for a restart.
- [MISC] Added restart CSE support for the Docker container. The CSE will now restart automatically when it exits with an exit code of 82 without exiting the Docker container.

### Experimental
- [CSE] Allow optional announcement of *resourceName* attribute in announced resources. Added discoverable naming of CSEBaseAnnc.

### Changed
- [CSE] Changed the default *releaseVersion* from 4 to 5.
- [CSE] Added *serviceProviderID* to the *[basic.config]* configuration section. This way the service provider ID can be easier configured.
- [CSE] Renamed the default ACP that is created during CSE initialization from *acpCreateAcps* to *acpCreateRootResources*.
- [CSE] Changed the format of the configuration setting *\[[cse.registration].allowedCSROriginators* to correct SP-relative identifiers. This could be a breaking change if the configuration file is not adapted.
- [CSE] Restructured and widely extended the onboarding manager to support more flexible onboarding configurations.
- [MISC] Python 3.11 is now the minimum required version to run the CSE.
- [MISC] Moved *checkInterval* setting to *\[cse.registration]* configuration section.
- [DATABASE] Changed the file name scheme for the TinyDB database files. It now consists of the database name, the service provider ID and the CSE ID, e.g. *resources-acme.example.com-id-in.json*.
- [LOGGING] Changed the file name scheme for log files. It now consists of the service provider ID and the CSE ID, e.g. *cse-acme.example.com-id-in.log*.
- [HTTP] Changed server ID format to use a slash instead of a space (ACME/version).

### Fixed
- [CSE] Added check for "Resource Type" request parameter. It is only allowed for *CREATE* requests.
- [CSE] Added missing *creator* attribute in deletion notifications for &lt;crossResourceSubscription> resources.
- [CSE] Fixed wrong handling of announced &lt;flexContainer> resources. Custom attributes were not announced correctly. Thanks to Alper Ramadan for reporting this issue.
- [TUI] Fixed error message for *originator* field validation when creating an &lt;AE> resource. Thanks to Egan Perais for reporting this issue.



## [2025.03.2] - 2025-03-16

### Fixed
- [CSE] Replaced accidental constant with configurable secret when testing hashed credentials.



## [2025.03.1] - 2025-03-13

### Changed
- [CSE] Made unloading of the onboarding module more portable.



## [2025.03] - 2025-03-12

### Added
- [CSE] Added support for the [credential] ManagementObject specialization.
- [CSE] Added support for other data types (int, float, bool, list, dict) for the &lt;ContentInstance>'s and &lt;TimeSeriesInstance>'s *content* attribute.
- [CSE] Added configurable default settings for *mia* attribute in &lt;Container>, &lt;FlexContainer> and &lt;TimeSeries> resources.
- [CSE] Added support for &lt;Subscription>'s *enableEventNotificationOriginator* attribute.
- [CSE] Many small optimizations and improvements in the CSE's internal handling, especially for internal resource object creation.
- [CSE] Made onboarding available as an extra application that can be started via the command line.
- [CSE] Added configuration of other bindings in onboarding.
- [CSE] Added authentication support (HTTP and WS basic authentication) for registrations to registrar. 
- [CSE] Added support for the internal *rq_authn* attribute in requests (see TS-0003).
- [CSE] Added support to set the *rq_authn* attribute in authenticated http and WebSocket requests.
- [CSE] Added support for ACP AccessControlRule's *accessControlAuthenticationFlag* attribute.
- [CSE] Added "master" secret for salted password hashing.
- [CSE] Added support to provide credentials (usernames, password, tokens) in environment variables instead of setting them in the configuration file.
- [TUI] Added support for enablong/disabling syntax highlighting in the resource editor of the text UI. The syntax package is now not installed by default because it is not available on all platforms. It be installed afterward if needed.
- [TESTS] Added cmdline argument to disable the check and use of the Upper Tester interface.
- [SCRIPTS] Added *fset* build-in command to set an alias to functions and lambdas.
- [MISC] Added tool to generate hashed passwords and tokens for the auth credential files.

### Experimental
- [CSE] Added check if the operation execution time (oet) is after rqet or rset.
- [CSE] Added support for the revised &lt;FlexContainer> and &lt;FlexContainerInstance> resource types.
- [CSE] Added support for the "no response" Response Type behavior for blocking requests.

### Changed
- [CSE] The method for creating resource IDs has been changed to use alphanumeric characters instead of only digits.
- [CSE] The length of generated resource IDs is now configurable.
- [CSE] Password and tokens in the auth credential files are now hashed.
- [CSE] Added command line argument to print the configuration settings to the *info* log. The configuration settings are not printed to the console by default anymore.
- [MISC] Improved Docker image generation.
- [MISC] Improved plantuml diagram generation.
- [TUI] Hiding the "Requests" tabs when request recording is disabled.
- [TUI] Adapted to Textual release 1.0.0.

### Fixed
- [CSE] Fixed partial attribute retrieval for &lt;flexContainer> specializations. Thanks to Xufan Lin for reporting this issue.
- [COAP] Improved stability of the CoAP protocol binding in case of listening errors.
- [CSE] Fixed regression bug when using newer versions of the *isodate* package. 
- [CSE] Prevent other content than 'm2m:sgn' and 'm2m:rsp' in notification requests.
- [CSE] Prevent targeting CSE as target of a notification to prevent notification loops.



## [2024.10.1] - 2025-02-20

### Fixed
- [MISC] Fixed wrong version number for textual package.



## [2024.10] - 2024-10-07

### Added
- [CSE] Added support for the CoAP protocol binding.
- [CSE] Added support to read command line arguments from a file.
- [TUI] Added display of cURL commands for resource requests for UPDATE and DELETE operations.
- [TUI] Added support for sending CREATE and UPDATE requests in the text UI.
- [TUI] Added copy of CSV data to the clipboard for instance resources.
- [TUI] Added copy of resource & resource names/IDs/types to the clipboard for the resource and request views.
- [TUI] Added configuration to set the default timeout for notifications in the text UI.
- [TESTS] Added support for an additional root path for the test cases when using HTTP requests.

### Experimental
- [CSE] Added statistics event for local resource retrieval. If this impacts performance too much, it may be removed again.
- [CSE] Added support for new "no response" Response Type behavior for blocking requests. This is experimental and may be removed again.

### Changed
- [CSE] Internal refactoring of the configuration handling. The main configuration handling is still done in the old module, but the assignments and validations are now done in the using modules. Configuration settings are now stored in attributes, not a central dictionary anymore.
- [CSE] Internal refactoring the runtime constants, e.g. CSE ID, CSE Name, etc. These are now handled by a runtime constante class.

### Fixed
- [CSE] Fixed crash when the environment variables contain "$" characters.
- [DATABASE] Fixed wrong removal of null-attributes in complex attributes for the PostgreSQL database binding.
- [WEB] Fixed the web UI when the CSE's http server is not running directly under the root path.


## [2024.06.01] - 2024-06-28

### Fixed
- [CSE] Fixed support for UTC time logging for the supported Python versions.



## [2024.06] - 2024-06-26

### Added
- [CSE] Added support for *operationMonitor* attribute in &lt;subscription> resources.
- [CSE] Improved support for DELETE operations on &lt;request> resources.
- [CSE] Added support for attribute-level access control.
- [CSE] Added support ACP access control contexts: accessControlWindow.
- [CSE] Added --dark and --light command line arguments.
- [LOGGING] Added support for logging in UTC time.
- [SCRIPTS] Added new functions `all`, `any`, `filter`, `map`, `min`, `max`, `reduce`, `reverse` to the script interpreter.
- [TUI] Added support for sending UPDATE operations in the text UI.
- [TESTS] Added `--exlcude-tests` command line argument to exclude specific test cases from the test run.

### Changed
- [CSE] Internal refactoring of the ACP and permission processing.
- [SCRIPTS] Improved the script interpreter's error reporting. The error messages are now more informative and include the call stack.
- [SCRIPTS] Changed the `http` function: Now supporting quoted list for headers.
- [TESTS] Simplified internal test case registration.
- [TUI] Improved the design and layout of many views in the text UI.

### Fixed
- [TUI] Added vertical scrolling for some views.

### Removed
- [MISC] Moved the documentation for the website to the a separate repository (ACME-oneM2M-CSE-mkdocs).



## [2024.05] - 2024-05-13

### Added
- [MISC] Added installation of the ACME CSE via the PyPi package manager. The package is available under the name *acmecse*.
- [MISC] Added domain [https://acmecse.net](https://acmecse.net) and homepage for the ACME CSE.
- [CSE] Added support for interpolating environment variables in configuration settings. This is useful when running the CSE in a Docker container, where parts of the configuration settings can be set via environment variables.
- [CSE] Added support for the *--base-directory* or *-dir* command line argument to specify the root directory for the configuration file and for runtime data such as *data*, *logs*, temporary files, and a secondary *init* directory.

### Changed
- [CSE] Changed the values for the [SIM] and [MobileNetwork] ManagementObject specializations to adapt the changes in TS-0022.
- [CSE] Changed the location for the *init* directory. It is now located in the *acme* package directory. This is a breaking change.
- [CSE] Changed the location for the *acme.ini.default* configuration file. It is now located in the *acme/init* directory. This is a breaking change.
- [CSE] Improved the onboarding manager to allow for more flexible onboarding configurations and improved the interpolation support.
- [CSE] Made Upper Tester commands case-insensitive.
- [CONSOLE] Improved the statistics view layout.

### Fixed
- [CSE] Fixed wrong examples and onboarding defaults for the registration configuration *[cse.registration].allowedCSROriginators* .
- [DATABASE] Improved the reconnect handling for the PostgreSQL database in case of a lost connection.



## [2024.04.1] - 2024-04-20

### Fixed
- [MQTT] Fixed paho MQTT implementation for V2 #153 . Thanks to @Luke1734 for the contribution.



## [2024.04] - 2024-04-17

### Added
- [DATABASE] Added postgreSQL support for the CSE's database. This is an alternative to the default TinyDB database. 

### Changed
- [CSE] Changed the database configuration settings to accommodate the new postgreSQL database support. This is a breaking change. 

### Fixed
- [CSE] SyntaxError: f-string: unmatched '(' (see issue #146). Thanks to @mathiasp for the contribution.
- [CSE] Updated the MQTT client and connection functions to the Paho 2.0 version. 
- [CSE] Improved the handling of semantic queries' result serialization. The proper format (JSON or XML) is now used depending on the original request's content serialization. Thanks to @Luke1734 for the contribution.
- [CSE] Corrected the handling of semantic request parameters. See PR #149. Thanks to @Luke1734 for the contribution.
- [MQTT] Fixed breaking change of MQTT Paho 2.0 in MQTT client instantiation (see issue #149). Thanks to @name-taken23 for the contribution.



## [2024.03] - 2024-03-14

### Added
- [CSE] Added internal check before executing a DELETE operation that all resources are allowed to be deleted.
- [CSE] Added configuration value for the CSE's *poa* attribute. Before, the CSE's *poa* was always set to the *http* server's address.
- [CSE] Added support for *SIM* ManagementObject specialization.
- [CSE] Added support for *MobileNetwork* ManagementObject specialization.
- [CSE] Added *--db-directory* command line argument to specify the directory where the CSE's data base files are stored.
- [CSE] Re-Added support for exporting resources to the console. Resources are exported as *curl* commands.
- [WS] Added support for the WebSocket protocol binding. This binding is fully functional but still experimental because it differs from the oneM2M spec in some points, e.g. the new presence of the *Originator* header when establishing a WebSocket connection. The general functionality is the same, though.
- [TUI] Added auto-refreshing diagrams and checkbox to enable/disable auto-refreshing.
- [TUI] Added validation: *notificationURI* must only be present in non-blocking async requests.
- [TUI] Added sorting of resource lists by resource type. Added resource type section headers.
- [TUI] Added configurable size limit for displaying requests and responses.
- [TUI] Added "service" tab for resource services. The first service is a service to export resources as *curl* commands.
- [TUI] Added service to export *instance* resources under a &lt;container> or &lt;timeSeries> as a CSV file.
- [SCRIPTS] Added "remove-json-attribute" function to the script interpreter. 
- [SCRIPTS] Added "block" and "return-from" functions to the script interpreter.
- [SCRIPTS] Added "protect-unwind" function to the script interpreter.
- [TESTS] Added support for the WebSocket protocol binding to the tests.
- [TESTS] Added specific tests for the WebSocket protocol binding and special notification handling.

### Experimental
- [WS] The WebSocket protocol binding is still experimental because it differs from the oneM2M spec in some points, e.g. the new presence of the *X-M2M-Origin* header when establishing a WebSocket connection. The general functionality is the same, though.

### Changed
- [CSE] Allow virtual resources to be referenced in &lt;actions> and &lt;dependencies>.
- [TUI] Diagrams now support containers that contain boolean-kind values (true/false, on/off, yes/no, high/low).

### Fixed
- [CSE] Added missing &lt;CIN> DELETE procedure: Delete is forbidden if the parent &lt;CNT> has the *disableRetrieval* attribute set to True.
- [CSE] Fixed wrong http response for some cases when the *Accept* http header contains a wildcard.
- [CSE] Fixed wrong http request header when forwarding non-blocking requests.
- [CSE] Fixed empty result content in the &lt;REQ> instance when forwarding non-blocking requests to a remote CSE.
- [CSE] Fixed wrong handling of *Originator* header in forwarded requests, especially when creating new remote resources.
- [CSE] CSE-relative identifiers in attributes are now correctly converted to SP-relative identifiers when announcing resources.
- [CSE] Fixed originator handling when working with requests to remote CSE's and also with announcements.
- [CSE] Added support for Python 3.12.



## [2023.10.1] - 2023-11-04

### Changed
- [CSE] Added &lt;FCNT> as child resource type for &lt;NOD>. Thanks to @BobFIV for the contribution.

### Security
- [MISC] Bumped referenced library werkzeug to version 3.0.1


## [2023.10] - 2023-10-23

### Added
- [CSE] Added automatic "pip install" of missing dependencies during startup.
- [CSE] Added support for the &lt;schedule> resource type.
- [CSE] Added support for *Result Expiration Timestamp* request parameter for handling timeouts in fanoutPoint request aggregations.
- [CSE] Added (limited) support for &lt;locationPolicy> resource type and location management for *device based* location policies.
- [CSE] Added support *location* attribute and *geo-query* request parameters and functionality 
- [SCRIPTS] Added "dolist", "dotimes", "tui-notify", "cse-attribute-info", and "get-loglevel" functions to the script interpreter. 
- [SCRIPTS] Added *maxRuntime* configuration setting to limit the execution time of scripts.
- [SCRIPTS] Functions now have their own variable scope.
- [TUI] Improved resource view in the text UI. Enumeration interpretations are now shown.
- [TUI] Added utility "Attribute Info Search".
- [TUI] Added diagram view for &lt;containers> that &lt;contentInstance> child resources with numerical values.
- [HTTP] Added support for http authorization for *basic* and *bearer* (token) methods.
- [HTTP] Support for the Python *Web Server Gateway Interface* to improve integration with a reverse proxy or API gateway, ie. nginx. Thanks to @samuelbles07 for the idea.
- [LOGGING] Added limiting the size of a single log message. Messages that are too large are truncated. This feature is configurable (ie. length and whether to truncate or not).
- [MISC] Added tool to generate documentation from the source code. See [tools/apidocs/README.md](tools/apidocs/README.md).

### Changed
- [MISC] The project now follows the [Calendar Versioning](https://calver.org) scheme.
- [CSE] Changed the *operationResult* of &lt;request> according to SDS-2022-0010R02.
- [CSE] Changed the oneM2M enumeration definition format. Each enumeration type is now a dictionary of enumeration values and their interpretations.
- [CSE] Changed procedure for *notifictionStatsInfo* attribute for &lt;subscription> and &lt;crossResourceSubscription; resources according to SDS-2022-0183R01 and SDS-2022-0184R01.
- [HTTP] The default network interface has been changed from "127.0.0.1" to "0.0.0.0".
- [MQTT] The default network interface has been changed from "127.0.0.1" to "0.0.0.0".
- [SCRIPTS] Moved utilities and system scripts to sub-directories. Now all scripts from directories "*.scripts" in the "init" directory are automatically imported.
- [TUI] Simplified the request list view in the text UI.

### Fixed
- [CSE] Removed superfluous code when announcing resources (see issue #122).
- [CSE] Added support and validation for 'xs:NCName' type in attribute policies.


## [0.12.0] - 2023-06-24

### Added
- [CSE] Added support for &lt;action> and &lt;dependency> resource types
- [CSE] Added recording of received and sent requests to support request debugging.
- [CSE] Improved validation of complex types and mandatory attributes.
- [CSE] Added support for partial RETRIEVE (ie. only selected attributes are returned in a RETRIEVE request).
- [CSE] Cleaned up and removed some obsolete code.
- [CSE] Added *[console].headless* configuration (in addition to the --headless command line argument).
- [CSE] Allow "5" as a valid release version.
- [CSE] Added support for referencing members of a &lt;Group> in &lt;ACP>'s *acor* attribute. Thanks to @samuelbles07 for the contribution.
- [CSE] Added support for disabling sending the optional &lt;subscription>'s verification request.
- [DATABASE] Added *TinyDBBufferedStorage* to greatly improve buffered writes to disk.
- [DATABASE] Added *TinyDBBetterTable* that supports only string document keys. This improves overall update performance of TinyDB.
- [TESTS] Added http keep-alive to tests.
- [LOGGING] Allow to exclude log messages from external libraries and components.
- [TUI] Added text UI.
- [TUI] Added views for resources, requests, registrations, configurations, statistics, and scripts.
- [SCRIPTS] Added *category* and *tool* meta-tags for scripts to allow for better categorization and filtering in the text UI.
- [SCRIPTS] Added Text UI meta tags: @tuiAutoRun, @tuiExecuteButton, @tuiTool.
- [SCRIPTS] Added script for oneM2M introductional links.

### Experimental
- [CSE] Added experimental *subi* attribute support to &lt;CNT> only. Other resource types may follow.
- [CSE] Added first experimental support for advanced queries via the `aq` request parameter. This is probably subject to change.
- [CSE] Added experimental *eventEvaluationMode* support to &lt;CRS>.

### Changed
- [SCRIPTS] Changed the script interpreter from a batch-based to a lisp-based language.  
**NOTE, that scripts in the old format are not supported anymore and need to be converted manually.**
- [CSE] Lots of small runtime optimizations.
- [CSE] Moved current configuration settings for *cse.operation* to *cse.operation.jobs.
- [CSE] Refactored the internal error and failure handling to using exceptions (Python's EAFP).
- [CSE] Refactored and simplified the internal request sending procedures.
- [CSE] Renamed configuration setting "cse.csi" (to "cse.cseID"), "cse.ri" (to "cse.resourceID"), "cse.ri" (to "cse.resourceName").
- [CSE] Moved resource, console, http, db, scripting configuration settings to their own namespaces in the configuration files.
- [DATABASE] Big speed improvements for most "search" and "get" operations by adding primary keys to the DB schemas.  
**This is a non-backward compatible change due to the DB schema changes.**
- [CONSOLE] Re-implemented some console services to make them reusable for the text UI.

### Fixed
- [CSE] *expirationTimestamp* is corrected if it is later than its parent resource.
- [HTTP] Fixed a bug when sending a CREATE request and the *Content-Type* header contains spaces before the *ty* argument.  
Thanks to KyeongHo!  

### Removed
- [HTTP] Removed support for http path mappings to oneM2M requests.


## [0.11.3] - 2023-05-17

### Fixed
- [CSE] Fixed a crash when checking permissions and the ACP has a `acod.ty` attribute set. See #112. Thanks to [samuelbles07](https://github.com/samuelbles07).


## [0.11.2] - 2023-01-23

### Fixed
- [MQTT] Fixed target originator for notifications sent via MQTT.


## [0.11.1] - 2022-12-16

### Added
- [TEST] Added verbose request, response and notification outputs.
- [TEST] Added listing and specifying test cases that should be executed individually.
- [TEST] Improved configuration of test cases. Added more configuration settings.
- [TEST] Added support to prevent or exclusively run the test suites' tear down functions.

### Changed
- [TEST] Removed superfluous *--verbose* command line argument.

### Fixed
- [CSE] Corrected addressing (no more addressing via directly the */&lt;cse-id>*).
- [CSE] Corrected wrong Return Status Code for invalid RI or RN to BAD REQUEST.
- [CSE] Prevent deletion notifications when removing virtual resources.


## [0.11.0] - 2022-12-02

### Added
- [CSE] Added support for &lt;crossResourceSubscription> resource type.
- [CSE] Added support for &lt;semanticDescriptor> resource type. Only basic semantic functionality is implemented yet, including queries and discovery.
- [CSE] Added support for *wificlient* ManagementObject specialization.
- [CSE] Added support for *dataCollect* ManagementObject specialization.
- [CSE] Added support for notification statistics in (*nse* and *nsi* attributes).
- [CSE] Added support for *expirationCounter* (&lt;subscription>, &lt;crossResourceSubscription>)
- [CSE] *rvi* and *vsi* are removed from forwarded requests when forwarding to a Release 1 target.
- [CSE] Added support for "Content-Location" http header for CREATE operations when RCN = 2 or 3.
- [CSE] Added support for oneM2M spec change that allows for AE.api to start with a lower-case "r" if the release version is "2a" or "3".
- [CSE] Added [cse].asyncSubscriptionNotifications configuration setting.
- [HTTP] Added support for *requestExpirationTimestamp* request attribute and default timeouts for http requests.
- [HTTP] Added support for CORS (Cross-Origin Resource Sharing - support for request from web browsers across domains).
- [CONSOLE] Added command to add a separator line to the screen and log (at the current log level).
- [CONSOLE] Added continuous inspection of a resource.
- [CONSOLE] Added support for handling function and cursor keys in the console (currently only for POSIX, yet).
- [IMPORTING] Enum data types can now be defined separately from the attributes.
- [SCRIPTS] Added *logDivider* command.
- [SCRIPTS] Added *isDefined* macro to test whether a variable, macro, or environment variable exists.
- [SCRIPTS] Added *http* command to support making http(s) requests from scripts.
- [SCRIPTS] Added *expandMacros* command to temporarily disable and enable macro and variable expansions.
- [SCRIPTS] Added *nl* macro to add a newline in strings.
- [SCRIPTS] Added *jsonify* macro to prepare a string for proper use in a JSON structure.
- [SCRIPTS] Added *b64encode* macro to encode a string as base64.
- [SCRIPTS] Added *urlencode* macro to encode a string for us in URL parameters.
- [SCRIPTS] Added limited support for multi-line strings.
- [WEB] Added button for switching between short and long names. Thanks to [Tyler Sengia](https://github.com/ExpandingDev).
- [TESTS] Added option to run test cases multiple times.

### Changed
- [CSE] Renamed the &lt;pollingChannel> attribute *pcra* to *rqag* (R4 spec change).
- [CSE] *Originating Timestamp* are only added to responses when present in the request.
- [CSE] Refactored and simplified request message attribute handling. Improved attribute validations and discovery. 
- [CSE] The CSE is allowed to send a NOTIFY to a hosted resource directly.
- [CSE] Much simplified internal handling of requests. Try to apply the requests internally instead of sending them to self.
- [CSE] Enable to target announcements to the hosting CSE itself. This behavior can be configured.
- [CSE] Normal subscription notifications are now, depending on the notification event type, sent asynchronously.
- [MQTT] Improved TLS and certificates support for MQTT connections. Thanks to [JiriD85](https://github.com/JiriD85).
- [TESTS] Split timing calculations into user & proc times, and take sleep times into account. Improved result table.
- [SCRIPTS] Made the CSE admin originator the default for the "originator" command and for requests
- [SCRIPTS] *requestAttributes* now supports sub-structures for request attributes, e.g. to set filterCriteria attributes.

### Fixed
- [CSE] Corrected &lt;timeSeries>'s *cbs* attribute name.
- [CSE] Adding default value when removing &lt;subscription>'s *enc* attribute in an UPDATE.
- [TESTS] Corrected test cases.
- [MQTT] Corrected wrong *Request Identifier* in final responses to forwarded NOTIFY requests.
- [WEB] Improved handling of SP-relative resource IDs. Thanks to [Tyler Sengia](https://github.com/ExpandingDev).
- [SCRIPTS] Improved handling of spaces in \[ command or Variable ] command substitutions.


## [0.10.2] - 2022-07-20

### Added
- [CSE] Added debug mode to display hidden exceptions during start-up.

### Fixed
- [CSE] Fixed problems with missing *syslog* module under MS Windows.
- [CONSOLE] Fixed Return-key handling for MS Windows cmd terminal.


## [0.10.1] - 2022-05-30

### Fixed
- [CSE] Fixed crash when restarting &lt;timeSeries> monitoring.

## [0.10.0] - 2022-05-06

### Added
- [CSE] Added *--http-port* command line argument.
- [CSE] Added initial support for the Upper Tester protocol defined in TS-0019.
- [CSE] Added guided setup of a configuration file when the CSE is started without a config file.
- [CSE] Added bi-directional update of announced resources.
- [CSE] Added remote resources support for &lt;group>.
- [CSE] Added support for *dataGenerationTime* attribute for &lt;contentInstance> (R5 feature).
- [CSE] Added "acme://" URL scheme for notifications to run ACMEScript scripts.
- [CSE] Added always setting *Originating Timestamp* in requests and responses.
- [CSE] Added [logging].queueSize configuration to set the internal logging queue (or switch it off).
- [CSE] Added validation of &lt;flexContainer>'s *containerDefinition* attribute during CREATE requests.
- [CSE] Added check for correct Service Provider ID in absolute requests.
- [CSE] Added support for &lt;pollingChannel>'s *requestAggregation* attribute and functionality.
- [CSE] Added support for BLOCKING UPDATE notification event type.
- [CSE] Added a first support for the &lt;timeSyncBeacon> resource type.
- [CSE] Added [cse].enableResourceExpiration* configuration setting to enable/disable resource expiration.
- [WEB] Allow to open the WebUI of a registered CSE via the context menu.
- [CONSOLE] Added config for dark (default) and light theme for better readability on consoles with light background.
- [CONSOLE] Added graph plotting for &lt;contentInstance> resources that contain numerical values (also: continuous observation of a container).
- [SCRIPTS] Added scripting to the CSE.
- [SCRIPTS] A dedicated startup script is now executed during startup. This is mainly used to import the base resources and resource structure, and replaces the JSON resource imports.
- [SCRIPTS] Added executing scripts to the console
- [SCRIPTS] Added scripts tagged with "@uppertester" can be executed as upper tester commands.
- [SCRIPTS] Added scripts scheduling vie the "@at" meta tag.
- [SCRIPTS] Added possibility to run scripts on notifications, when using the "acme://" URL scheme.
- [HTTP] Added workaround for missing DELETE method in http/1.0 (by using PATCH instead).

### Changed
- [CSE] Adapted Announcements to latest R4 changes. 
- [CSE] Adapted TimeSeries to latest R4 changes. 
- [CSE] Changed the default release version to 4. Also, the supported and the actual release versions are now fully configurable (in the config file).
- [CSE] Changed name of *holder* attribute to *custodian* according to R4 spec change.
- [CSE] Transit requests will now be handled after the resolution for blocking/non-blocking was handled. Non-blocking happens in the first CSE that received the original request.
- [CSE] Improved feedback instructions when problems during startup are encountered, e.g. how to install missing packages.
- [CSE] Introduced a thread pool to reuse threads.
- [TESTS] Replaced CSE test cases' re-configurations with upper tester commands / script calls.
- [DATABASE] Optimizations when working with resource lists.

### Removed
- [CSE] Removed import of JSON resources from the init directory during startup. This functionality is now provided by a startup script. 
- [CSE] Removed [cse].expirationDelta configuration setting. The functionality is fully covered by the [cse].maxExpirationDelta setting.
- [HTTP] Removed the http server's configuration and reset endpoints. This functionality is now handled by the upper tester endpoint, commands and scripts.

### Fixed
- [CSE] Improved check that IDs contain only unreserved characters.
- [CSE] Improved check for validating non-empty list attributes.
- [CSE] Improved error detection and handling for RCN=7 (original-resource).
- [CSE] Added missing "creator" attribute in notifications when the creator was set in the &lt;subscription>.
- [CSE] Improved support to recognize structured and unstructured resource IDs for verification notifications.
- [HTTP] HTTP requests will not be sent with a *Date* header field. Instead, the *Originating Timestamp* will be used.

### Experimental
- [CSE] Blocking RETRIEVE notification event type: A RETRIEVE is blocked and a notification is sent to a target to give it a change to update the original RETRIEVE's target resource.

## [0.9.1] - 2021-11-09

### Fixed
- [CSE] Added &lt;pollingChannel> to the list of supported resource types for the &lt;CSEBase>.
- [CSE] Removed *acpi* attribute definition from &lt;contentInstance> resource. Added more tests for inheriting ACPs.


## [0.9.0] - 2021-11-04

### Added
- [CSE] Added support for &lt;pollingChannel> and &lt;pollingChannelURI> for polling communication scenarios.
- [CSE] Added [logging].enableBindingsLogging configuration to enable/disable low-level transport bindings logging.
- [CSE] Added converting resource IDs to SP-relative when retargeting to different CSEs.
- [CSE] Added support for request expiration (*Request Expiration Timestamp*) and delayed request execution (*Operation Execution Timestamp*).
- [MQTT] Added MQTT binding support for Mca and Mcc communication.
- [CONSOLE] Added the possibility to toggle through the display modes with "^T" when displaying the resource tree continuously.
- [CONSOLE] Real-time update for the continuous tree (when creating, deleting, updating resources).
- [CONSOLE] Added [cse.console].confirmQuit configuration option. It is switched off by default.
- [DATABASE] Added validation of data base files during start-up.
- [DATABASE] Added backup of data base files during start-up.

### Changed
- [WEB] Moved the webUI to the acme module.
- [CSE] Improved attribute validation: checking empty lists.
- [CSE] Simplified initial configuration. First time users can now choose between three deployment configurations (IN, MN, ASN) to quickly set-up a CSE.
- [CSE] Improved fallback and debug message of missing Release Version Indicator attribute in requests.
- [CSE] Refactored project directory structure.
- [CSE] Refactored validation to improve attribute policies and validation handling and extension. Policies are now defined by a definition file and assigned to each resource type.
- [CSE] Refactored the handling of target URI's. They are now evaluated as late as possible. This may have impact on, for example, batch notifications and whenever the real target URL may change over time.
- [CSE] Changed rcn = modifiedAttributes to the improved definition in the spec: return only those modified attributes that where *not* in the original request, but were modified by the CSE as a result of the request.
- [CSE] Improved transit requests: serialization according to target's preferences.
- [CSE] Changed optionality of and originator assignment to CSR.csi according to TS-0004 spec change.
- [HTTP] Moved the security setting for http to the separate section *server.http.security*.
- [IMPORTING] Changed the file extension for &lt;flexContainer> attribute policies from ".ap" to ".fcp".
- [IMPORTING] Updated the &lt;flexContainer> attribute policies to the latest version of TS-0023.
- [Logging] Changed the internal handling of log messages. Output should be more immediate than before.
- [RUNTIME] Due to the restructuring of the project structure the CSE must now be started like this: ```python3 -m acme```


### Removed
- [CSE] Removed "cse.enableNotifications" configuration option. Notifications are now always enabled.
- [CSE] Removed "cse.enableTransitRequests" configuration option. Requests are now always forwarded.
- [CSE] Removed "cse.enableValidation" configuration option. Validation is now always performed.
- [CSE] Removed "cse.announcements.enable" configuration option. Resources can now always be announced.
- [APPS] Removed the example AEs from the CSE. This makes the CSE a bit smaller and also removes a big dependency to the non-portable psutils package. They will be available in a separate project in the future.
- [HTTP] Removed the *server.http.multithreaded* configuration option. The http server now always runs in multithread mode.

### Fixed
- [CSE] When the CSE is reset then the statistics are now reset as well.
- [CSE] Fixed access control for resources referencing an &lt;ACP> hosted on a remote CSE: the `acpi` reference was being collapsed to a bare, locally-meaningless resource ID on creation, and *accessControlOriginators* wildcard entries in CSE-relative form were evaluated against the wrong CSE's identity. Added test cases for this.
- [WEB] Error/debug messages are now always shown.


## [0.8.1] - 2021-08-05

### Added
- [CONSOLE] Added [cse.console].confirmQuit configuration option. It is switched off by default.


## [0.8.0] - 2021-07-27

### Added
- [CSE] Added possibility to reset a running CSE (via the command console or http endpoint "/\_\_reset\_\_").
- [CSE] Added support for &lt;timeSeries>/&lt;timeSeriesInstance> resource types.
- [CSE] Added support for &lt;timeSeries>'s missing data monitoring in &lt;subscription> resource type and notifications.
- [CSE] Added support for *ctm* (currentTime) attribute for &lt;CSEBase> resource type.
- [CSE] Added wildcard (\*) support for &lt;ACP>'s *acr/acor* originators.
- [CSE] Added support for &lt;ACP>'s *acr/acod* attribute (not for specializations yet, though).
- [CSE] Added support for 'Request Expiration Timestamp' request parameter, also for &lt;request> resources.
- [CSE] Added support for *Vendor Information* request/response header.
- [CSE] Added support for &lt;container> *disableRetrieval* attribute.
- [CSE] Added validation of *cnf* (contentInfo) attribute.
- [CSE] Added support for *dcnt* (deletionCnt) attribute for &lt;contentInstance> resource type.
- [WEB] Added OAuth2 authorization support for the proxied CSE (for the stand-alone web UI).
- [WEB] Added opening the web UI in a browser on startup (for the stand-alone web UI).
- [TESTS] Added OAuth2 authorization support for the tests.
- [CONSOLE] Added "I" command to the console (inspect a resource and its child resources).
- [CONSOLE] Added "L" command to the console (toggle through the various log levels, including *off*)
- [CONSOLE] Added configuration *cse.console.hideResources* to hide certain resources from showing in the the resource tree.
- [CONSOLE] Added various view modes when showing the resource tree (normal, compact, content, contentOnly).

### Changed
- [CSE] Relaxed validation for float in attributes and arguments. Integer are now accepted as well.
- [CSE] Changed format of configuration values "cse.registration.allowedAEOriginators" and "cse.registration.allowedCSROriginators" from regex to a simple wildcard (\* and ?) format.
- [CSE] Changed the internal timed and regular processes to a single priority timer queue.
- [CSE] Removed "logging.enable" configuration setting and added *off* as a possible value to *logging.level".
- [CSE] Improved the size calculation of &lt;contentInstance>, &lt;flexContainer>, and &lt;timeSeriesInstance> to realistic sizes (not the Python-internal type sizes anymore).
- [CSE] Refactored internal request handling to support future protocol binding developments other than http.
- [CSE] Changed the sorting of request result lists to type and creation time for &lt;contentInstance>, &lt;flexContainerInstance> and &lt;timeSeriesInstance>.
- [CSE] Improved the validation when registering &lt;remoteCSE> resources for *csi* and *cb* attributes.
- [CSE] Added validation of complex attributes in general.
- [RUNTIME] The CSE is now started by running the *acme* module (```python3 acme```)

### Fixed
- [CSE] Corrected response status codes for AE registration errors.
- [CSE] Prevent CREATE and UPDATE requests for &lt;flexContainerInstance> resource type.
- [CSE] Improved handling of &lt;flexContainerInstance> resources when versioning is disabled in the parent &lt;flexContainer>.
- [CSE] Re-added: remove comments from received JSON content.
- [CSE] Improved the timely execution of background tasks. The actual task's execution time is not added on top to the interval anymore, and intervals are constant.
- [CSE] Improved support and validation for absRelTimestamp type.
- [CSE] Improved handling of the &lt;request> resource's expiration time. It is now aligned with the 'Request Expiration Timestamp' request parameter.
- [CSE] Improved checking of empty *acpi* attribute lists. Empty lists are not allowed and the *acpi* must be removed from a resource instead.
- [CSE] Optimized log messages. Messages for irrelevant log levels are not even created anymore.
- [CSE] Corrected behavior when oldest &lt;contentInstance>, &lt;flexContainerInstance> and &lt;timeSeriesInstance> resource are deleted. Now NO notification is sent in case a &lt;subscription> monitors for *Delete_of_direct_child_resource*.
- [CSE] Added warnings when an imported &lt;CSEBase> overwrites any of the *csi*, *ri*, *rn* attributes.
- [CSE] Better error handling for ill-formed CSE-ID.
- [CSE] Fixed missing check for &lt;subscription>'s *chty* attribute. The listed resource types therein must be allowed child resource types of the &lt;subscription>'s parent resource.
- [DATABASE] Optimized and unified database searches for fragments in resources.


## [0.7.3] - 2021-03-26

### Added
- [CSE] Added *cse.resource.cnt.enableLimits* configuration. 
- [CSE] Improved startup error messages when running in headless mode.
- [CONSOLE] Added "T" command to the console (display only sub-tree of the resource tree).

### Changed
- [CSE] Default limits for &lt;container> are now disabled by default.
- [CSE] Limiting supported release versions to 2a, 3, and 4.
- [CSE] Changed spelling of configuration values "cse.statistics.writeIntervall" to "cse.statistics.writeInterval" and "app.statistics.intervall" to "app.statistics.interval".


## [0.7.2] - 2021-03-22

### Security
- [MISC] Bumped referenced library urllib3 from 1.26.2 to 1.26.3
- [MISC] Bumped referenced library jinja2 from 2.11.2 to 2.11.3


## [0.7.1] - 2021-03-09

### Fixed
- [CSE] Fixed crash when receiving no content in CREATE or UPDATE request.
- [CSE] Improved debug response when encountering a wrong type during validation.
- [CSE] Improved statistics output when running inside a Jupyter Notebook.


## [0.7.0] - 2021-03-06

### Added
- [CSE] Added *--http-address* and *--network-interface* command line arguments.
- [CSE] Added configuration to exclude certain attributes in CSR creations and updates.
- [CSE] Added support for CBOR serialization.
- [CSE] Added attribute policies for TS-0023 R4 ModuleClasses, Devices etc.
- [CSE] Added attribute policies for Generic Interworking and AllJoyn specialization.
- [CSE] Added diagram generation (in PlantUML format) of resource tree and deployment structure.
- [CSE] Added better checks for content serialization in AE.
- [CSE] Added support for *holder* attribute. Added access control behavior for *holder* and resource creator when an *acpi* attribute is specified for a resource, but doesn't have one.
- [CSE] Added support for Subscription's *expirationCounter*.
- [CSE] Added headless mode to better support docker.
- [CONSOLE] Added command interface to the terminal console (for stopping the CSE, printing statistics, CSE registrations, the resource tree, etc).
- [NOTIFICATIONS] Added support for handling CBOR serialization and other binary formats to the notification server.
- [WEB] Added dark mode (for supported browsers).
- [TESTS] Added load tests that can be optionally executed. Also improved test runner: select on the command line which tests to run.

### Changed
- [WEB] The web UI can now also be used as a stand-alone application to connect to third-party CSEs.
- [CSE] The filter query for *ty*, *cty*, and *lbl* can now be construct with + operator (e.g. ty=3+4) instead of specifying those filter elements twice.
- [CSE] Changed the importing of attribute policies to a JSON based format.
- [CSE] Supported release version can now be configured via the config file.
- [CSE] Added checks for remote CSE's *csi* (does it exist? Does it begin with a /?)
- [CSE] Removed defaultACPI support. Now supporting correct behavior for *holder* attribute resp. resource creator.
- [CSE] Correctly implemented acpi updates. Also: acpi references are converted to CSE relative unstructured During CREATE and UPDATE.
- [CSE] Changed resourceType values for &lt;latest> and &lt;oldest> to the specified values.
- [CSE] Access control clean-up. No more extra ACPs for admin access, CSRs, AEs, REQs etc. The CSE now makes use of *creator* and *holder* access.
- [TESTS] The behavior whether a failed test skips the remaining tests in a test suite can now be configured.
- [TESTS] Improved documentation. Doc strings provide a bit more information about a currently running test.
- [TESTS] Tests now pass mypy checks.
- [MISC] Added: Allow ```# single-line comments``` in JSON as well.
- [MISC] Default configuration for file logging is now *False* (to better support Raspberry Pi and similar systems with flash card file systems).
- [MISC] Now passes ```mypy --strict``` checks.
- [DATABASE] Changed the postfix of data files to the CSE-ID.
- [HTTP] Server runs now in background.

### Fixed
- [CSE] *CSEBase.srt* attribute now also returns the announced attributes.
- [CSE] Improved shutdown behavior. Waiting for internal threads to finish.
- [CSE] When updating a subscription resource's *nu* attribute: Removed URI's don't cause a "deletion notification" anymore.
- [CSE] Improved *creator* attribute handling during CREATE.
- [CSE] Fixed wrong removal procedure when removing contentInstances from a container when either threshold was met.
- [CSE] Added missing checks for mandatory request parameters *RVI* and *RI*
- [SUB] Added missing validation for *nct* / *enc/net* combinations.
- [ACP] Added check that *pvs* is not empty during CREATE or UPDATE.
- [ACP] Added check that *acpi*, if present, is the only attribute in an UPDATE request.
- [TESTS] Fixed test framework checks for CSE connectivity and CSE reconfigurations for test runs.


## [0.6.0] - 2020-10-26

### Added
- [CSE] Improved resource expiration a lot.
- [CSE] Added support for *mia* attribute in CNT and FCNT.
- [CSE] Added support for synchronous and asynchronous non-blocking requests (as well as flex-blocking).
- [CSE] Added configuration to enable or disable regular liveliness checks of remote CSE connects (cse.registration.checkLiveliness).
- [REQ] Added support for &lt;request> resource type.
- [SUB] Added support for batchNotifications, latestNotify, eventNotificationCriteria/childResourceType, and eventNotificationCriteria/attribute in subscriptions.
- [HTTP] Added possibility to enable an API to get and set some configuration values remotely.

### Changed
- [CSE] Removed possibility to register unknown resources of an unknown resource type.

### Fixed
- [HTTP] Fixed wrong configuration settings for TLS certificates.
- [CSR] Fixed format of *csebase* attribute.


## [0.5.0] - 2020-09-17

### Added
- [CSE] Added Resource Announcements to remote CSEs.
- [CSE] Added support for 'm2m:dbg' throughout the CSE. This should provide better error reporting for clients.
- [CSE] Added configuration and command line argument to enable and disable validation of attributes and arguments.
- [CSE] Added configuration and command line argument to enable and disable statistics.
- [CSE] Added configuration to make CSE startup delay configurable.
- [CSE] Added import of attribute policies for &lt;flexContainer> specializations validation.
- [CSE] Added support for 'arp' request argument.
- [CSE] JSON in requests may now contain C-style comments ("// ..." and "/* ... */").
- [CSE] Added support for *myCertFileCred* ManagementObject.
- [SUB] Improved support for 'nct' in subscriptions.
- [TESTS] Added unit tests.
- [WEB] Added deletion of resources in the web UI via right-click menu.
- [HTTP] Added https support for the http server and for requests.
- [MISC] Added Python type hints throughout the source code.

### Changed
- [CSE] Reimplemented discovery, filter functions and rcn's.
- [MISC] Refactored most constants to enums.


## [0.4.0] - 2020-06-24

### Added
- [CSE] Added command line arguments --remote-cse, --no-remote-cse .
- [CSE] Improved remote CSE handling.
- [CSE] Improved and corrected remote CSE registration and retargeting requests.
- [CSE] Improved support for expiration handling, e.g. refreshing as well as removal of expired resources.
- [CSE] Added validation of resource attributes during CREATE and UPDATE.
- [CSE] Added support for request arguments validation.
- [CSE] The CSE now passes most of the oneM2M R1 test cases.
- [AE] Added AE Self-Registration.
- [IMPORTING] Added macro mechanism to use configuration settings in imported files.
- [WEB] Add displaying the path of the selected resource and many more small improvements.
- [WEB] Providing default originator.

### Fixed
- [CSE] Fixed crashes when using group resources.
- [CSE] Fixed and reworked resource address handling.
- [CSE] Corrected transit requests.
- [ACP] Fixed format of privileges and self-privileges.
- [NOTIFICATIONS] Corrected error handling.
- [ALL] Many, many small fixes and improvements.

### Changed
- [ACP] Created resources without a provided ACPI will now have the same ACPI of the parent.
- [DATABASE] Upgraded to TinyDB 4.x .
- [Logging] Now using the Rich module for improved terminal logging .
- [MISC] Restructured documentation.


## [0.3.0] - 2020-04-20

### Added
- [CSE] Discovery supports "attributes + children" return content.
- [CSE] Added command line argument --db-storage .
- [CSE] Added support for FlexContainerInstance.
- [CSE] Added command line arguments --apps / --no-apps to enable and disable internal applications. Also added entry in config file.
- [CSE] Added sorting of discovery results. Configurable.

### Fixed
- [CSE] Fixed discovery results: ignore latest, oldest, and fixed result format.

### Changed
- [CSE] Changed command line argument --reset-db to --db-reset .


## [0.2.1] - 2020-03-06

### Added
- [APPS] Added persistent storage support for AEs.

### Fixed
- [APPS] Fixed wrong originator handling for already registered AEs.


## [0.2.0] - 2020-03-02

### Added
- [CSE] Checking and setting "creator" attribute when creating new resources.
- [ACP] Always add "admin" originator to newly created ACPs (configurable).
- [ACP] Improved default ACP. Any new resource without ACP gets the default ACP assigned.
- [AE] Added proper AE registration. An ACP is automatically created for a new AE, and also removed when the corresponding AE is removed.
- [LOGGING] Added option to enable/disable logging to a log file (Logging:enableFileLogging). If disabled, log-messages are only written to the console.
- [LOGGING] Possibility to disable logging on the command line.
- [IMPORTING] Added default ACP. 
- [WEB] Added LOGO & favicon.

### Fixed
- [WEB] Browser request to "/"" will now redirect to the web-ui's URL.
- [WEB] REST UI will not refresh anymore when automatic refresh is on.
- [ALL] Various fixes and improvements.


## [0.1.0] - 2020-02-09
- First release

[← README](README.md)
