"""Work order creation and technician assignment (UC-04, BR-04).

Both functions write several tables, so call them inside ``transaction.atomic()``
(``set_assignments`` opens its own, ``create_work_order`` relies on the caller's).
"""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import AccountStatus, UserRole
from apps.notifications.models import NotificationType
from apps.notifications.services import notify_many

from .exceptions import WorkOrderNotReassignable
from .models import (
    WorkOrder, WorkOrderAssignment, WorkOrderHistory, WorkOrderStatus)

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