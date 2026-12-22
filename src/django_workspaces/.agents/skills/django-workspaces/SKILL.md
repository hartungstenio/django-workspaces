---
name: django-workspaces
description: Official django-workspaces usage guidance. Use when integrating or troubleshooting django-workspaces in a Django project, including the workspace middleware, request.workspace, entering, leaving and switching workspaces, the workspace_requested signal, custom workspace models, object-level permissions, header-based resolution, and the Django Channels middleware.
---

# django-workspaces

Official django-workspaces skill for using the library's current APIs and conventions in
Django projects.

Use this skill when changing a Django application where `django-workspaces` is already
installed. It describes consumer-side integration and usage; do not modify the
django-workspaces library itself unless the user asks to change the library.

## Quick Reference

- Add `"django_workspaces"` to `INSTALLED_APPS`, add
  `"django_workspaces.middleware.workspace_middleware"` after `AuthenticationMiddleware`,
  and migrate; see [Configure django-workspaces](#configure-django-workspaces).
- Read the active workspace with `request.workspace` (sync) or
  `await request.aworkspace()` (async); both raise `Http404` when there is none.
- Set or change it with `enter_workspace`, `leave_workspace` and `switch_workspace`, or
  their async variants `aenter_workspace`, `aleave_workspace` and `aswitch_workspace`;
  see [Enter, leave and switch](#enter-leave-and-switch).
- Pick a default workspace by connecting a receiver to `workspace_requested`; without
  one, users with no workspace in their session get a 404. See [Signals](#signals).
- Swap the model with `WORKSPACE_MODEL` and a subclass of `AbstractWorkspace`; see
  [Custom workspace model](#custom-workspace-model).
- For Channels, wrap the WebSocket router with
  `django_workspaces.contrib.channels.WorkspaceMiddlewareStack` (extra `channels`) and
  read `scope["workspace"]`; see [Django Channels](#django-channels).

## Configure django-workspaces

1. Install `django-workspaces`, or `django-workspaces[channels]` for the Channels
   middleware.
2. In settings, keep `django.contrib.auth`, `django.contrib.contenttypes` and
   `django.contrib.sessions` installed, and add the app and the middleware after the
   session and authentication middlewares:

   ```python
   INSTALLED_APPS = [
       # ...
       "django_workspaces",
   ]

   MIDDLEWARE = [
       # ...
       "django.contrib.sessions.middleware.SessionMiddleware",
       "django.contrib.auth.middleware.AuthenticationMiddleware",
       "django_workspaces.middleware.workspace_middleware",
   ]
   ```

   The middleware raises `ImproperlyConfigured` when `request.user` is missing. It
   works in both sync (WSGI) and async (ASGI) middleware chains.
3. Run `python manage.py migrate`.

All settings are optional:

- `WORKSPACE_MODEL` (default `"django_workspaces.Workspace"`): the workspace model, as
  `"app_label.ModelName"`.
- `WORKSPACE_ID_HEADER` (default `None`): a request header holding the workspace primary
  key, such as `"X-Workspace-Id"`; see [Header-based resolution](#header-based-resolution).
- `WORKSPACE_CHECK_OBJECT_PERMISSIONS` (default `False`): require the
  `<app_label>.view_<model_name>` permission on the workspace object to enter it.

## Read the active workspace

The middleware adds a lazy `request.workspace` and an `request.aworkspace` coroutine
function. Nothing is queried until they are used:

```python
from django.shortcuts import render
from django_workspaces.types import HttpRequest


def dashboard(request: HttpRequest):
    return render(request, "dashboard.html", {"workspace": request.workspace})


async def adashboard(request: HttpRequest):
    workspace = await request.aworkspace()
    return render(request, "dashboard.html", {"workspace": workspace})
```

Do not use `request.workspace` in async views: it queries the database synchronously.
`django_workspaces.types.HttpRequest` types both attributes for type checkers.

Without the middleware, call `get_workspace(request)` or `await aget_workspace(request)`.
To resolve outside a request, use `resolve_workspace(user, session)` or
`await aresolve_workspace(user, session)`.

Resolution order:

1. If `WORKSPACE_ID_HEADER` is set and the request has that header, the workspace with
   that primary key (only in `get_workspace` and `aget_workspace`), subject to
   `WORKSPACE_CHECK_OBJECT_PERMISSIONS` when enabled.
2. The workspace whose primary key is stored in the session, subject to
   `WORKSPACE_CHECK_OBJECT_PERMISSIONS` when enabled.
3. Otherwise, the first non-`None` value returned by the `workspace_requested`
   receivers, which is then entered (permission check, session update and
   `workspace_entered`).
4. Otherwise, `Http404`. A workspace id in the session that no longer exists also
   raises `Http404`.

## Enter, leave and switch

Each function accepts a request, an ASGI scope with `user` and `session` keys, or a user
followed by `session=`:

```python
from django.shortcuts import get_object_or_404, redirect
from django_workspaces import enter_workspace, get_workspace_model, leave_workspace, switch_workspace


def select_workspace(request, pk):
    workspace = get_object_or_404(get_workspace_model(), pk=pk)
    enter_workspace(request, workspace=workspace)
    return redirect("dashboard")


def deselect_workspace(request):
    leave_workspace(request)
    return redirect("home")


enter_workspace(user, workspace=workspace, session=session)  # outside a request
```

- `enter_workspace` stores the workspace primary key in the session and sends
  `workspace_entered`. With `WORKSPACE_CHECK_OBJECT_PERMISSIONS = True` it first raises
  `PermissionDenied` if `user.has_perm("<app_label>.view_<model_name>", workspace)` is
  false.
- `leave_workspace` does nothing when the session has no workspace; otherwise it
  removes it and sends `workspace_exited`.
- `switch_workspace` is `leave_workspace` followed by `enter_workspace`.
- Passing a user without `session` raises `ValueError`.
- In async code, await `aenter_workspace`, `aleave_workspace` and `aswitch_workspace`
  with the same arguments; with a request they use `request.auser()`.

## Signals

Import them from `django_workspaces` (or `django_workspaces.signals`). The sender is the
workspace model; receivers should accept `**kwargs`.

- `workspace_requested(sender, user)`: sent when the session has no workspace. Return a
  workspace to use it, or `None`.
- `workspace_entered(sender, user, workspace)` and `workspace_exited(sender, user,
  workspace)`: sent after entering and leaving.

```python
from django.apps import AppConfig


class MyAppConfig(AppConfig):
    name = "myapp"

    def ready(self):
        from django_workspaces import workspace_requested

        workspace_requested.connect(default_workspace)


def default_workspace(sender, user, **kwargs):
    if not user.is_authenticated:
        return None
    return sender.objects.filter(members=user).first()
```

The `members` relation is the project's own field, not part of the library. The async
functions send the signals with `asend`, so sync receivers run in a thread.

## Custom workspace model

Subclass `AbstractWorkspace` (it only defines `name` and `__str__`) and point
`WORKSPACE_MODEL` at it before the first `migrate`, as with `AUTH_USER_MODEL`:

```python
from django.conf import settings
from django.db import models
from django_workspaces.models import AbstractWorkspace


class Project(AbstractWorkspace):
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="projects")

    class Meta(AbstractWorkspace.Meta):
        pass
```

```python
WORKSPACE_MODEL = "myapp.Project"
```

Get the model with `django_workspaces.get_workspace_model()` instead of importing
`django_workspaces.models.Workspace`. To point a foreign key at the workspace model, use
`settings.WORKSPACE_MODEL`, and then set `WORKSPACE_MODEL` explicitly in settings, even
to the default: the library does not add it to Django settings.

## Header-based resolution

With `WORKSPACE_ID_HEADER = "X-Workspace-Id"`, a request carrying that header resolves
the workspace by primary key, before the session. It is a lookup only: it does not
check permissions or membership, does not change the session, and sends no signals.
Check that the user may access `request.workspace` in the view or an authorization
layer. A value that is not a valid primary key for the model raises `ValueError` (a 500
for integer keys), not `Http404`, so validate the header if clients may send anything.

## Django Channels

With the `channels` extra installed:

```python
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application
from django_workspaces.contrib.channels import WorkspaceMiddlewareStack

application = ProtocolTypeRouter(
    {
        "http": get_asgi_application(),
        "websocket": WorkspaceMiddlewareStack(URLRouter(websocket_urlpatterns)),
    }
)
```

`WorkspaceMiddlewareStack(inner)` is `AuthMiddlewareStack(WorkspaceMiddleware(inner))`.
To compose it yourself, put `WorkspaceMiddleware` inside the session and auth
middlewares; it raises `ImproperlyConfigured` when `scope["session"]` or
`scope["user"]` is missing.

- `WorkspaceMiddleware` resolves the workspace eagerly when the connection opens, with
  `aresolve_workspace`, and sets `scope["workspace"]` unless already set. It does not
  use `WORKSPACE_ID_HEADER`. When no workspace resolves, `Http404` is raised while
  connecting.
- In a consumer, `await aenter_workspace(self.scope, workspace)` updates the session
  but not `self.scope["workspace"]`, and Channels does not save the session for you:
  call `await self.scope["session"].asave()` (or `save()` via `database_sync_to_async`)
  to persist it.

## Pitfalls

- With `WORKSPACE_CHECK_OBJECT_PERMISSIONS = True`, access is checked when entering
  or resolving a workspace by header or session. Revoking access raises
  `PermissionDenied` for header resolution. For a workspace stored in the session,
  resolution removes the unauthorized session value and continues through the
  `workspace_requested` fallback instead of leaving the user trapped. This recovery
  behaves like leaving the workspace and sends `workspace_exited` (or
  `workspace_exited.asend` asynchronously).
- Without a `workspace_requested` receiver, every user without a workspace in the
  session, anonymous users included, gets `Http404` from `request.workspace`. Guard
  views that anonymous users can reach.
- `leave_workspace` resolves the stored workspace first, so it raises `Http404` if that
  workspace was deleted.
- Do not import `django_workspaces.contrib.channels` unless the `channels` extra is
  installed.

For the complete reference, consult the installed package's README and source.
