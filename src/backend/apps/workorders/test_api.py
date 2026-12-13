from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.notifications.models import Notification, NotificationType
from apps.reports.factories import make_location_tree, make_report, make_user
from apps.reports.services import approve_report

from .models import WorkOrder, WorkOrderStatus


class AssignmentApiTests(APITestCase):
    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.t1 = make_user('tech1', UserRole.TECHNICIAN)
        self.t2 = make_user('tech2', UserRole.TECHNICIAN)
        self.t3 = make_user('tech3', UserRole.TECHNICIAN)
        self.report = make_report(self.req, make_location_tree()[3], title='Projector')
        approve_report(report_id=self.report.id, admin=self.admin, priority='High',
                       technicians=[self.t1, self.t2], notes='first')
        self.wo = WorkOrder.objects.get()
        Notification.objects.all().delete()
        self.client.force_authenticate(self.admin)

    def put(self, body, pk=None):
        return self.client.put(
            f'/api/work-orders/{pk or self.wo.id}/assignments', body, format='json')

    def active(self):
        return set(self.wo.assignments.filter(unassigned_at__isnull=True)
                   .values_list('technician_id', flat=True))

    def fields(self, response):
        self.assertEqual(response.status_code, 400)
        return response.json()['error']['fields']

    def test_replaces_technicians_and_returns_the_report(self):
        response = self.put({'technicianIds': [self.t2.id, self.t3.id]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['id'], self.report.id)
        self.assertEqual(self.active(), {self.t2.id, self.t3.id})
        self.assertEqual(Notification.objects.filter(
            recipient=self.t3, type=NotificationType.TECHNICIAN_ASSIGNED).count(), 1)
        self.assertEqual(Notification.objects.filter(
            recipient=self.t1, type=NotificationType.TECHNICIAN_UNASSIGNED).count(), 1)

    def test_notes_change_only_when_sent(self):
        self.put({'technicianIds': [self.t1.id]})
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.notes, 'first')
        self.put({'technicianIds': [self.t1.id], 'notes': 'second'})
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.notes, 'second')

    def test_validation_messages(self):
        self.assertEqual(self.fields(self.put({}))['technicianIds'],
                         ['Please select at least one technician.'])
        self.assertEqual(self.fields(self.put({'technicianIds': []}))['technicianIds'],
                         ['Please select at least one technician.'])
        self.assertEqual(
            self.fields(self.put({'technicianIds': [self.t1.id], 'notes': 'n' * 501}))['notes'],
            ['Notes are too long (max 500 characters).'])
        self.assertEqual(self.fields(self.put({'technicianIds': [self.req.id]}))['technicianIds'],
                         ['Only active technicians can be assigned.'])
        self.assertEqual(self.active(), {self.t1.id, self.t2.id})

    def test_closed_work_order_is_409(self):
        WorkOrder.objects.filter(pk=self.wo.pk).update(status=WorkOrderStatus.CLOSED)
        response = self.put({'technicianIds': [self.t3.id]})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['code'], 'work_order_not_reassignable')

    def test_missing_work_order_is_404(self):
        self.assertEqual(self.put({'technicianIds': [self.t1.id]}, pk=99999).status_code, 404)

    def test_only_administrators(self):
        for user in (self.req, self.t1):
            self.client.force_authenticate(user)
            self.assertEqual(self.put({'technicianIds': [self.t3.id]}).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.put({'technicianIds': [self.t3.id]}).status_code, 401)
        self.assertEqual(self.active(), {self.t1.id, self.t2.id})