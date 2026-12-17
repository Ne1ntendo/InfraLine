"""Work order creation and technician assignment (UC-04, BR-04).

Both functions write several tables, so call them inside ``transaction.atomic()``
(``set_assignments`` opens its own, ``create_work_order`` relies on the caller's).
"""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import AccountStatus, UserRole
from apps.files.services import attach_files, discard_files, store_files
from apps.notifications.models import NotificationType
from apps.notifications.services import notify_many
from apps.reports.models import Report, ReportStatus
from apps.chat.services import close_conversations

from .exceptions import (
    InvalidStatusChange, WorkOrderNotOpen, WorkOrderNotReassignable)
from .emails import queue_closure_email
from .models import (
    OPEN_STATUSES, CompletionRecord, WorkOrder, WorkOrderAssignment,
    WorkOrderHistory, WorkOrderStatus)
from .records import priority_note

NOTES_MAX = 500
REASSIGNABLE = (WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS)
UNSET = object()  # "notes were not sent", different from "notes were sent empty"


def clean_technicians(technicians):
    """Drop duplicates and enforce BR-04 rules: at least one, and every one an
    active technician. Raises the error shape the S07 pop-up expects."""
    unique = list({t.pk: t for t in technicians}.values())
    if not unique:
        raise ValidationError({'technicianIds': ['Please select at least one technician.']})
    for user in unique:
        if user.role != UserRole.TECHNICIAN or user.status != AccountStatus.ACTIVE:
            raise ValidationError({'technicianIds': ['Only active technicians can be assigned.']})
    return unique


def clean_notes(notes):
    if notes is UNSET:
        return UNSET
    notes = (notes or '').strip()
    if len(notes) > NOTES_MAX:
        raise ValidationError({'notes': [f'Notes are too long (max {NOTES_MAX} characters).']})
    return notes or None


def _notify_assigned(technicians, work_order, report):
    notify_many(
        technicians, type=NotificationType.TECHNICIAN_ASSIGNED,
        title='New work order assigned',
        content=f'You have been assigned to "{report.title}".',
        report=report, work_order=work_order)


def _notify_unassigned(technicians, work_order, report):
    notify_many(
        technicians, type=NotificationType.TECHNICIAN_UNASSIGNED,
        title='Removed from a work order',
        content=f'You are no longer assigned to "{report.title}".',
        report=report, work_order=work_order)


def create_work_order(*, report, admin, technicians, notes=None):
    """Create the work order of an approved report, with its first history entry,
    its assignments and the technicians' notifications. Caller opens the transaction."""
    technicians = clean_technicians(technicians)
    notes = clean_notes(notes)
    work_order = WorkOrder.objects.create(
        report=report, assigned_by=admin, status=WorkOrderStatus.ASSIGNED,
        notes=None if notes is UNSET else notes)
    WorkOrderHistory.objects.create(
        work_order=work_order, updated_by=admin, previous_status=None,
        new_status=WorkOrderStatus.ASSIGNED)
    WorkOrderAssignment.objects.bulk_create([
        WorkOrderAssignment(work_order=work_order, technician=t, assigned_by=admin)
        for t in technicians])
    _notify_assigned(technicians, work_order, report)
    return work_order


def set_assignments(*, work_order, admin, technicians, notes=UNSET):
    """Replace the technician list (S03 "Reassign technician(s)").

    Technicians that stay are untouched. New ones get an assignment and a notification;
    removed ones keep their row with ``unassigned_at`` set and get a notification.
    ``notes`` replaces the administrator's notes only when it is passed.
    """
    technicians = clean_technicians(technicians)
    notes = clean_notes(notes)
    with transaction.atomic():
        locked = (WorkOrder.objects.select_for_update()
                  .filter(pk=work_order.pk, deleted_at__isnull=True).first())
        if locked is None:
            raise NotFound('Work order not found.')
        if locked.status not in REASSIGNABLE:
            raise WorkOrderNotReassignable()

        wanted = {t.pk: t for t in technicians}
        active = list(locked.assignments.filter(unassigned_at__isnull=True)
                      .select_related('technician'))
        active_ids = {a.technician_id for a in active}
        removed = [a for a in active if a.technician_id not in wanted]
        added = [t for pk, t in wanted.items() if pk not in active_ids]

        if removed:
            WorkOrderAssignment.objects.filter(
                pk__in=[a.pk for a in removed]).update(unassigned_at=timezone.now())
        WorkOrderAssignment.objects.bulk_create([
            WorkOrderAssignment(work_order=locked, technician=t, assigned_by=admin)
            for t in added])
        if notes is not UNSET:
            locked.notes = notes
            locked.save(update_fields=['notes', 'updated_at'])

        report = locked.report
        _notify_assigned(added, locked, report)
        _notify_unassigned([a.technician for a in removed], locked, report)
    return locked

# ---------- progress and closing (UC-05, UC-07, BR-06, BR-07) ----------

REASON_MAX = 500
NO_EVIDENCE = 'Please attach at least one file as proof of the fix.'


def _check_can_change(work_order, actor):
    """BR-06: administrators and the currently assigned technicians only.

    404 for a work order the actor may not see, 409 when it is no longer open.
    Closed work orders are visible to everyone in history, so they give 409.
    """
    if work_order is None:
        raise NotFound('Work order not found.')
    if (work_order.status != WorkOrderStatus.CLOSED
            and actor.role != UserRole.ADMINISTRATOR
            and not work_order.assignments.filter(
                technician=actor, unassigned_at__isnull=True).exists()):
        raise NotFound('Work order not found.')
    if work_order.status not in OPEN_STATUSES:
        raise WorkOrderNotOpen()


