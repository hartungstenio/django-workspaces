"""Tests for module functions."""

# ruff: noqa: S106
from unittest import mock

import pytest
from asgiref.sync import async_to_sync
from django.apps import apps
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.test.client import AsyncClient, AsyncRequestFactory, Client, RequestFactory
from pytest_django.fixtures import Settings

from django_workspaces import (
    SESSION_KEY,
    aenter_workspace,
    aget_workspace,
    aleave_workspace,
    aresolve_workspace,
    aswitch_workspace,
    enter_workspace,
    get_workspace,
    get_workspace_model,
    leave_workspace,
    resolve_workspace,
    switch_workspace,
    workspace_entered,
    workspace_exited,
    workspace_requested,
)
from django_workspaces.models import Workspace

pytestmark = pytest.mark.django_db


def test_get_workspace_model_default(settings: Settings) -> None:
    """Test if :func:'`get_workspace_model` defaults to :class:`Workspace`."""
    del settings.WORKSPACE_MODEL

    got = get_workspace_model()

    assert got is Workspace


def test_get_workspace_model_swapped(settings: Settings) -> None:
    """Test if :func:'`get_workspace_model` gets the configured workspace model."""
    settings.INSTALLED_APPS += ["django.contrib.sites"]
    settings.WORKSPACE_MODEL = "sites.Site"

    got = get_workspace_model()

    assert got is apps.get_model("sites", "Site")


def test_resolve_workspace_with_session_non_existing(settings: Settings, client: Client) -> None:
    """Test if :func:`resolve_workspace` raises exception when session workspace does not exist."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    session = client.session
    session[SESSION_KEY] = "0"

    with pytest.raises(Http404):
        resolve_workspace(user, session)


def test_resolve_workspace_with_session_permission_denied(settings: Settings, client: Client) -> None:
    """Test if :func:`resolve_workspace` clears unauthorized session workspace and resolves again."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    fallback: Workspace = Workspace.objects.create(name="fallback workspace")
    session = client.session
    session[SESSION_KEY] = str(workspace.pk)
    mock_signal = mock.Mock(return_value=fallback)
    mock_exited = mock.Mock()

    workspace_requested.connect(mock_signal)
    workspace_exited.connect(mock_exited)
    try:
        with (
            mock.patch.object(user, "has_perm", return_value=False) as mock_has_perm,
            mock.patch("django_workspaces.enter_workspace") as mock_enter,
        ):
            got = resolve_workspace(user, session)
    finally:
        workspace_requested.disconnect(mock_signal)
        workspace_exited.disconnect(mock_exited)

    assert got == fallback
    assert SESSION_KEY not in session
    mock_has_perm.assert_called_once_with("django_workspaces.view_workspace", workspace)
    mock_enter.assert_called_once_with(user, fallback, session)
    mock_exited.assert_called_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)


def test_resolve_workspace_no_signal(settings: Settings, client: Client) -> None:
    """Test if :func:`resolve_workspace` raises exception when there are no signals to respond workspace requests."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    session = client.session

    with pytest.raises(Http404):
        resolve_workspace(user, session)


def test_resolve_workspace_requests_signal(settings: Settings, client: Client) -> None:
    """Test if :func:`resolve_workspace` uses requested workspace when there is no workspace in session."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    expected: Workspace = Workspace.objects.create(name="test workspace")
    session = client.session
    mock_signal = mock.Mock(return_value=expected)

    workspace_requested.connect(mock_signal)
    try:
        with mock.patch("django_workspaces.enter_workspace") as mock_enter:
            got = resolve_workspace(user, session)

        assert got == expected
        mock_enter.assert_called_once_with(user, got, session)
        mock_signal.assert_called_once_with(
            signal=workspace_requested,
            sender=Workspace,
            user=user,
        )
    finally:
        workspace_requested.disconnect(mock_signal)


