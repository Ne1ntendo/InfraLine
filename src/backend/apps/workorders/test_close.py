from threading import Barrier, Thread
from unittest import mock

from django.db import connection
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage
from apps.reports.factories import (
    MEMORY, make_forum_report, make_location_tree, make_report, make_user, upload)
from apps.reports.models import ReportStatus
from apps.reports.services import approve_report

from . import services
from .exceptions import WorkOrderNotOpen
from .models import CompletionRecord, WorkOrder, WorkOrderStatus


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class Phase5Tests(APITestCase):
    def setUp(self):
        InMemoryStorage.objects.clear()
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.other = make_user('other')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.stranger = make_user('stranger', UserRole.TECHNICIAN)
        self.campus, _, _, self.room = make_location_tree()
        self.report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech], title='Projector')
        self.wo = self.report.work_order
        self.url = f'/api/work-orders/{self.wo.id}'
        self.client.force_authenticate(self.tech)

    def close(self, **body):
        data = {'reason': 'Replaced the lamp', 'resolved': 'true',
                'files': [upload('proof.png')], **body}
        data = {key: value for key, value in data.items() if value is not None}
        return self.client.post(f'{self.url}/close', data, format='multipart')

    def set_status(self, status):
        return self.client.patch(f'{self.url}/status', {'status': status}, format='json')

    def test_status_moves_forward_only(self):
        response = self.set_status('in_progress')
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.json()['startedAt'])
        self.assertEqual(response.json()['activity'][0]['toStatus'], 'in_progress')
        self.assertEqual(self.set_status('in_progress').status_code, 200)  # no-op
        self.assertEqual(self.wo.history.count(), 2)
        self.assertEqual(self.set_status('assigned').status_code, 409)
        self.assertEqual(self.set_status('closed').status_code, 400)

    def test_roles(self):
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.set_status('in_progress').status_code, 404)
        self.assertEqual(self.close().status_code, 404)
        self.assertEqual(InMemoryStorage.objects, {})
        self.client.force_authenticate(self.req)
        self.assertEqual(self.client.get('/api/work-orders').status_code, 403)
        self.assertEqual(self.close().status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/history').status_code, 401)

    def test_an_unassigned_technician_loses_access(self):
        self.wo.assignments.update(unassigned_at=self.wo.created_at)
        self.assertEqual(self.set_status('in_progress').status_code, 404)

    def test_close_validation(self):
        fields = self.close(reason='', resolved=None, files=None).json()['error']['fields']
        self.assertEqual(set(fields), {'reason', 'resolved'})
        fields = self.close(files=None).json()['error']['fields']
        self.assertEqual(fields['files'],
                         ['Please attach at least one file as proof of the fix.'])
        self.assertEqual(self.close(reason='x' * 501).status_code, 400)
        self.assertEqual(CompletionRecord.objects.count(), 0)

    def test_close_resolved(self):
        response = self.close()
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body['status'], body['resolved']), ('closed', True))
        self.assertEqual(len(body['closure']['attachments']), 1)
        self.assertEqual(body['technicianIds'], [self.tech.id])
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.CLOSED)
        self.assertEqual(self.client.get('/api/forum/reports').json()['total'], 0)
        self.assertEqual(self.client.get('/api/work-orders').json()['total'], 0)
        self.assertEqual(self.close().status_code, 409)
        self.assertEqual(len(InMemoryStorage.objects), 1)

    def test_not_resolved_needs_no_file(self):
        self.assertEqual(self.close(resolved='false', files=None).status_code, 200)

    def test_failure_rolls_back_and_removes_uploads(self):
        with mock.patch('apps.workorders.services.CompletionRecord.objects.create',
                        side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.close()
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.status, WorkOrderStatus.ASSIGNED)
        self.assertEqual(Attachment.objects.count(), 0)
        self.assertEqual(InMemoryStorage.objects, {})

    def test_checklist_scope_and_search(self):
        make_forum_report(self.req, self.room, self.admin,
                          technicians=[self.stranger], priority='High')
        self.assertEqual(self.client.get('/api/work-orders').json()['total'], 1)
        found = self.client.get('/api/work-orders', {'search': f'WO-{self.wo.id}'})
        self.assertEqual(found.json()['items'][0]['id'], self.wo.id)
        self.client.force_authenticate(self.admin)
        items = self.client.get('/api/work-orders').json()['items']
        self.assertEqual([i['priority'] for i in items], ['High', 'Medium'])
        only = self.client.get('/api/work-orders', {'technician': self.stranger.id})
        self.assertEqual(only.json()['total'], 1)

    def test_history_is_open_to_everyone_logged_in(self):
        self.close()
        for user in (self.req, self.other, self.stranger, self.admin):
            self.client.force_authenticate(user)
            items = self.client.get('/api/history', {'campus': self.campus.id}).json()
            self.assertEqual(items['total'], 1)
            report = self.client.get(f'/api/reports/{self.report.id}')
            self.assertEqual(report.json()['closure']['reason'], 'Replaced the lamp')
        self.assertEqual(self.client.get('/api/history/counts').json(),
                         {'all': 1, 'resolved': 1, 'notResolved': 0})
        none = self.client.get('/api/history', {'resolved': 'false'})
        self.assertEqual(none.json()['total'], 0)
        self.assertEqual(self.client.get('/api/history', {'days': 'x'}).status_code, 400)

    def test_list_query_count_does_not_grow(self):
        self.client.force_authenticate(self.admin)
        with self.assertNumQueries(5):
            self.client.get('/api/work-orders')
        for _ in range(3):
            make_forum_report(self.req, self.room, self.admin, technicians=[self.tech])
        with self.assertNumQueries(5):
            self.client.get('/api/work-orders')


@skipUnlessDBFeature('has_select_for_update')  # PostgreSQL; SQLite has no row locks
class ConcurrentCloseTests(TransactionTestCase):
    serialized_rollback = True  # put the seeded tags back after the flush

    def test_two_closes_at_once_record_one(self):
        admin = make_user('boss', UserRole.ADMINISTRATOR)
        tech = make_user('tech', UserRole.TECHNICIAN)
        report = make_report(make_user('req'), make_location_tree()[3])
        approve_report(report_id=report.id, admin=admin, priority='High',
                       technicians=[tech])
        wo = WorkOrder.objects.get()
        barrier = Barrier(2, timeout=30)
        results = []

        def close(actor):
            try:
                barrier.wait()
                services.close_work_order(
                    work_order_id=wo.id, actor=actor, reason='done', resolved=False)
                results.append('closed')
            except WorkOrderNotOpen:
                results.append('refused')
            except Exception as exc:  # surface it in the assertion below
                results.append(repr(exc))
            finally:
                connection.close()

        threads = [Thread(target=close, args=(actor,)) for actor in (admin, tech)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)

        self.assertEqual(sorted(results), ['closed', 'refused'])
        self.assertEqual(CompletionRecord.objects.count(), 1)