def _lock_for_change(work_order_id, actor):
    work_order = (WorkOrder.objects.alive().select_for_update()
                  .filter(pk=work_order_id).first())
    _check_can_change(work_order, actor)
    return work_order


def _change_status(work_order, actor, new_status, **fields):
    previous = work_order.status
    work_order.status = new_status
    for name, value in fields.items():
        setattr(work_order, name, value)
    work_order.save(update_fields=['status', 'updated_at', *fields])
    WorkOrderHistory.objects.create(
        work_order=work_order, updated_by=actor,
        previous_status=previous, new_status=new_status)


def record_priority_change(work_order, actor, previous, new):
    """Add a priority change to the history, for Activity (PA3 §6.2.2, row 9). Such a row
    keeps the same status on both sides, so it is never mistaken for a status change."""
    WorkOrderHistory.objects.create(
        work_order=work_order, updated_by=actor,
        previous_status=work_order.status, new_status=work_order.status,
        notes=priority_note(previous, new))


def update_status(*, work_order_id, actor, status):
    """Move forward from assigned to in progress. Saving the same status does nothing."""
    with transaction.atomic():
        work_order = _lock_for_change(work_order_id, actor)
        if work_order.status != status:
            if (work_order.status, status) != (
                    WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS):
                raise InvalidStatusChange()
            _change_status(work_order, actor, status)
    return work_order


def close_work_order(*, work_order_id, actor, reason, resolved, files=()):
    """UC-07. Closes the work order and its report; both are kept (NFR-06)."""
    reason = (reason or '').strip()
    if not reason:
        raise ValidationError({'reason': ['Please enter a reason.']})
    if len(reason) > REASON_MAX:
        raise ValidationError(
            {'reason': [f'The reason is too long (max {REASON_MAX} characters).']})
    files = list(files)
    if resolved and not files:
        raise ValidationError({'files': [NO_EVIDENCE]})

    # Checked before uploading so refused requests never reach Storage,
    # and checked again under the lock because things may change meanwhile.
    _check_can_change(
        WorkOrder.objects.alive().filter(pk=work_order_id).first(), actor)
    stored = store_files(files, 'evidence')
    try:
        with transaction.atomic():
            # Lock order: work order, then report (same as set_assignments),
            # otherwise the two can deadlock on PostgreSQL.
            work_order = _lock_for_change(work_order_id, actor)
            report = Report.objects.select_for_update().get(pk=work_order.report_id)
            if report.status != ReportStatus.APPROVED:
                raise WorkOrderNotOpen()
            _change_status(
                work_order, actor, WorkOrderStatus.CLOSED, closed_at=timezone.now())
            report.status = ReportStatus.CLOSED
            report.save(update_fields=['status', 'updated_at'])
            close_conversations(report.pk)  # Phase 8: the chat becomes read-only
            CompletionRecord.objects.create(
                work_order=work_order, closed_by=actor, reason=reason,
                is_resolved=resolved)
            attach_files(stored, actor, work_order=work_order)
            # Phase 7: send the closure email here with transaction.on_commit().
            queue_closure_email(
                work_order=work_order, report=report, reason=reason,
                resolved=resolved, uploads=files, stored=stored)
    except Exception:
        discard_files(stored)
        raise
    return work_order

# ---------- halting for an edit (UC-02, BR-03) ----------

def _active_technicians(work_order):
    return [a.technician for a in work_order.assignments.filter(
        unassigned_at__isnull=True).select_related('technician')]


def halt_work_order(*, work_order, report, actor):
    """The author edited an approved report: put the work order on hold and tell the
    technicians. Caller holds the work order lock inside ``transaction.atomic()``.
    The history row keeps the status it had, so a rejection can bring it back."""
    if work_order.status not in OPEN_STATUSES:
        raise WorkOrderNotOpen()
    _change_status(work_order, actor, WorkOrderStatus.HALTED)
    notify_many(
        _active_technicians(work_order), type=NotificationType.WORK_ORDER_HALTED,
        title='Work order on hold',
        content=f'The author edited "{report.title}". The work order is on hold '
                'until an administrator reviews the edit.',
        report=report, work_order=work_order)


def status_before_halt(work_order):
    """The open status the work order had when it was last halted."""
    entry = (work_order.history.filter(new_status=WorkOrderStatus.HALTED)
             .exclude(previous_status=WorkOrderStatus.HALTED)  # a priority change
             .first())
    if entry is not None and entry.previous_status in OPEN_STATUSES:
        return entry.previous_status
    return WorkOrderStatus.ASSIGNED


def resume_work_order(*, work_order, report, actor, status, content):
    """Bring a halted work order back (edit approved -> assigned, edit rejected -> the
    status it had). Caller holds the work order lock inside ``transaction.atomic()``."""
    if work_order.status != WorkOrderStatus.HALTED:
        raise WorkOrderNotOpen()
    _change_status(work_order, actor, status)
    notify_many(
        _active_technicians(work_order), type=NotificationType.WORK_ORDER_RESTORED,
        title='Work order back on your checklist', content=content,
        report=report, work_order=work_order)