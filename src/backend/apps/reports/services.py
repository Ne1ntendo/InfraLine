from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import UserRole
from apps.files.models import Attachment
from apps.files.services import attach_files, discard_files, store_files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_many
from apps.workorders.models import (
    OPEN_STATUSES, WorkOrder, WorkOrderAssignment, WorkOrderStatus)
from apps.workorders.services import (
    UNSET, clean_notes, clean_technicians, create_work_order, halt_work_order,
    record_priority_change, resume_work_order, set_assignments, status_before_halt)

from .exceptions import ReportHasPendingEdit, ReportNotEditable, ReportNotPending
from .models import (
    ModerationAction, ModerationRecord, Priority, Report, ReportRevision,
    ReportStatus, ReportTag, RevisionStatus)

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


def _sync_tags(report, tags):
    """Make the report's tags exactly ``tags``."""
    wanted = {tag.id for tag in tags}
    ReportTag.objects.filter(report=report).exclude(tag_id__in=wanted).delete()
    have = set(ReportTag.objects.filter(report=report).values_list('tag_id', flat=True))
    ReportTag.objects.bulk_create(
        [ReportTag(report=report, tag=tag) for tag in tags if tag.id not in have])


def set_report_tags(*, report, actor, tags):
    """Replace the tag set. After approval only administrators may do this directly;
    the author's changes go through an edit that needs re-approval (UC-02)."""
    ensure_tag_editor(report, actor)
    with transaction.atomic():
        locked = Report.objects.select_for_update().get(pk=report.pk)
        is_admin = actor.role == UserRole.ADMINISTRATOR
        if locked.status not in (ADMIN_EDITABLE if is_admin else AUTHOR_EDITABLE):
            if is_admin:
                raise ReportNotEditable()
            raise ReportNotEditable(
                'Tags can only be changed while the report is waiting for review.')
        if has_pending_edit(locked.pk):  # the edit carries its own tags
            raise ReportNotEditable(
                'Tags cannot be changed while an edit is waiting for review.')
        _sync_tags(locked, tags)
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


def approve_report(*, report_id, admin, priority=None, technicians=None, notes=UNSET):
    """...(keep your docstring; add: a report with a pending edit goes to approve_edit)"""
    if has_pending_edit(report_id):
        return approve_edit(
            report_id=report_id, admin=admin, priority=priority,
            technicians=technicians, notes=notes)
    priority = _clean_priority(priority)
    technicians = clean_technicians(technicians or [])
    notes = clean_notes(notes)
    with transaction.atomic():
        report = _lock_report(report_id)
        if report.status != ReportStatus.PENDING or _has_work_order(report):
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


def _clean_reason(reason):
    reason = (reason or '').strip()
    if not reason:
        raise ValidationError({'reason': ['Please enter a reason for rejection.']})
    if len(reason) > REASON_MAX:
        raise ValidationError(
            {'reason': [f'The reason is too long (max {REASON_MAX} characters).']})
    return reason


def _has_work_order(report):
    return WorkOrder.objects.filter(report=report).exists()


