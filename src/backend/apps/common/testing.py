"""Helpers shared by the Phase 9 tests."""
import re

from django.apps import apps as django_apps
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.files.storage import InMemoryStorage
from apps.reports.factories import (
    make_forum_report, make_location_tree, make_report, make_user)
from apps.reports.models import Report, ReportStatus
from apps.workorders.models import CompletionRecord, WorkOrder, WorkOrderStatus

PUBLIC_ROUTES = {'api/auth/login', 'api/health'}


def _walk(patterns, prefix=''):
    for entry in patterns:
        route = prefix + str(entry.pattern)
        if isinstance(entry, URLResolver):
            yield from _walk(entry.url_patterns, route)
        elif isinstance(entry, URLPattern):
            yield route, entry.callback


def api_endpoints():
    """[(route, view callback)] for every URL under /api/, found from the URL resolver."""
    return [(route, callback) for route, callback in _walk(get_resolver().url_patterns)
            if route.startswith('api/')]


def api_routes():
    """Concrete route strings (no leading slash); every <int:pk> becomes 1."""
    return sorted({re.sub(r'<[^>]+>', '1', route) for route, _ in api_endpoints()})


def app_models():
    """Every concrete model of the project's own apps."""
    return [m for m in django_apps.get_models() if m.__module__.startswith('apps.')]


def row_counts():
    return {m._meta.label: m._base_manager.count() for m in app_models()}


class World:
    """Mixin for APITestCase/TestCase: one of every kind of user and report."""

    ALLOWED_DELETE_STATUSES = {401, 403, 404, 405}

    def build_world(self):
        InMemoryStorage.objects.clear()
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.other = make_user('other')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.stranger = make_user('stranger', UserRole.TECHNICIAN)
        self.room = make_location_tree()[3]
        self.pending = make_report(self.req, self.room, title='Pending one')
        self.rejected = make_report(
            self.req, self.room, title='Rejected one', status=ReportStatus.REJECTED)
        self.forum = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech], title='On forum')
        self.wo = self.forum.work_order
        self.closed = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech],
            wo_status=WorkOrderStatus.CLOSED, title='Closed one')
        Report.objects.filter(pk=self.closed.pk).update(status=ReportStatus.CLOSED)
        WorkOrder.objects.filter(pk=self.closed.work_order.pk).update(
            closed_at=timezone.now())
        CompletionRecord.objects.create(
            work_order=self.closed.work_order, closed_by=self.tech,
            reason='Fixed', is_resolved=True)

    def attempt_all_deletes(self):
        """DELETE every API route as anonymous, requester, technician and administrator.
        Every answer must be 401/403/404/405 and no table may change."""
        before = row_counts()
        bad = []
        who = (('anonymous', None), ('requester', self.req),
               ('technician', self.tech), ('administrator', self.admin))
        for label, user in who:
            self.client.force_authenticate(user)
            for route in api_routes():
                response = self.client.delete('/' + route)
                if response.status_code not in self.ALLOWED_DELETE_STATUSES:
                    bad.append(f'{label} DELETE /{route} -> {response.status_code}')
        self.client.force_authenticate(None)
        self.assertEqual(bad, [])
        self.assertEqual(row_counts(), before)

def endpoint_signatures():
    """{(METHOD, '/api/path/{id}')} for every route and HTTP method the views implement."""
    pairs = set()
    for route, callback in api_endpoints():
        path = '/' + re.sub(r'<[^>]+>', '{id}', route)
        view_class = getattr(callback, 'cls', None)
        for method in ('get', 'post', 'put', 'patch', 'delete'):
            if view_class is not None and hasattr(view_class, method):
                pairs.add((method.upper(), path))
    return pairs