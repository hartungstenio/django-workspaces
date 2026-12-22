# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.3] - 2026-12-22

### Added

- Support for Python 3.15
- A `django-workspaces` Agent Skill, following the [Library Skills](https://library-skills.io/) project, bundled with the package for integrating and using the library in Django projects.

### Fixed

- Header- and session-based workspace resolution now apply object-level permission checks in `get_workspace`, `aget_workspace`, `resolve_workspace`, and `aresolve_workspace`; unauthorized session workspaces are cleared before requested-workspace fallback resolution and emit `workspace_exited` (or its async equivalent).

## [0.2.2] - 2026-03-24

### Fixed

- `aenter_workspace` and `aleave_workspace` now correctly resolve the user from async requests by awaiting `request.auser()`
- `resolve_workspace` and `aresolve_workspace` now correctly raise `Http404` when all `workspace_requested` signal receivers return `None`

## [0.2.1] - 2026-03-19

### Added

- Support for Python 3.14
- Support for Django 6.0

## [0.2.0] - 2026-03-19

### Added

- Preferences app to store the last active workspace per user
- Object-level permission enforcement on workspace entry
- Support for resolving workspace from request header when `WORKSPACE_ID_HEADER` is configured
- README with usage examples, configuration reference, signals guide, custom workspace model, Django Channels, and type hints

## [0.1.0] - 2026-03-05

### Added

- Routines to enter and leave a workspace (`enter_workspace` / `leave_workspace`)
- Django Channels middleware for workspace resolution

## [0.0.1a1] - 2025-07-02

### Added

- Workspace models
- Workspace middleware for Django WSGI/ASGI applications
- `get_workspace` helper to retrieve the active workspace from a request

[Unreleased]: https://github.com/hartungstenio/django-workspaces/compare/v0.2.3...HEAD
[0.2.3]: https://github.com/hartungstenio/django-workspaces/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/hartungstenio/django-workspaces/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/hartungstenio/django-workspaces/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/hartungstenio/django-workspaces/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/hartungstenio/django-workspaces/compare/v0.0.1a1...v0.1.0
[0.0.1a1]: https://github.com/hartungstenio/django-workspaces/releases/tag/v0.0.1a1