def test_resolve_workspace_requests_signal_none(settings: Settings, client: Client) -> None:
    """Test if :func:`resolve_workspace` raises exception when signal return None."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    session = client.session
    mock_signal = mock.Mock(return_value=None)

    workspace_requested.connect(mock_signal)
    try:
        with pytest.raises(Http404):
            resolve_workspace(user, session)
    finally:
        workspace_requested.disconnect(mock_signal)


def test_aresolve_workspace_with_session(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aresolve_workspace` gets the session workspace."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    expected: Workspace = Workspace.objects.create(name="test workspace")

    session = async_client.session
    session[SESSION_KEY] = str(expected.pk)

    got = async_to_sync(aresolve_workspace)(user, session)

    assert got == expected


def test_aresolve_workspace_with_session_non_existing(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aresolve_workspace` raises exception when session workspace does not exist."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    session = async_client.session
    session[SESSION_KEY] = "0"

    with pytest.raises(Http404):
        async_to_sync(aresolve_workspace)(user, session)


def test_aresolve_workspace_with_session_permission_denied(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aresolve_workspace` clears unauthorized session workspace and resolves again."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    fallback: Workspace = Workspace.objects.create(name="fallback workspace")
    session = async_client.session
    session[SESSION_KEY] = str(workspace.pk)
    mock_signal = mock.AsyncMock(return_value=fallback)
    mock_exited = mock.AsyncMock()

    workspace_requested.connect(mock_signal)
    workspace_exited.connect(mock_exited)
    try:
        with (
            mock.patch.object(user, "ahas_perm", new=mock.AsyncMock(return_value=False)) as mock_ahas_perm,
            mock.patch("django_workspaces.aenter_workspace") as mock_aenter,
        ):
            got = async_to_sync(aresolve_workspace)(user, session)
    finally:
        workspace_requested.disconnect(mock_signal)
        workspace_exited.disconnect(mock_exited)

    assert got == fallback
    assert not async_to_sync(session.ahas_key)(SESSION_KEY)
    mock_ahas_perm.assert_awaited_once_with("django_workspaces.view_workspace", workspace)
    mock_aenter.assert_awaited_once_with(user, fallback, session)
    mock_exited.assert_awaited_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)


def test_aresolve_workspace_no_signal(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aresolve_workspace` raises exception when there are no signals to respond workspace requests."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    session = async_client.session

    with pytest.raises(Http404):
        async_to_sync(aresolve_workspace)(user, session)


def test_aresolve_workspace_requests_signal(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aresolve_workspace` uses requested workspace when there is no workspace in session."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    expected: Workspace = Workspace.objects.create(name="test workspace")
    session = async_client.session
    mock_signal = mock.AsyncMock(return_value=expected)

    workspace_requested.connect(mock_signal)
    try:
        with mock.patch("django_workspaces.aenter_workspace") as mock_aenter:
            got = async_to_sync(aresolve_workspace)(user, session)

        assert got == expected
        mock_aenter.assert_called_once_with(user, got, session)
        mock_signal.assert_awaited_once_with(
            signal=workspace_requested,
            sender=Workspace,
            user=user,
        )
    finally:
        workspace_requested.disconnect(mock_signal)


def test_aresolve_workspace_requests_signal_none(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aresolve_workspace` raises exception when signal return None."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    session = async_client.session
    mock_signal = mock.AsyncMock(return_value=None)

    workspace_requested.connect(mock_signal)
    try:
        with pytest.raises(Http404):
            async_to_sync(aresolve_workspace)(user, session)
    finally:
        workspace_requested.disconnect(mock_signal)


def test_get_workspace_with_session(settings: Settings, rf: RequestFactory, client: Client) -> None:
    """Test if :func:`get_workspace` gets the session workspace."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    expected: Workspace = Workspace.objects.create(name="test workspace")
    request = rf.get("/")
    request.user = user
    request.session = client.session
    request.session[SESSION_KEY] = str(expected.pk)

    with mock.patch("django_workspaces.resolve_workspace", return_value=expected) as mock_resolve:
        got = get_workspace(request)

    assert got == expected
    mock_resolve.assert_called_once_with(user, request.session)


