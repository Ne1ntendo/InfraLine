import base64

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import User, UserRole
from apps.catalog.models import Location, Tag
from apps.workorders.models import (
    WorkOrder, WorkOrderAssignment, WorkOrderHistory, WorkOrderStatus)

from .models import Report, ReportStatus, ReportTag

PASSWORD = 'Passw0rd!'
PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/'
    'iZk9HQAAAABJRU5ErkJggg==')
PDF = b'%PDF-1.7\n%test\n'
MEMORY = 'apps.files.storage.InMemoryStorage'


def upload(name, content=PNG):
    return SimpleUploadedFile(name, content)


def make_user(username, role=UserRole.REQUESTER):
    return User.objects.create_user(
        username, f'{username}@example.com', PASSWORD,
        full_name=username.title(), role=role)


def make_location_tree():
    """Returns (campus, block, floor, room)."""
    campus = Location.objects.create(name='Nguyen Van Cu')
    block = Location.objects.create(name='Block A', parent=campus)
    floor = Location.objects.create(name='Floor 3', parent=block)
    room = Location.objects.create(name='A.301', parent=floor)
    return campus, block, floor, room


def make_report(requester, location, *, title='Broken projector',
                description='It does not turn on.', tags=(), **fields):
    report = Report.objects.create(
        requester=requester, location=location, title=title,
        description=description, **fields)
    ReportTag.objects.bulk_create(
        [ReportTag(report=report, tag=Tag.objects.get(name=name)) for name in tags])
    return report


def make_forum_report(requester, location, admin, *, wo_status=WorkOrderStatus.ASSIGNED,
                      priority='Medium', technicians=(), **kwargs):
    """An approved report with an open work order, i.e. one that is on the forum."""
    report = make_report(
        requester, location, status=ReportStatus.APPROVED, priority=priority, **kwargs)
    work_order = WorkOrder.objects.create(
        report=report, assigned_by=admin, status=wo_status)
    WorkOrderHistory.objects.create(
        work_order=work_order, updated_by=admin, new_status=wo_status)
    WorkOrderAssignment.objects.bulk_create([
        WorkOrderAssignment(work_order=work_order, technician=t, assigned_by=admin)
        for t in technicians])
    return report