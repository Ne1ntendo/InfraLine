from unittest import mock

from django.test import TestCase
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import AccountStatus, UserRole
from apps.notifications.models import Notification, NotificationType
from apps.reports.factories import make_location_tree, make_report, make_user

from . import services
from .exceptions import WorkOrderNotReassignable
from .models import (
    WorkOrder, WorkOrderAssignment, WorkOrderHistory, WorkOrderStatus)


class WorkOrderServiceTestCase(TestCase):
    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.t1 = make_user('tech1', UserRole.TECHNICIAN)
        self.t2 = make_user('tech2', UserRole.TECHNICIAN)
        self.t3 = make_user('tech3', UserRole.TECHNICIAN)
        self.report = make_report(self.req, make_location_tree()[3], title='Projector')

    def make(self, technicians=None, **kwargs):
        if technicians is None:
            technicians = [self.t1, self.t2]
        return services.create_work_order(
            report=self.report, admin=self.admin, technicians=technicians, **kwargs)

    def active_ids(self, work_order):
        return set(work_order.assignments.filter(unassigned_at__isnull=True)
                   .values_list('technician_id', flat=True))

    def notified(self, user, type_):
        return Notification.objects.filter(recipient=user, type=type_).count()


class CreateWorkOrderTests(WorkOrderServiceTestCase):
    def test_creates_work_order_history_assignments_and_notifications(self):
        wo = self.make(notes='  Bring a ladder  ')
        self.assertEqual((wo.status, wo.assigned_by_id, wo.report_id),
                         (WorkOrderStatus.ASSIGNED, self.admin.id, self.report.id))
        self.assertEqual(wo.notes, 'Bring a ladder')
        history = WorkOrderHistory.objects.get(work_order=wo)
        self.assertEqual((history.previous_status, history.new_status, history.updated_by_id),
                         (None, 'assigned', self.admin.id))
        self.assertEqual(self.active_ids(wo), {self.t1.id, self.t2.id})
        self.assertEqual(self.notified(self.t1, NotificationType.TECHNICIAN_ASSIGNED), 1)
        self.assertEqual(self.notified(self.t2, NotificationType.TECHNICIAN_ASSIGNED), 1)
        self.assertEqual(Notification.objects.count(), 2)

    def test_duplicates_are_ignored_and_empty_notes_become_null(self):
        wo = self.make([self.t1, self.t1], notes='   ')
        self.assertEqual(wo.assignments.count(), 1)
        self.assertIsNone(wo.notes)

    def test_needs_at_least_one_technician(self):
        with self.assertRaises(ValidationError) as ctx:
            self.make([])
        self.assertEqual(ctx.exception.detail['technicianIds'][0],
                         'Please select at least one technician.')
        self.assertEqual(WorkOrder.objects.count(), 0)

    def test_only_active_technicians(self):
        for bad in (self.req, self.admin):
            with self.assertRaises(ValidationError):
                self.make([self.t1, bad])
        self.t2.status = AccountStatus.SUSPENDED
        self.t2.save()
        with self.assertRaises(ValidationError):
            self.make([self.t2])
        self.assertEqual(WorkOrder.objects.count(), 0)

    def test_notes_limit(self):
        self.make(notes='n' * 500)
        other = make_report(self.req, self.report.location)
        with self.assertRaises(ValidationError) as ctx:
            services.create_work_order(
                report=other, admin=self.admin, technicians=[self.t1], notes='n' * 501)
        self.assertEqual(ctx.exception.detail['notes'][0],
                         'Notes are too long (max 500 characters).')


class SetAssignmentsTests(WorkOrderServiceTestCase):
    def setUp(self):
        super().setUp()
        self.wo = self.make(notes='first')
        Notification.objects.all().delete()

    def set(self, technicians, **kwargs):
        return services.set_assignments(
            work_order=self.wo, admin=self.admin, technicians=technicians, **kwargs)

    def test_adds_removes_and_keeps(self):
        self.set([self.t2, self.t3])
        self.assertEqual(self.active_ids(self.wo), {self.t2.id, self.t3.id})
        removed = WorkOrderAssignment.objects.get(technician=self.t1)
        self.assertIsNotNone(removed.unassigned_at)  # history kept, not deleted
        self.assertEqual(self.notified(self.t3, NotificationType.TECHNICIAN_ASSIGNED), 1)
        self.assertEqual(self.notified(self.t1, NotificationType.TECHNICIAN_UNASSIGNED), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.t2).count(), 0)
        self.assertEqual(Notification.objects.count(), 2)

    def test_same_list_changes_nothing_and_notifies_nobody(self):
        self.set([self.t1, self.t2])
        self.assertEqual(WorkOrderAssignment.objects.count(), 2)
        self.assertEqual(Notification.objects.count(), 0)

    def test_a_removed_technician_can_be_added_again(self):
        self.set([self.t2])
        self.set([self.t1, self.t2])
        self.assertEqual(WorkOrderAssignment.objects.filter(technician=self.t1).count(), 2)
        self.assertEqual(self.active_ids(self.wo), {self.t1.id, self.t2.id})

    def test_notes_only_change_when_sent(self):
        self.set([self.t1])
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.notes, 'first')
        self.set([self.t1], notes='second')
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.notes, 'second')
        self.set([self.t1], notes='')
        self.wo.refresh_from_db()
        self.assertIsNone(self.wo.notes)

    def test_validation_changes_nothing(self):
        with self.assertRaises(ValidationError):
            self.set([])
        with self.assertRaises(ValidationError):
            self.set([self.t1], notes='n' * 501)
        self.assertEqual(self.active_ids(self.wo), {self.t1.id, self.t2.id})

    def test_only_open_work_orders_can_be_reassigned(self):
        for status in (WorkOrderStatus.HALTED, WorkOrderStatus.CLOSED,
                       WorkOrderStatus.ARCHIVED):
            WorkOrder.objects.filter(pk=self.wo.pk).update(status=status)
            with self.assertRaises(WorkOrderNotReassignable):
                self.set([self.t3])
        self.assertEqual(self.active_ids(self.wo), {self.t1.id, self.t2.id})
        WorkOrder.objects.filter(pk=self.wo.pk).update(status=WorkOrderStatus.IN_PROGRESS)
        self.set([self.t3])  # in progress is fine
        self.assertEqual(self.active_ids(self.wo), {self.t3.id})

    def test_deleted_work_order_is_not_found(self):
        self.wo.delete()  # soft delete
        with self.assertRaises(NotFound):
            self.set([self.t3])

    def test_failure_halfway_rolls_everything_back(self):
        with mock.patch('apps.workorders.services._notify_unassigned',
                        side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.set([self.t3], notes='changed')
        self.assertEqual(self.active_ids(self.wo), {self.t1.id, self.t2.id})
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.notes, 'first')
        self.assertEqual(Notification.objects.count(), 0)