def test_get_workspace_with_header(settings: Settings, rf: RequestFactory) -> None:
    """Test if :func:`get_workspace` returns the workspace identified by the request header."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_ID_HEADER = "x-workspace-id"

    expected: Workspace = Workspace.objects.create(name="test workspace")
    request = rf.get("/", headers={"x-workspace-id": str(expected.pk)})
    request.user = AnonymousUser()

    got = get_workspace(request)

    assert got == expected


def test_get_workspace_with_header_non_existing(settings: Settings, rf: RequestFactory) -> None:
    """Test if :func:`get_workspace` raises exception when the workspace from the header does not exist."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_ID_HEADER = "x-workspace-id"

    request = rf.get("/", headers={"x-workspace-id": "0"})

    with pytest.raises(Http404):
        get_workspace(request)


def test_get_workspace_with_header_permission_denied(settings: Settings, rf: RequestFactory) -> None:
    """Test if :func:`get_workspace` checks permissions for the workspace from the header."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_ID_HEADER = "x-workspace-id"
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    request = rf.get("/", headers={"x-workspace-id": str(workspace.pk)})
    request.user = user

    with (
        mock.patch.object(user, "has_perm", return_value=False) as mock_has_perm,
        pytest.raises(PermissionDenied),
    ):
        get_workspace(request)

    mock_has_perm.assert_called_once_with("django_workspaces.view_workspace", workspace)


def test_aget_workspace_with_session(
    settings: Settings, async_rf: AsyncRequestFactory, async_client: AsyncClient
) -> None:
    """Test if :func:`aget_workspace` gets the session workspace."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    request = async_rf.get("/")
    request.user = user
    request.auser = mock.AsyncMock(return_value=user)
    request.session = async_client.session

    expected: Workspace = Workspace.objects.create(name="test workspace")

    with mock.patch("django_workspaces.aresolve_workspace", return_value=expected) as mock_resolve:
        got = async_to_sync(aget_workspace)(request)

    assert got == expected
    mock_resolve.assert_awaited_once_with(user, request.session)


def test_aget_workspace_with_header(settings: Settings, async_rf: AsyncRequestFactory) -> None:
    """Test if :func:`aget_workspace` returns the workspace identified by the request header."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_ID_HEADER = "x-workspace-id"

    expected: Workspace = Workspace.objects.create(name="test workspace")
    request = async_rf.get("/", headers={"x-workspace-id": str(expected.pk)})
    request.auser = mock.AsyncMock(return_value=AnonymousUser())

    got = async_to_sync(aget_workspace)(request)

    assert got == expected


def test_aget_workspace_with_header_non_existing(settings: Settings, async_rf: AsyncRequestFactory) -> None:
    """Test if :func:`aget_workspace` raises exception when the workspace from the header does not exist."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_ID_HEADER = "x-workspace-id"

    request = async_rf.get("/", headers={"x-workspace-id": "0"})

    with pytest.raises(Http404):
        async_to_sync(aget_workspace)(request)


def test_aget_workspace_with_header_permission_denied(settings: Settings, async_rf: AsyncRequestFactory) -> None:
    """Test if :func:`aget_workspace` checks permissions for the workspace from the header."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_ID_HEADER = "x-workspace-id"
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    request = async_rf.get("/", headers={"x-workspace-id": str(workspace.pk)})
    request.auser = mock.AsyncMock(return_value=user)

    with (
        mock.patch.object(user, "ahas_perm", new=mock.AsyncMock(return_value=False)) as mock_ahas_perm,
        pytest.raises(PermissionDenied),
    ):
        async_to_sync(aget_workspace)(request)

    mock_ahas_perm.assert_awaited_once_with("django_workspaces.view_workspace", workspace)


def test_enter_workspace(settings: Settings, client: Client) -> None:
    """Test if :func:`enter_workspace` changes the workspace and dispatch signals."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = client.session
    mock_signal = mock.Mock()

    workspace_entered.connect(mock_signal)
    try:
        enter_workspace(user, workspace, session)
    finally:
        workspace_entered.disconnect(mock_signal)

    mock_signal.assert_called_once_with(signal=workspace_entered, sender=Workspace, user=user, workspace=workspace)
    assert session[SESSION_KEY] == str(workspace.pk)


