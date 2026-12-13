from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from apps.workorders.models import (
    WorkOrder, WorkOrderAssignment, WorkOrderHistory, WorkOrderStatus)

from .models import ModerationRecord, Report, ReportStatus

MODELS = (Report, WorkOrder, WorkOrderAssignment, WorkOrderHistory, ModerationRecord)


@override_settings(DEBUG=True)
class SeedDemoReportsTests(TestCase):
    def setUp(self):
        call_command('seed_catalog', stdout=StringIO())

    def seed(self):
        call_command('seed_demo_reports', stdout=StringIO())

    def counts(self):
        return [model.objects.count() for model in MODELS]

    def test_every_record_the_workflow_would_create_exists(self):
        self.seed()
        for work_order in WorkOrder.objects.all():
            self.assertTrue(work_order.assignments.exists(), work_order)
            newest = work_order.history.order_by('-id').first()
            self.assertEqual(newest.new_status, work_order.status)
        for report in Report.objects.exclude(status=ReportStatus.PENDING):
            self.assertEqual(report.moderation_records.count(), 1, report)
        closed = WorkOrder.objects.get(status=WorkOrderStatus.CLOSED)
        self.assertIsNotNone(closed.closed_at)

    def test_running_twice_changes_nothing(self):
        self.seed()
        before = self.counts()
        self.seed()
        self.assertEqual(self.counts(), before)

    def test_repairs_data_seeded_before_assignments_existed(self):
        self.seed()
        before = self.counts()
        # A queryset delete is fine here: these three tables are not soft-deleted.
        for model in (WorkOrderAssignment, WorkOrderHistory, ModerationRecord):
            model.objects.all().delete()
        self.seed()
        self.assertEqual(self.counts(), before)

    @override_settings(DEBUG=False)
    def test_refuses_to_run_outside_development(self):
        with self.assertRaises(CommandError):
            self.seed()
        self.assertEqual(Report.objects.count(), 0)