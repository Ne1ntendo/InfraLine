from datetime import timedelta
from unittest import mock

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import AccountStatus, UserRole
from apps.notifications.models import Notification, NotificationType
from apps.workorders.models import (
    WorkOrder, WorkOrderAssignment, WorkOrderHistory, WorkOrderStatus)

from .factories import make_location_tree, make_report, make_user
from .models import ModerationAction, ModerationRecord, Report, ReportStatus
from .services import approve_report


class ModerationTestCase(APITestCase):
    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.other = make_user('other')
        self.t1 = make_user('tech1', UserRole.TECHNICIAN)
        self.t2 = make_user('tech2', UserRole.TECHNICIAN)
        self.room = make_location_tree()[3]
        self.report = make_report(self.req, self.room, title='Projector broken')
        self.client.force_authenticate(self.admin)

    def approve(self, pk=None, **overrides):
        body = {'priority': 'High', 'technicianIds': [self.t1.id, self.t2.id],
                'notes': 'Bring a ladder'}
        body.update(overrides)
        body = {k: v for k, v in body.items() if v is not None}
        return self.client.post(
            f'/api/reports/{pk or self.report.id}/approve', body, format='json')

    def reject(self, pk=None, **body):
        return self.client.post(
            f'/api/reports/{pk or self.report.id}/reject', body, format='json')

    def priority(self, value, pk=None):
        return self.client.patch(
            f'/api/reports/{pk or self.report.id}/priority', {'priority': value},
            format='json')

    def fields(self, response):
        self.assertEqual(response.status_code, 400)
        return response.json()['error']['fields']

    def assert_untouched(self):
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.PENDING)
        self.assertIsNone(self.report.priority)
        for model in (WorkOrder, WorkOrderAssignment, WorkOrderHistory,
                      ModerationRecord, Notification):
            self.assertEqual(model.objects.count(), 0, model)

    def approved_report(self):
        report = make_report(self.req, self.room, title='Approved one')
        approve_report(report_id=report.id, admin=self.admin, priority='Low',
                       technicians=[self.t1, self.t2])
        Notification.objects.all().delete()
        return report


class QueueTests(ModerationTestCase):
    def test_lists_pending_reports_oldest_first(self):
        newer = make_report(self.other, self.room, title='Newer')
        Report.objects.filter(pk=newer.pk).update(
            created_at=timezone.now() + timedelta(hours=1))
        make_report(self.req, self.room, status=ReportStatus.REJECTED)
        make_report(self.req, self.room, status=ReportStatus.APPROVED)
        make_report(self.req, self.room).delete()  # soft deleted
        body = self.client.get('/api/moderation/reports').json()
        self.assertEqual([i['id'] for i in body['items']], [self.report.id, newer.id])
        self.assertEqual((body['total'], body['page'], body['pageCount']), (2, 1, 1))
        item = body['items'][0]
        self.assertEqual((item['status'], item['requester']['fullName']),
                         ('pending', 'Req'))
        newest = self.client.get('/api/moderation/reports?sort=newest').json()
        self.assertEqual([i['id'] for i in newest['items']], [newer.id, self.report.id])

    def test_bad_sort_is_400_and_empty_queue_is_empty(self):
        self.assertEqual(self.client.get('/api/moderation/reports?sort=x').status_code, 400)
        Report.objects.all().delete()
        self.assertEqual(self.client.get('/api/moderation/reports').json()['items'], [])

    def test_only_administrators(self):
        for user in (self.req, self.t1):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get('/api/moderation/reports').status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/moderation/reports').status_code, 401)


