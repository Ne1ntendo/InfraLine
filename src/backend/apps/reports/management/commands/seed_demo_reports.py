from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.catalog.models import Location, Tag
from apps.workorders.models import (
    CompletionRecord, WorkOrder, WorkOrderAssignment, WorkOrderHistory,
    WorkOrderStatus)
from apps.reports.models import (
    ModerationAction, ModerationRecord, Report, ReportStatus, ReportTag)

PASSWORD = 'Passw0rd!'
A, P, R, C = (ReportStatus.APPROVED, ReportStatus.PENDING,
              ReportStatus.REJECTED, ReportStatus.CLOSED)
AS, IP, CL = (WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.CLOSED)
NVC, LT = 'Nguyen Van Cu', 'Linh Trung'

# title, tags, location path, hours ago, status, work order status, priority, updated
DEMO = [
    ('Projector in room I.42 does not turn on', ['Electrical', 'IT / Network'],
     (NVC, 'Block I', 'Floor 4', 'I.42'), 2, A, IP, 'High', False),
    ('Leaking pipe under the sink in the 2nd floor restroom', ['Plumbing'],
     (NVC, 'Block B', 'Floor 2', 'Restroom B2'), 5, A, AS, 'Medium', True),
    ('Wi-Fi keeps dropping in the library reading area', ['IT / Network'],
     (LT, 'Library', 'Floor 3', 'Reading area'), 9, A, IP, 'Medium', False),
    ('Broken chair legs in lecture hall E.101', ['Furniture'],
     (LT, 'Block E', 'Floor 1', 'E.101'), 20, A, AS, 'Low', False),
    ('Air conditioner making loud noise in lab C.3', ['Mechanical', 'Electrical'],
     (NVC, 'Block C', 'Floor 3', 'C.31'), 28, A, IP, 'High', False),
    ('Elevator stops between floors in Block A', ['Mechanical'],
     (NVC, 'Block A', 'Floor 5', 'Elevator 1'), 40, A, IP, 'High', True),
    ('Flickering lights in the hallway of Block E', ['Electrical'],
     (LT, 'Block E', 'Floor 2'), 52, A, AS, 'Medium', False),
    ('Clogged drain in the canteen kitchen', ['Plumbing'],
     (LT, 'Canteen', 'Floor 1', 'Kitchen'), 75, A, AS, 'Low', False),
    # not on the forum
    ('Water heater in dorm bathroom fixed', ['Plumbing'],
     (LT, 'Dorm A', 'Floor 1', 'A.105'), 300, C, CL, 'Medium', False),
    ('Ceiling fan wobbling in room I.21', ['Electrical'],
     (NVC, 'Block I', 'Floor 2', 'I.21'), 1, P, None, None, False),
    ('Door lock broken in lab C.12', ['Other'],
     (NVC, 'Block C', 'Floor 1', 'C.12'), 3, R, None, None, False),
]


class Command(BaseCommand):
    help = ('DEV ONLY: demo users (password Passw0rd!) and demo reports for the forum. '
            'Run seed_catalog first. Safe to run repeatedly.')

    def find_location(self, path):
        node = None
        for name in path:
            node = Location.objects.filter(name=name, parent=node).first()
            if node is None:
                raise CommandError(f'Location {path} not found. Run seed_catalog first.')
        return node

    def user(self, username, role):
        return (User.objects.filter(username=username).first()
                or User.objects.create_user(
                    username, f'{username}@example.com', PASSWORD,
                    full_name=username.replace('_', ' ').title(), role=role))

    def ensure_work_order_records(self, work_order, admin, technicians):
        """Add history and assignments only where there are none at all."""
        if not work_order.history.exists():
            steps = [AS]
            if work_order.status in (IP, CL):
                steps.append(IP)
            if work_order.status == CL:
                steps.append(CL)
            previous = None
            for step in steps:
                WorkOrderHistory.objects.create(
                    work_order=work_order, updated_by=admin,
                    previous_status=previous, new_status=step)
                previous = step
        if not work_order.assignments.exists():
            WorkOrderAssignment.objects.bulk_create([
                WorkOrderAssignment(
                    work_order=work_order, technician=t, assigned_by=admin)
                for t in technicians])
        if work_order.status == CL:
            CompletionRecord.objects.get_or_create(
                work_order=work_order, defaults={
                    'closed_by': technicians[0], 'is_resolved': True,
                    'reason': 'Demo: the faulty part was replaced.'})

    def ensure_moderation_record(self, report, admin):
        if report.status == P or report.moderation_records.exists():
            return
        rejected = report.status == R
        ModerationRecord.objects.create(
            report=report, administrator=admin,
            action=ModerationAction.REJECTED if rejected else ModerationAction.APPROVED,
            reason='Demo: this was already reported.' if rejected else None)

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Refusing to create demo data while DEBUG is off.')
        admin = self.user('demo_admin', UserRole.ADMINISTRATOR)
        requesters = [self.user('demo_requester1', UserRole.REQUESTER),
                      self.user('demo_requester2', UserRole.REQUESTER)]
        technicians = [self.user('demo_technician', UserRole.TECHNICIAN),
                       self.user('demo_technician2', UserRole.TECHNICIAN)]

        created = 0
        for i, (title, tags, path, hours, status, wo_status, priority, updated) in enumerate(DEMO):
            report = Report.objects.filter(title=title, requester__in=requesters).first()
            if report is None:
                report = Report.objects.create(
                    requester=requesters[i % 2], location=self.find_location(path),
                    title=title, description=f'Demo report: {title}.', status=status,
                    priority=priority, is_updated=updated)
                ReportTag.objects.bulk_create(
                    [ReportTag(report=report, tag=Tag.objects.get(name=name))
                     for name in tags])
                created_at = timezone.now() - timedelta(hours=hours)
                Report.objects.filter(pk=report.pk).update(created_at=created_at)
                if wo_status:
                    WorkOrder.objects.create(
                        report=report, assigned_by=admin, status=wo_status,
                        closed_at=timezone.now() if wo_status == CL else None)
                created += 1

            # Also repairs demo data seeded before Phase 4.
            self.ensure_moderation_record(report, admin)
            work_order = WorkOrder.objects.filter(report=report).first()
            if work_order is not None:
                # every third work order gets both technicians
                assigned = technicians if i % 3 == 0 else [technicians[i % 2]]
                self.ensure_work_order_records(work_order, admin, assigned)
        self.stdout.write(self.style.SUCCESS(f'Created {created} demo reports.'))