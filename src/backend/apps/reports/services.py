from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import UserRole
from apps.files.services import attach_files, discard_files, store_files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_many
from apps.workorders.models import WorkOrderAssignment
from apps.workorders.services import (
    UNSET, clean_notes, clean_technicians, create_work_order)

from .exceptions import ReportNotEditable, ReportNotPending
from .models import (
    ModerationAction, ModerationRecord, Priority, Report, ReportStatus, ReportTag)


def create_report(*, requester, title, description, location, tags=(), files=()):
    """UC-01. Files are uploaded first, then everything is saved in ONE transaction.
    If saving fails, the uploads are removed again."""
    stored = store_files(files, 'reports')  # validates, checks the 800 MB quota
    try:
        with transaction.atomic():
            report = Report.objects.create(
                requester=requester, location=location, title=title,
                description=description, status=ReportStatus.PENDING)
            ReportTag.objects.bulk_create(
                [ReportTag(report=report, tag=tag) for tag in tags])
            attach_files(stored, requester, report=report)
    except Exception:
        discard_files(stored)
        raise
    return report


# ---------- tags (FR-05) ----------

AUTHOR_EDITABLE = (ReportStatus.PENDING,)
ADMIN_EDITABLE = (ReportStatus.PENDING, ReportStatus.APPROVED)


def ensure_tag_editor(report, actor):
    if actor.role != UserRole.ADMINISTRATOR and report.requester_id != actor.id:
        raise PermissionDenied('Only the author or an administrator can change tags.')


def set_report_tags(*, report, actor, tags):
    """Replace the tag set. After approval only administrators may do this directly;
    the author's changes go through an edit that needs re-approval (Phase 6)."""
    ensure_tag_editor(report, actor)
    with transaction.atomic():
        locked = Report.objects.select_for_update().get(pk=report.pk)
        is_admin = actor.role == UserRole.ADMINISTRATOR
        if locked.status not in (ADMIN_EDITABLE if is_admin else AUTHOR_EDITABLE):
            if is_admin:
                raise ReportNotEditable()
            raise ReportNotEditable(
                'Tags can only be changed while the report is waiting for review.')
        wanted = {tag.id for tag in tags}
        ReportTag.objects.filter(report=locked).exclude(tag_id__in=wanted).delete()
        have = set(ReportTag.objects.filter(report=locked).values_list('tag_id', flat=True))
        ReportTag.objects.bulk_create(
            [ReportTag(report=locked, tag=tag) for tag in tags if tag.id not in have])
        locked.save(update_fields=['updated_at'])
    return locked

# ---------- moderation (UC-03, FR-06, FR-07, BR-04, BR-05) ----------

REASON_MAX = 500


def _clean_priority(priority):
    if priority not in Priority.values:
        raise ValidationError({'priority': ['Please set a priority.']})
    return priority


def _lock_report(report_id):
    locked = Report.objects.select_for_update().filter(
        pk=report_id, deleted_at__isnull=True).first()
    if locked is None:
        raise NotFound('Report not found.')
    return locked


def approve_report(*, report_id, admin, priority, technicians, notes=UNSET):
    """Approve a pending report: put it on the forum and create its work order.

    Everything happens in ONE transaction. The report row is locked first, so when two
    administrators click at once the second one finds the report no longer pending and
    gets a 409 instead of creating a second work order.
    """
    priority = _clean_priority(priority)
    technicians = clean_technicians(technicians)
    notes = clean_notes(notes)
    with transaction.atomic():
        report = _lock_report(report_id)
        if report.status != ReportStatus.PENDING:
            raise ReportNotPending()
        report.status = ReportStatus.APPROVED
        report.priority = priority
        report.save(update_fields=['status', 'priority', 'updated_at'])
        ModerationRecord.objects.create(
            report=report, administrator=admin, action=ModerationAction.APPROVED)
        create_work_order(
            report=report, admin=admin, technicians=technicians, notes=notes)
        notify(
            report.requester, type=NotificationType.REPORT_APPROVED,
            title='Your report was approved',
            content=f'"{report.title}" is now on the forum.', report=report)
    return report


def reject_report(*, report_id, admin, reason):
    """Reject a pending report. The report is kept (status = rejected), never deleted."""
    reason = (reason or '').strip()
    if not reason:
        raise ValidationError({'reason': ['Please enter a reason for rejection.']})
    if len(reason) > REASON_MAX:
        raise ValidationError(
            {'reason': [f'The reason is too long (max {REASON_MAX} characters).']})
    with transaction.atomic():
        report = _lock_report(report_id)
        if report.status != ReportStatus.PENDING:
            raise ReportNotPending()
        report.status = ReportStatus.REJECTED
        report.save(update_fields=['status', 'updated_at'])
        ModerationRecord.objects.create(
            report=report, administrator=admin, action=ModerationAction.REJECTED,
            reason=reason)
        notify(
            report.requester, type=NotificationType.REPORT_REJECTED,
            title='Your report was rejected',
            content=f'"{report.title}" was rejected. Reason: {reason}', report=report)
    return report


def set_priority(*, report_id, admin, priority):
    """UC-06. Allowed on pending and approved reports. When the report is already
    approved, the author and the assigned technicians are notified (A1-1)."""
    priority = _clean_priority(priority)
    with transaction.atomic():
        report = _lock_report(report_id)
        if report.status not in ADMIN_EDITABLE:
            raise ReportNotEditable()
        if report.priority == priority:
            return report  # nothing changed, so nobody is notified
        report.priority = priority
        report.save(update_fields=['priority', 'updated_at'])
        if report.status == ReportStatus.APPROVED:
            technicians = [
                a.technician for a in WorkOrderAssignment.objects.filter(
                    work_order__report=report, unassigned_at__isnull=True)
                .select_related('technician')]
            notify_many(
                [report.requester, *technicians],
                type=NotificationType.PRIORITY_UPDATED,
                title='Priority updated',
                content=f'The priority of "{report.title}" is now {priority}.',
                report=report)
    return report