class ApproveTests(ModerationTestCase):
    def test_approving_puts_the_report_on_the_forum_with_a_work_order(self):
        response = self.approve()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body['status'], body['priority'], body['workOrderStatus']),
                         ('approved', 'High', 'assigned'))
        self.assertEqual(body['workOrder']['status'], 'assigned')

        self.report.refresh_from_db()
        self.assertEqual((self.report.status, self.report.priority),
                         (ReportStatus.APPROVED, 'High'))
        wo = WorkOrder.objects.get(report=self.report)
        self.assertEqual((wo.status, wo.notes, wo.assigned_by_id),
                         (WorkOrderStatus.ASSIGNED, 'Bring a ladder', self.admin.id))
        self.assertEqual(
            set(wo.assignments.filter(unassigned_at__isnull=True)
                .values_list('technician_id', flat=True)),
            {self.t1.id, self.t2.id})
        self.assertEqual(WorkOrderHistory.objects.filter(work_order=wo).count(), 1)
        record = ModerationRecord.objects.get()
        self.assertEqual((record.report_id, record.action, record.reason,
                          record.revision_id, record.administrator_id),
                         (self.report.id, ModerationAction.APPROVED, None, None,
                          self.admin.id))

        self.assertEqual(Notification.objects.filter(
            recipient=self.req, type=NotificationType.REPORT_APPROVED).count(), 1)
        for tech in (self.t1, self.t2):
            self.assertEqual(Notification.objects.filter(
                recipient=tech, type=NotificationType.TECHNICIAN_ASSIGNED).count(), 1)
        self.assertEqual(Notification.objects.count(), 3)

        self.client.force_authenticate(self.other)  # anyone can now see it on the forum
        ids = [i['id'] for i in self.client.get('/api/forum/reports').json()['items']]
        self.assertEqual(ids, [self.report.id])

    def test_notes_are_optional(self):
        self.assertEqual(self.approve(notes=None).status_code, 200)
        self.assertIsNone(WorkOrder.objects.get().notes)

    def test_validation_errors_use_the_screen_messages_and_save_nothing(self):
        cases = [
            ({'priority': None}, 'priority', 'Please set a priority.'),
            ({'priority': 'Urgent'}, 'priority', 'Priority must be Low, Medium or High.'),
            ({'technicianIds': None}, 'technicianIds', 'Please select at least one technician.'),
            ({'technicianIds': []}, 'technicianIds', 'Please select at least one technician.'),
            ({'technicianIds': [self.t1.id, 99999]}, 'technicianIds',
             'One or more technicians do not exist.'),
            ({'technicianIds': [self.req.id]}, 'technicianIds',
             'Only active technicians can be assigned.'),
            ({'notes': 'n' * 501}, 'notes', 'Notes are too long (max 500 characters).'),
        ]
        for overrides, field, message in cases:
            self.assertEqual(self.fields(self.approve(**overrides))[field], [message],
                             overrides)
            self.assert_untouched()

    def test_suspended_technician_cannot_be_assigned(self):
        self.t2.status = AccountStatus.SUSPENDED
        self.t2.save()
        self.assertIn('technicianIds', self.fields(self.approve()))
        self.assert_untouched()

    def test_second_approval_is_409_and_creates_no_second_work_order(self):
        self.assertEqual(self.approve().status_code, 200)
        before = Notification.objects.count()
        response = self.approve()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['code'], 'report_not_pending')
        self.assertEqual(WorkOrder.objects.count(), 1)
        self.assertEqual(ModerationRecord.objects.count(), 1)
        self.assertEqual(Notification.objects.count(), before)

    def test_only_pending_reports_can_be_approved(self):
        for status in (ReportStatus.REJECTED, ReportStatus.CLOSED, ReportStatus.ARCHIVED):
            report = make_report(self.req, self.room, status=status)
            self.assertEqual(self.approve(pk=report.id).status_code, 409, status)
        self.assertEqual(WorkOrder.objects.count(), 0)

    def test_missing_or_deleted_report_is_404(self):
        self.assertEqual(self.approve(pk=99999).status_code, 404)
        deleted = make_report(self.req, self.room)
        deleted.delete()
        self.assertEqual(self.approve(pk=deleted.id).status_code, 404)

    def test_only_administrators(self):
        for user in (self.req, self.t1):
            self.client.force_authenticate(user)
            self.assertEqual(self.approve().status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.approve().status_code, 401)
        self.assert_untouched()

    def test_failure_halfway_leaves_nothing_behind(self):
        with mock.patch('apps.reports.services.notify', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.approve()
        self.assert_untouched()


class RejectTests(ModerationTestCase):
    def test_rejecting_keeps_the_report_and_tells_the_requester_why(self):
        response = self.reject(reason='  Duplicate of #3  ')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'rejected')
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, ReportStatus.REJECTED)
        self.assertIsNone(self.report.deleted_at)  # kept, not deleted
        record = ModerationRecord.objects.get()
        self.assertEqual((record.action, record.reason, record.administrator_id),
                         (ModerationAction.REJECTED, 'Duplicate of #3', self.admin.id))
        note = Notification.objects.get()
        self.assertEqual((note.recipient_id, note.type, note.report_id),
                         (self.req.id, NotificationType.REPORT_REJECTED, self.report.id))
        self.assertIn('Duplicate of #3', note.content)
        self.assertEqual(WorkOrder.objects.count(), 0)

        self.client.force_authenticate(self.req)  # the author still sees it under "mine"
        mine = self.client.get('/api/forum/reports?scope=mine&status=rejected').json()
        self.assertEqual([i['id'] for i in mine['items']], [self.report.id])
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/forum/reports').json()['items'], [])

    def test_reason_is_required_and_limited(self):
        for body in ({}, {'reason': ''}, {'reason': '   '}, {'reason': None}):
            self.assertEqual(self.fields(self.reject(**body))['reason'],
                             ['Please enter a reason for rejection.'], body)
        self.assertEqual(self.fields(self.reject(reason='r' * 501))['reason'],
                         ['The reason is too long (max 500 characters).'])
        self.assert_untouched()
        self.assertEqual(self.reject(reason='r' * 500).status_code, 200)

    def test_cannot_reject_twice_or_reject_an_approved_report(self):
        self.assertEqual(self.reject(reason='no').status_code, 200)
        self.assertEqual(self.reject(reason='no').status_code, 409)
        approved = self.approved_report()
        self.assertEqual(self.reject(pk=approved.id, reason='no').status_code, 409)
        self.assertEqual(self.reject(pk=99999, reason='no').status_code, 404)

    def test_only_administrators(self):
        for user in (self.req, self.t1):
            self.client.force_authenticate(user)
            self.assertEqual(self.reject(reason='no').status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.reject(reason='no').status_code, 401)
        self.assert_untouched()