def test_enter_workspace_request(settings: Settings, rf: RequestFactory, client: Client) -> None:
    """Test if :func:`enter_workspace` changes the workspace and dispatch signals."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    request = rf.get("/")
    request.user = user
    request.session = client.session

    workspace: Workspace = Workspace.objects.create(name="test workspace")
    mock_signal = mock.Mock()

    workspace_entered.connect(mock_signal)
    try:
        enter_workspace(request, workspace)
    finally:
        workspace_entered.disconnect(mock_signal)

    mock_signal.assert_called_once_with(signal=workspace_entered, sender=Workspace, user=user, workspace=workspace)
    assert request.session[SESSION_KEY] == str(workspace.pk)


def test_enter_workspace_scope(settings: Settings, client: Client) -> None:
    """Test if :func:`enter_workspace` changes the workspace and dispatch signals."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    session = client.session
    scope = {"user": user, "session": session}

    workspace: Workspace = Workspace.objects.create(name="test workspace")
    mock_signal = mock.Mock()

    workspace_entered.connect(mock_signal)
    try:
        enter_workspace(scope, workspace)
    finally:
        workspace_entered.disconnect(mock_signal)

    mock_signal.assert_called_once_with(signal=workspace_entered, sender=Workspace, user=user, workspace=workspace)
    assert session[SESSION_KEY] == str(workspace.pk)


def test_enter_workspace_permission_denied(settings: Settings, client: Client) -> None:
    """Test if :func:`enter_workspace` raises PermissionDenied when permission validation is enabled."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = client.session

    with (
        mock.patch.object(user, "has_perm", return_value=False) as mock_has_perm,
        pytest.raises(PermissionDenied),
    ):
        enter_workspace(user, workspace, session)

    mock_has_perm.assert_called_once_with("django_workspaces.view_workspace", workspace)


def test_enter_workspace_request_permission_denied(settings: Settings, rf: RequestFactory, client: Client) -> None:
    """Test if :func:`enter_workspace` raises PermissionDenied when called with a request."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    request = rf.get("/")
    request.user = user
    request.session = client.session
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    with (
        mock.patch.object(user, "has_perm", return_value=False),
        pytest.raises(PermissionDenied),
    ):
        enter_workspace(request, workspace)


def test_enter_workspace_scope_permission_denied(settings: Settings, client: Client) -> None:
    """Test if :func:`enter_workspace` raises PermissionDenied when called with a scope."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    session = client.session
    scope = {"user": user, "session": session}
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    with (
        mock.patch.object(user, "has_perm", return_value=False),
        pytest.raises(PermissionDenied),
    ):
        enter_workspace(scope, workspace)


def test_aenter_workspace(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aenter_workspace` changes the workspace and dispatch signals."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = async_client.session
    mock_signal = mock.AsyncMock()

    workspace_entered.connect(mock_signal)
    try:
        async_to_sync(aenter_workspace)(user, workspace, session)  # type: ignore[call-arg, arg-type]
    finally:
        workspace_entered.disconnect(mock_signal)

    mock_signal.assert_awaited_once_with(signal=workspace_entered, sender=Workspace, user=user, workspace=workspace)
    assert session[SESSION_KEY] == str(workspace.pk)


def test_aenter_workspace_request(settings: Settings, async_rf: AsyncRequestFactory, async_client: AsyncClient) -> None:
    """Test if :func:`aenter_workspace` changes the workspace and dispatch signals using a request."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    request = async_rf.get("/")
    request.user = user
    request.auser = mock.AsyncMock(return_value=user)
    request.session = async_client.session

    workspace: Workspace = Workspace.objects.create(name="test workspace")
    mock_signal = mock.AsyncMock()

    workspace_entered.connect(mock_signal)
    try:
        async_to_sync(aenter_workspace)(request, workspace)
    finally:
        workspace_entered.disconnect(mock_signal)

    mock_signal.assert_awaited_once_with(signal=workspace_entered, sender=Workspace, user=user, workspace=workspace)
    assert request.session[SESSION_KEY] == str(workspace.pk)


