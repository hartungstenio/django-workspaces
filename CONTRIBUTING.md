# Contributing to django-workspaces

## Setup

Install [Hatch](https://hatch.pypa.io/) 1.18 or newer. It manages every environment,
so there is no virtual environment to create or activate.

Changes must work on every Python and Django version declared in `pyproject.toml`
(Python 3.10 to 3.15, Django 5.2, 6.0 and 6.1), with and without Channels installed.

## Project structure

- Application code lives in `src/django_workspaces/`. The public API (`get_workspace`,
  `resolve_workspace`, `enter_workspace`, `leave_workspace`, `switch_workspace`, their
  `a`-prefixed async variants, and `get_workspace_model`) is defined in `__init__.py`;
  the request middleware in `middleware.py`; the swappable `Workspace` model and
  `AbstractWorkspace` in `models.py`; the signals in `signals.py`; the typed
  `HttpRequest` in `types.py`.
- Version-dependent imports (`override`, `TypeIs`, `iscoroutinefunction`,
  `markcoroutinefunction`) come from `src/django_workspaces/_compat.py`.
- The Django Channels integration lives in `src/django_workspaces/contrib/channels/` and
  is installed through the `channels` extra. Never import it from the rest of the
  package.
- Migrations live in `src/django_workspaces/migrations/`.
- Tests live in `tests/`, mirroring the package (`tests/contrib/channels/` for the
  Channels integration; `tests/test_utils.py` for the functions in `__init__.py`), and
  use the Django project in `demo/` (`demo.settings`).

## Checks

CI runs all of these:

```console
hatch test                            # current Python
hatch test tests/test_utils.py        # a single file
hatch test --all                      # the full Python/Django matrix
hatch check code                      # Ruff lint
hatch check fmt                       # Ruff formatting
hatch check types                     # mypy and Pyrefly, strict mode
hatch run deptry .                    # dependency declarations
```

## Tests

Every behavior change needs tests:

- Name tests `test_<function>_<scenario>` (e.g. `test_enter_workspace_scope_permission_denied`)
  and keep them in the same order as the source file, the tests of an async variant
  right after those of its synchronous one. Group the tests for a class in one
  `Test<Name>` class.
- Cover both the synchronous and the asynchronous variant of an API, and each accepted
  first argument (a request, an ASGI scope, or a user with a session).
- Cover middleware behavior with and without an authenticated session, on the sync and
  async paths.
- Mark tests that touch the database with `pytest.mark.django_db`.

## Conventions

- Preserve strict typing and the existing type annotations.
- Follow the Ruff configuration, including the 120-character line limit.
- Keep synchronous and asynchronous variants of a paired API behaviorally equivalent:
  the async one uses the async Django APIs (`request.auser()`, `session.aget()`,
  `aget_object_or_404`, `Signal.asend`).
- Use Django ORM, authentication, permissions, sessions, and settings APIs instead of
  reimplementing them.
- Read `WORKSPACE_*` settings with `getattr(settings, "<NAME>", <default>)`, like the
  existing code, since none of them is required.
- Resolve the workspace model with `get_workspace_model()`, never by importing
  `Workspace`: it is swappable through `WORKSPACE_MODEL`.
- Use timezone-aware datetimes through `django.utils.timezone` where applicable.
- Database schema changes need a new migration. Generate it with the command below;
  never hand-write or edit migrations, nor change the existing migration history.

  ```console
  hatch run python manage.py makemigrations django_workspaces -n "friendly_name"
  ```

## GitHub Actions

- Every action used in `.github/workflows/` (and local `action.yml` files) is pinned by
  `.github/workflows/actions.lock`, managed by the `gh actions-lock` extension.
- After editing a workflow or `action.yml`, run `gh actions-lock` and commit the lockfile in
  the same change. Never edit `actions.lock` by hand.
- Check with `gh actions-lock --verify` (read-only). If a tag moved upstream, investigate
  before running `gh actions-lock --relock`; never use `--accept-moved` without confirming
  why the commit disappeared.
- New workflows must declare minimal `permissions` and use `persist-credentials: false` on
  `actions/checkout`.

## Documentation

- Update `README.md` when a change affects documented behavior, public APIs,
  configuration, installation, or usage.
- Add user-visible changes to the `[Unreleased]` section of `CHANGELOG.md`.

## Pull requests

Keep them small and focused. Describe what changed and why, how it was tested, and any
breaking changes, migrations, or actions required from users.

## Issues

Include the django-workspaces, Python, Django and (when using the Channels integration)
Channels versions, steps to reproduce, the expected and observed behavior, and any
traceback. Leave out tokens, credentials, and private data.