class PriorityTests(ModerationTestCase):
    def test_pending_report_gets_a_priority_without_notifications(self):
        response = self.priority('Medium')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['priority'], 'Medium')
        self.assertEqual(Notification.objects.count(), 0)

    def test_approved_report_notifies_author_and_current_technicians_only(self):
        report = self.approved_report()
        WorkOrderAssignment.objects.filter(technician=self.t2).update(
            unassigned_at=timezone.now())
        response = self.priority('High', pk=report.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['priority'], 'High')
        recipients = set(Notification.objects.filter(
            type=NotificationType.PRIORITY_UPDATED).values_list('recipient_id', flat=True))
        self.assertEqual(recipients, {self.req.id, self.t1.id})

    def test_change_is_added_to_activity_and_nothing_else_changes(self):
        report = self.approved_report()
        body = self.priority('High', pk=report.id).json()
        latest = body['activity'][0]
        self.assertEqual(
            (latest['type'], latest['fromPriority'], latest['toPriority']),
            ('priority', 'Low', 'High'))
        self.assertEqual((latest['by']['id'], latest['toStatus']), (self.admin.id, None))
        self.assertEqual(body['workOrderStatus'], 'assigned')

    def test_change_does_not_move_the_start_time(self):
        report = self.approved_report()
        url = f'/api/work-orders/{report.work_order.id}'
        started = self.client.patch(
            f'{url}/status', {'status': 'in_progress'}, format='json').json()['startedAt']
        self.priority('High', pk=report.id)
        body = self.client.get(url).json()
        self.assertEqual(body['startedAt'], started)
        self.assertEqual([a['type'] for a in body['activity']],
                         ['priority', 'status', 'approved', 'submitted'])

    def test_same_priority_notifies_nobody(self):
        report = self.approved_report()
        self.priority('Low', pk=report.id)
        self.assertEqual(report.work_order.history.count(), 1)
        self.assertEqual(self.priority('Low', pk=report.id).status_code, 200)
        self.assertEqual(Notification.objects.count(), 0)

    def test_closed_or_rejected_reports_cannot_change_priority(self):
        for status in (ReportStatus.REJECTED, ReportStatus.CLOSED, ReportStatus.ARCHIVED):
            report = make_report(self.req, self.room, status=status)
            self.assertEqual(self.priority('High', pk=report.id).status_code, 409, status)

    def test_bad_values_and_missing_report(self):
        self.assertEqual(self.fields(self.priority('Urgent'))['priority'],
                         ['Priority must be Low, Medium or High.'])
        self.assertEqual(self.fields(self.priority(None))['priority'],
                         ['Please set a priority.'])
        self.assertEqual(self.priority('High', pk=99999).status_code, 404)

    def test_only_administrators(self):
        for user in (self.req, self.t1):
            self.client.force_authenticate(user)
            self.assertEqual(self.priority('High').status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.priority('High').status_code, 401)