def test_aenter_workspace_scope(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aenter_workspace` changes the workspace and dispatch signals using a scope."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    session = async_client.session
    scope = {"user": user, "session": session}

    workspace: Workspace = Workspace.objects.create(name="test workspace")
    mock_signal = mock.AsyncMock()

    workspace_entered.connect(mock_signal)
    try:
        async_to_sync(aenter_workspace)(scope, workspace)  # type: ignore[arg-type]
    finally:
        workspace_entered.disconnect(mock_signal)

    mock_signal.assert_awaited_once_with(signal=workspace_entered, sender=Workspace, user=user, workspace=workspace)
    assert session[SESSION_KEY] == str(workspace.pk)


def test_aenter_workspace_permission_denied(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aenter_workspace` raises PermissionDenied when permission validation is enabled."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = async_client.session

    with (
        mock.patch.object(user, "ahas_perm", new=mock.AsyncMock(return_value=False)) as mock_ahas_perm,
        pytest.raises(PermissionDenied),
    ):
        async_to_sync(aenter_workspace)(user, workspace, session)  # type: ignore[call-arg, arg-type]

    mock_ahas_perm.assert_awaited_once_with("django_workspaces.view_workspace", workspace)


def test_aenter_workspace_request_permission_denied(
    settings: Settings, async_rf: AsyncRequestFactory, async_client: AsyncClient
) -> None:
    """Test if :func:`aenter_workspace` raises PermissionDenied when called with a request."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    request = async_rf.get("/")
    request.user = user
    request.auser = mock.AsyncMock(return_value=user)
    request.session = async_client.session
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    with (
        mock.patch.object(user, "ahas_perm", new=mock.AsyncMock(return_value=False)),
        pytest.raises(PermissionDenied),
    ):
        async_to_sync(aenter_workspace)(request, workspace)


def test_aenter_workspace_scope_permission_denied(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aenter_workspace` raises PermissionDenied when called with a scope."""
    del settings.WORKSPACE_MODEL
    settings.WORKSPACE_CHECK_OBJECT_PERMISSIONS = True

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    session = async_client.session
    scope = {"user": user, "session": session}
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    with (
        mock.patch.object(user, "ahas_perm", new=mock.AsyncMock(return_value=False)),
        pytest.raises(PermissionDenied),
    ):
        async_to_sync(aenter_workspace)(scope, workspace)  # type: ignore[arg-type]


def test_leave_workspace(settings: Settings, client: Client) -> None:
    """Test if :func:`leave_workspace` clears the workspace and dispatch signals."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = client.session
    session[SESSION_KEY] = str(workspace.pk)
    mock_signal = mock.Mock()

    workspace_exited.connect(mock_signal)
    try:
        leave_workspace(user, session)
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_called_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)
    assert SESSION_KEY not in session


def test_leave_workspace_without_workspace(settings: Settings, client: Client) -> None:
    """Test if :func:`leave_workspace` does nothing when no workspace is set."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    session = client.session
    session.pop(SESSION_KEY, None)
    mock_signal = mock.Mock()

    workspace_exited.connect(mock_signal)
    try:
        leave_workspace(user, session)
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_not_called()
    assert SESSION_KEY not in session


def test_leave_workspace_request(settings: Settings, rf: RequestFactory, client: Client) -> None:
    """Test if :func:`leave_workspace` clears the workspace and dispatch signals using a request."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    request = rf.get("/")
    request.user = user
    request.session = client.session
    request.session[SESSION_KEY] = str(workspace.pk)
    mock_signal = mock.Mock()

    workspace_exited.connect(mock_signal)
    try:
        leave_workspace(request)
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_called_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)
    assert SESSION_KEY not in request.session


def test_leave_workspace_scope(settings: Settings, client: Client) -> None:
    """Test if :func:`leave_workspace` clears the workspace and dispatch signals using a scope."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = client.session
    session[SESSION_KEY] = str(workspace.pk)
    scope = {"user": user, "session": session}
    mock_signal = mock.Mock()

    workspace_exited.connect(mock_signal)
    try:
        leave_workspace(scope)
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_called_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)
    assert SESSION_KEY not in session


