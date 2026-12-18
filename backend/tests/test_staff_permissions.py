"""Every staff route refuses everyone but staff-scoped staff (T022). Data-driven over staff.urls,
so routes added by later stories are covered automatically."""

import uuid

import pytest
from django.urls import URLPattern, URLResolver
from rest_framework.test import APIClient

from accounts.models import User
from staff import urls as staff_urls
from tests.conftest import staff_token

pytestmark = pytest.mark.django_db

OPEN = {"auth/otp/request/", "auth/otp/verify/", "auth/token/refresh/"}


def _routes(patterns, prefix=""):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from _routes(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p


def _fill(route, pattern):
    path = route
    for name, converter in pattern.pattern.converters.items():
        kind = type(converter).__name__
        value = str(uuid.uuid4()) if kind == "UUIDConverter" else "1"
        for token in (f"<int:{name}>", f"<uuid:{name}>", f"<str:{name}>", f"<slug:{name}>", f"<{name}>"):
            path = path.replace(token, value)
    return "/api/v1/staff/" + path


def _methods(pattern):
    view = getattr(pattern.callback, "view_class", None) or getattr(pattern.callback, "cls", None)
    allowed = [m for m in ("get", "post", "put", "patch", "delete") if hasattr(view, m)]
    return allowed or ["get"]


ROUTES = [
    (route, _fill(route, pattern), method)
    for route, pattern in _routes(staff_urls.urlpatterns)
    if route not in OPEN
    for method in _methods(pattern)
]


def test_there_are_routes_to_check():
    assert len(ROUTES) > 10


def _call(client, method, path):
    return getattr(client, method)(path, {}, format="json")


@pytest.mark.parametrize("route,path,method", ROUTES)
def test_anonymous_is_401(route, path, method):
    response = _call(APIClient(), method, path)
    assert response.status_code == 401, (method, path)


@pytest.mark.parametrize("route,path,method", ROUTES)
def test_app_tokens_are_403_not_staff(route, path, method, app_token_client):
    tenant = User.objects.create_user("+255744100001")
    scout = User.objects.create_user("+255744100002", role=User.Role.SCOUT)
    staff_app = User.objects.create_user("+255744100003", role=User.Role.STAFF, is_staff=True)
    for user in (tenant, scout, staff_app):
        response = _call(app_token_client(user), method, path)
        assert response.status_code == 403, (user.phone, method, path)
        assert response.data["code"] == "not_staff"


@pytest.mark.parametrize("route,path,method", ROUTES)
def test_staff_token_of_demoted_user_is_403(route, path, method, staff_user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_token(staff_user)}")
    User.objects.filter(pk=staff_user.pk).update(is_staff=False)
    response = _call(client, method, path)
    assert response.status_code == 403
    assert response.data["code"] == "not_staff"


def test_staff_token_for_scoped_staff_works(staff_client):
    assert staff_client.get("/api/v1/staff/me/").status_code == 200
    assert staff_client.get("/api/v1/staff/dashboard/").status_code == 200


def test_admin_is_superuser_only(client, staff_user, superuser):
    client.force_login(staff_user)
    assert client.get("/admin/").status_code == 302  # sent to the admin login
    client.force_login(superuser)
    assert client.get("/admin/").status_code == 200