def reject_report(*, report_id, admin, reason):
    """Reject a pending report. The report is kept (status = rejected), never deleted.
    A report with a pending edit goes to ``reject_edit`` instead."""
    reason = _clean_reason(reason)
    if has_pending_edit(report_id):
        return reject_edit(report_id=report_id, admin=admin, reason=reason)
    with transaction.atomic():
        report = _lock_report(report_id)
        if report.status != ReportStatus.PENDING or _has_work_order(report):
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
    approved, the author and the assigned technicians are notified (A1-1) and the
    change is added to Activity."""
    priority = _clean_priority(priority)
    with transaction.atomic():
        # Work order first, like everywhere else, or two requests could deadlock.
        work_orders = WorkOrder.objects.filter(report_id=report_id, deleted_at__isnull=True)
        work_order = work_orders.select_for_update().first()
        report = _lock_report(report_id)
        if report.status not in ADMIN_EDITABLE:
            raise ReportNotEditable()
        if report.priority == priority:
            return report  # nothing changed, so nobody is notified
        previous, report.priority = report.priority, priority
        report.save(update_fields=['priority', 'updated_at'])
        work_order = work_order or work_orders.first()  # approved a moment ago
        if work_order is not None:
            record_priority_change(work_order, admin, previous, priority)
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

# ---------- editing an approved report (UC-02, BR-03) ----------

def has_pending_edit(report_id):
    return ReportRevision.objects.filter(
        report_id=report_id, status=RevisionStatus.PENDING).exists()


def _check_can_edit(report, actor):
    if report is None:
        raise NotFound('Report not found.')
    if report.requester_id != actor.id:
        raise PermissionDenied('Only the author can edit this report.')
    if report.status == ReportStatus.PENDING and has_pending_edit(report.pk):
        raise ReportHasPendingEdit()
    if report.status != ReportStatus.APPROVED:
        raise ReportNotEditable('Only approved reports can be edited.')


def _clean_removed(report, ids):
    ids = list(dict.fromkeys(ids))
    found = list(Attachment.objects.alive().filter(pk__in=ids, report=report))
    if len(found) != len(ids):
        raise ValidationError(
            {'removeAttachmentIds': ['One or more files do not belong to this report.']})
    return found


def _nothing_changed(report, title, description, location, tags, removed, files):
    current_tags = set(ReportTag.objects.filter(report=report).values_list(
        'tag_id', flat=True))
    return (not files and not removed and title == report.title
            and description == report.description and location.pk == report.location_id
            and {tag.id for tag in tags} == current_tags)


def submit_revision(*, report_id, actor, title, description, location, tags=(),
                    remove_attachment_ids=(), files=()):
    """UC-02. The author edits an approved report. In ONE transaction the edit is saved
    as a revision, the report goes back to pending, the work order is halted and the
    technicians are told. Files are uploaded first and removed again if saving fails."""
    files, tags = list(files), list(tags)
    report = Report.objects.alive().filter(pk=report_id).first()
    # Checked before uploading, so refused requests never reach Storage.
    _check_can_edit(report, actor)
    removed = _clean_removed(report, remove_attachment_ids)
    limit = settings.MAX_FILES_PER_REPORT
    if report.attachments.alive().count() - len(removed) + len(files) > limit:
        raise ValidationError({'files': [f'You can attach at most {limit} files.']})
    if _nothing_changed(report, title, description, location, tags, removed, files):
        raise ValidationError({'nonFieldErrors': ['Nothing was changed.']})

    stored = store_files(files, 'revisions')
    try:
        with transaction.atomic():
            # Lock order: work order, then report (same as close_work_order).
            work_order = (WorkOrder.objects.select_for_update()
                          .filter(report_id=report_id, deleted_at__isnull=True).first())
            report = _lock_report(report_id)
            _check_can_edit(report, actor)
            if work_order is None or work_order.status not in OPEN_STATUSES:
                raise ReportNotEditable()
            number = (ReportRevision.objects.filter(report=report)
                      .aggregate(n=Max('revision_number'))['n'] or 0) + 1
            revision = ReportRevision.objects.create(
                report=report, edited_by=actor, title=title, description=description,
                location=location, revision_number=number)
            revision.tags.set(tags)
            revision.removed_attachments.set(removed)
            attach_files(stored, actor, revision=revision)
            report.status = ReportStatus.PENDING
            report.save(update_fields=['status', 'updated_at'])
            halt_work_order(work_order=work_order, report=report, actor=actor)
    except Exception:
        discard_files(stored)
        raise
    return revision


def _lock_edit(report_id):
    """Work order, then report, then the pending revision (never the other way round).
    Anything out of place means somebody else already decided: 409."""
    work_order = (WorkOrder.objects.select_for_update()
                  .filter(report_id=report_id, deleted_at__isnull=True).first())
    report = _lock_report(report_id)
    revision = (ReportRevision.objects.select_for_update()
                .filter(report=report, status=RevisionStatus.PENDING).first())
    if (revision is None or report.status != ReportStatus.PENDING
            or work_order is None or work_order.status != WorkOrderStatus.HALTED):
        raise ReportNotPending()
    return work_order, report, revision


def _apply_revision(report, revision):
    """Copy the edit onto the report: fields, tags and files."""
    report.title = revision.title
    report.description = revision.description
    report.location_id = revision.location_id
    _sync_tags(report, list(revision.tags.all()))
    removed = list(revision.removed_attachments.values_list('pk', flat=True))
    Attachment.objects.filter(pk__in=removed, report=report).update(
        deleted_at=timezone.now())  # kept for the record (NFR-06), hidden from payloads
    # Both columns in one UPDATE, or the "exactly one owner" constraint would fail.
    revision.attachments.update(report=report, revision=None)


def approve_edit(*, report_id, admin, priority=None, technicians=None, notes=UNSET):
    """Approve a pending edit: the new content goes live, ``is_updated`` is set and the
    work order goes back to ``assigned``. Priority, technicians and notes are optional
    here; when sent they are applied like in S03."""
    if priority is not None:
        priority = _clean_priority(priority)
    if technicians is not None:
        technicians = clean_technicians(technicians)
    notes = clean_notes(notes)
    with transaction.atomic():
        work_order, report, revision = _lock_edit(report_id)
        _apply_revision(report, revision)
        report.status = ReportStatus.APPROVED
        report.is_updated = True
        previous_priority = report.priority
        if priority is not None:
            report.priority = priority
        report.save(update_fields=[
            'title', 'description', 'location', 'status', 'is_updated', 'priority',
            'updated_at'])
        revision.status = RevisionStatus.APPROVED
        revision.save(update_fields=['status'])
        ModerationRecord.objects.create(
            report=report, revision=revision, administrator=admin,
            action=ModerationAction.APPROVED)
        resume_work_order(
            work_order=work_order, report=report, actor=admin,
            status=WorkOrderStatus.ASSIGNED,
            content=f'The edit of "{report.title}" was approved. '
                    'The work order is back on your checklist.')
        if report.priority != previous_priority:
            record_priority_change(work_order, admin, previous_priority, report.priority)
        if technicians is not None or notes is not UNSET:
            if technicians is None:
                technicians = [a.technician for a in work_order.assignments.filter(
                    unassigned_at__isnull=True).select_related('technician')]
            set_assignments(
                work_order=work_order, admin=admin, technicians=technicians, notes=notes)
        notify(
            report.requester, type=NotificationType.REPORT_APPROVED,
            title='Your edit was approved',
            content=f'The changes to "{report.title}" are now on the forum.',
            report=report)
    return report


def reject_edit(*, report_id, admin, reason):
    """Reject a pending edit: the old content stays and the work order goes back to the
    status it had before it was halted."""
    reason = _clean_reason(reason)
    with transaction.atomic():
        work_order, report, revision = _lock_edit(report_id)
        revision.status = RevisionStatus.REJECTED
        revision.save(update_fields=['status'])
        report.status = ReportStatus.APPROVED
        report.save(update_fields=['status', 'updated_at'])
        ModerationRecord.objects.create(
            report=report, revision=revision, administrator=admin,
            action=ModerationAction.REJECTED, reason=reason)
        resume_work_order(
            work_order=work_order, report=report, actor=admin,
            status=status_before_halt(work_order),
            content=f'The edit of "{report.title}" was rejected. '
                    'The work order is back on your checklist.')
        notify(
            report.requester, type=NotificationType.REPORT_REJECTED,
            title='Your edit was rejected',
            content=f'Your edit of "{report.title}" was rejected, so the original stays '
                    f'on the forum. Reason: {reason}',
            report=report)
    return report