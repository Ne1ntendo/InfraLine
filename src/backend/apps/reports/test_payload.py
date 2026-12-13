from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.workorders.models import WorkOrder, WorkOrderAssignment

from .factories import make_forum_report, make_location_tree, make_report, make_user
from .services import reject_report


class PayloadTestCase(APITestCase):
    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.t1 = make_user('tech1', UserRole.TECHNICIAN)
        self.t2 = make_user('tech2', UserRole.TECHNICIAN)
        self.room = make_location_tree()[3]
        self.client.force_authenticate(self.admin)

    def live(self, **kwargs):
        kwargs.setdefault('technicians', [self.t1, self.t2])
        return make_forum_report(self.req, self.room, self.admin, **kwargs)

    def detail(self, report):
        return self.client.get(f'/api/reports/{report.id}').json()

    def forum(self):
        return self.client.get('/api/forum/reports?pageSize=100').json()['items']


class TechnicianPayloadTests(PayloadTestCase):
    def expected(self, *users):
        return ([u.id for u in users],
                [{'id': u.id, 'fullName': u.full_name} for u in users])

    def assert_technicians(self, payload, *users):
        self.assertEqual(
            (payload['technicianIds'], payload['technicians']), self.expected(*users))

    def test_forum_and_detail_list_the_assigned_technicians(self):
        report = self.live()
        self.assert_technicians(self.forum()[0], self.t1, self.t2)
        self.assert_technicians(self.detail(report), self.t1, self.t2)

    def test_unassigned_technicians_are_left_out(self):
        report = self.live()
        WorkOrderAssignment.objects.filter(technician=self.t1).update(
            unassigned_at=timezone.now())
        self.assert_technicians(self.forum()[0], self.t2)
        self.assert_technicians(self.detail(report), self.t2)

    def test_reassigning_returns_the_new_list(self):
        self.live(technicians=[self.t1])
        work_order = WorkOrder.objects.get()
        response = self.client.put(
            f'/api/work-orders/{work_order.id}/assignments',
            {'technicianIds': [self.t2.id]}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assert_technicians(response.json(), self.t2)

    def test_pending_report_has_no_technicians(self):
        report = make_report(self.req, self.room)
        self.assert_technicians(self.detail(report))
        queue = self.client.get('/api/moderation/reports').json()['items']
        self.assert_technicians(queue[0])

    def test_soft_deleted_work_order_shows_no_technicians(self):
        report = self.live()
        WorkOrder.objects.get().delete()
        self.assert_technicians(self.detail(report))

    def test_forum_queries_do_not_grow_with_technicians(self):  # NFR-01
        def count():
            with CaptureQueriesContext(connection) as ctx:
                self.forum()
            return len(ctx.captured_queries)

        self.live()
        before = count()
        for i in range(10):
            self.live(title=f'More {i}')
        self.assertEqual(count(), before)


class RejectionReasonTests(PayloadTestCase):
    def test_author_and_administrator_see_the_reason(self):
        report = make_report(self.req, self.room)
        reject_report(report_id=report.id, admin=self.admin, reason='Duplicate')
        for user in (self.req, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(self.detail(report)['rejectionReason'], 'Duplicate')
        self.client.force_authenticate(self.t1)
        self.assertEqual(
            self.client.get(f'/api/reports/{report.id}').status_code, 404)

    def test_reason_is_null_unless_rejected(self):
        for report in (make_report(self.req, self.room), self.live()):
            self.assertIsNone(self.detail(report)['rejectionReason'])