def test_aleave_workspace(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aleave_workspace` clears the workspace and dispatch signals."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = async_client.session
    session[SESSION_KEY] = str(workspace.pk)
    mock_signal = mock.AsyncMock()

    workspace_exited.connect(mock_signal)
    try:
        async_to_sync(aleave_workspace)(user, session)  # type: ignore[call-arg, arg-type]
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_awaited_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)
    assert SESSION_KEY not in session


def test_aleave_workspace_without_workspace(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aleave_workspace` does nothing when no workspace is set."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    session = async_client.session
    session.pop(SESSION_KEY, None)
    mock_signal = mock.AsyncMock()

    workspace_exited.connect(mock_signal)
    try:
        async_to_sync(aleave_workspace)(user, session)  # type: ignore[call-arg, arg-type]
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_not_awaited()
    assert SESSION_KEY not in session


def test_aleave_workspace_request(settings: Settings, async_rf: AsyncRequestFactory, async_client: AsyncClient) -> None:
    """Test if :func:`aleave_workspace` clears the workspace and dispatch signals using a request."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    request = async_rf.get("/")
    request.user = user
    request.auser = mock.AsyncMock(return_value=user)
    request.session = async_client.session
    request.session[SESSION_KEY] = str(workspace.pk)
    mock_signal = mock.AsyncMock()

    workspace_exited.connect(mock_signal)
    try:
        async_to_sync(aleave_workspace)(request)
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_awaited_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)
    assert SESSION_KEY not in request.session


def test_aleave_workspace_scope(settings: Settings, async_client: AsyncClient) -> None:
    """Test if :func:`aleave_workspace` clears the workspace and dispatch signals using a scope."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = async_client.session
    session[SESSION_KEY] = str(workspace.pk)
    scope = {"user": user, "session": session}
    mock_signal = mock.AsyncMock()

    workspace_exited.connect(mock_signal)
    try:
        async_to_sync(aleave_workspace)(scope)  # type: ignore[arg-type]
    finally:
        workspace_exited.disconnect(mock_signal)

    mock_signal.assert_awaited_once_with(signal=workspace_exited, sender=Workspace, user=user, workspace=workspace)
    assert SESSION_KEY not in session


@mock.patch("django_workspaces.leave_workspace")
@mock.patch("django_workspaces.enter_workspace")
def test_switch_workspace(
    mock_enter_workspace: mock.Mock,
    mock_leave_workspace: mock.Mock,
    settings: Settings,
    client: Client,
) -> None:
    """Test if :func:`switch_workspace` leaves the old workspace and enters the new one."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = client.session

    switch_workspace(user, workspace, session)

    mock_leave_workspace.assert_called_once_with(user, session)
    mock_enter_workspace.assert_called_once_with(user, workspace, session)


@mock.patch("django_workspaces.leave_workspace")
@mock.patch("django_workspaces.enter_workspace")
def test_switch_workspace_request(
    mock_enter_workspace: mock.Mock,
    mock_leave_workspace: mock.Mock,
    settings: Settings,
    rf: RequestFactory,
    client: Client,
) -> None:
    """Test if :func:`switch_workspace` leaves the old workspace and enters the new one using a request."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    client.login(username="testuser", passworkd="testpw")
    request = rf.get("/")
    request.user = user
    request.session = client.session
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    switch_workspace(request, workspace)

    mock_leave_workspace.assert_called_once_with(request, None)
    mock_enter_workspace.assert_called_once_with(request, workspace, None)


@mock.patch("django_workspaces.leave_workspace")
@mock.patch("django_workspaces.enter_workspace")
def test_switch_workspace_scope(
    mock_enter_workspace: mock.Mock,
    mock_leave_workspace: mock.Mock,
    settings: Settings,
    client: Client,
) -> None:
    """Test if :func:`switch_workspace` leaves the old workspace and enters the new one using a scope."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    scope = {"user": user, "session": client.session}
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    switch_workspace(scope, workspace)

    mock_leave_workspace.assert_called_once_with(scope, None)
    mock_enter_workspace.assert_called_once_with(scope, workspace, None)


@mock.patch("django_workspaces.aleave_workspace")
@mock.patch("django_workspaces.aenter_workspace")
def test_aswitch_workspace(
    mock_aenter_workspace: mock.AsyncMock,
    mock_aleave_workspace: mock.AsyncMock,
    settings: Settings,
    async_client: AsyncClient,
) -> None:
    """Test if :func:`aswitch_workspace` leaves the old workspace and enters the new one."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    workspace: Workspace = Workspace.objects.create(name="test workspace")
    session = async_client.session

    async_to_sync(aswitch_workspace)(user, workspace, session)  # type: ignore[call-arg, arg-type]

    mock_aleave_workspace.assert_awaited_once_with(user, session)
    mock_aenter_workspace.assert_awaited_once_with(user, workspace, session)


@mock.patch("django_workspaces.aleave_workspace")
@mock.patch("django_workspaces.aenter_workspace")
def test_aswitch_workspace_request(
    mock_aenter_workspace: mock.AsyncMock,
    mock_aleave_workspace: mock.AsyncMock,
    settings: Settings,
    async_rf: AsyncRequestFactory,
    async_client: AsyncClient,
) -> None:
    """Test if :func:`aswitch_workspace` leaves the old workspace and enters the new one using a request."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    async_to_sync(async_client.alogin)(username="testuser", passworkd="testpw")
    request = async_rf.get("/")
    request.user = user
    request.auser = mock.AsyncMock(return_value=user)
    request.session = async_client.session
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    async_to_sync(aswitch_workspace)(request, workspace)

    mock_aleave_workspace.assert_awaited_once_with(request, None)
    mock_aenter_workspace.assert_awaited_once_with(request, workspace, None)


@mock.patch("django_workspaces.aleave_workspace")
@mock.patch("django_workspaces.aenter_workspace")
def test_aswitch_workspace_scope(
    mock_aenter_workspace: mock.AsyncMock,
    mock_aleave_workspace: mock.AsyncMock,
    settings: Settings,
    async_client: AsyncClient,
) -> None:
    """Test if :func:`aswitch_workspace` leaves the old workspace and enters the new one using a scope."""
    del settings.WORKSPACE_MODEL

    user = User.objects.create(username="testuser", email="test@example.com", password="testpw")
    scope = {"user": user, "session": async_client.session}
    workspace: Workspace = Workspace.objects.create(name="test workspace")

    async_to_sync(aswitch_workspace)(scope, workspace)  # type: ignore[arg-type]

    mock_aleave_workspace.assert_awaited_once_with(scope, None)
    mock_aenter_workspace.assert_awaited_once_with(scope, workspace, None)
