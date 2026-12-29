# ![](acme/webui/web/img/acme_sm.png) 

# ACME oneM2M CSE
An open source CSE Middleware for Education.

Version 2026.12

[![oneM2M](https://img.shields.io/badge/oneM2M-f00)](https://www.onem2m.org) [![Python](https://img.shields.io/badge/Python-3.11-blue)](https://www.python.org) [![Maintenance](https://img.shields.io/badge/Maintained-Yes-52C82D.svg)](https://github.com/ankraft/ACME-oneM2M-CSE/graphs/commit-activity) [![License](https://img.shields.io/badge/License-BSD%203--Clause-52C82D)](LICENSE) ![MyPy](https://img.shields.io/badge/MyPy-covered-52C82D)  
[![](https://img.shields.io/pypi/v/acmecse)](https://pypi.org/project/acmecse/) [![GitHub Actions Workflow Status](https://img.shields.io/github/actions/workflow/status/ankraft/ACME-oneM2M-CSE/main.yml?label=docs)](https://acmecse.net)   
[![Mastodon](https://img.shields.io/badge/-@acmeCSE@mstdn.social-FFF?label=mastodon&logo=mastodon&style=social)](https://mstdn.social/@acmeCSE)  
[![Discord](https://img.shields.io/badge/-ACME%20oneM2M%20CSE-FFF?label=discord&logo=discord&style=social)](https://discord.gg/6ryMHQC2Uj)


![](docs/images/title.png)

## Overview

This oneM2M compliant CSE implements a subset of the oneM2M standard (see [http://www.onem2m.org](http://www.onem2m.org)). The intention is to provide an easy to install, extensible, and easy to use and maintainable CSE for educational purposes.

See [https://acmecse.net](https://acmecse.net) for more exhaustive information.

## Changes

Please see the [Changelog](CHANGELOG.md) and this [discussion](https://github.com/ankraft/ACME-oneM2M-CSE/discussions/196) for a detailed list of changes.

### Highlights in this release

- **Request and response interceptors.**  
  Plugins can now hook into the CSE's request processing to inspect and modify requests and responses before they are processed by the CSE or sent to a target. Request pre-processing and request recording are now implemented as interceptor plugins themselves.
- **Trigger Requests.**  
  Support for oneM2M Trigger Requests, handled by a new TriggerManager through plugins. A default plugin is provided for testing the trigger functionality.
- **First support for Dynamic Authorization.**  
  The &lt;DAC> resource and a first version of a Dynamic Authorization Server (DAS) in *tools/DAS Server*. This is not yet complete and will be extended in the next releases.
- **Release-version-aware validation.**  
  Attributes are validated against the oneM2M release version indicated in a request (*rvi*), and attributes that are not valid for that release are removed from sent requests and responses.
- **More robust operation.**  
  Periodic database backups with multiple generations, atomic TinyDB writes, and retrying of writes that failed, e.g. because the disk was full. The configuration file can be uploaded via the management API, with automatic backups and a fallback to the last working configuration. The CSE also reports the free space of the storage it uses.
- **Extended management API.**  
  Management of HTTP and WebSocket credentials, retrieval of attribute and resource type policies, and storage usage information.  
  **Breaking change:** Management commands that change the CSE's state must now be sent as POST requests.
- **New oneM2M features**, such as the JSON-path content filter in discovery requests, the &lt;container> *maxByteSizePerInstance* attribute, and the notification's *subscribedTo* attribute.
- **Access information** for individual resources in the console and the Text UI, and fixed &lt;ACP> wildcard matching that now follows the rules of TS-0003.
- **Python 3.12** is now the minimum required Python version.

Many of these changes are contributions from the ESTIMED project.

### What to expect in the next release

See the [announcement](https://github.com/ankraft/ACME-oneM2M-CSE/discussions/202) in the [discussions](https://github.com/ankraft/ACME-oneM2M-CSE/discussions).

## Community-Contributed Plugins

A collection of contributed plugins by the community can be found in the [ACME CSE Community Plugins repository](https://github.com/ankraft/ACME-oneM2M-CSE-plugins){target=_new}. Each folder in the repository contains a plugin with its source code and a README file describing the plugin and how to use it.

## Acknowledgements

Many People have contributed to this project and helped to make it what it is today with their ideas, suggestions, and code. Please see the [Acknowledgements](https://acmecse.net/home/Acknowledgements/) for the list of contributors.


## Join the Discussions on Discord

Join the ACME CSE community on [Discord ](https://discord.gg/6ryMHQC2Uj) to discuss the project, ask questions, and get help.

## License

BSD 3-Clause License for the CSE and its native components and modules. Please see the individual licenses of the used third-party components.
