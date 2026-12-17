"""Read side of work orders: checklist (UC-05) and history (UC-08)."""
from datetime import timedelta

from django.db.models import (
    Case, Count, Exists, IntegerField, OuterRef, Prefetch, Q, When)
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import UserRole
from apps.reports.models import Priority
from apps.files.models import Attachment

from .models import (
    OPEN_STATUSES, WorkOrder, WorkOrderAssignment, WorkOrderHistory,
    WorkOrderStatus)


def with_details(queryset):
    """Everything the payloads need, in a fixed number of queries."""
    return (queryset
            .select_related(
                'report__requester', 'report__location__parent__parent__parent',
                'assigned_by', 'completion__closed_by')
            .prefetch_related(
                'report__tags',
                Prefetch(
                    'assignments',
                    queryset=(WorkOrderAssignment.objects
                              .filter(unassigned_at__isnull=True)
                              .select_related('technician').order_by('id')),
                    to_attr='active_assignments'),
                Prefetch(
                    'history',
                    queryset=WorkOrderHistory.objects.filter(
                        new_status=WorkOrderStatus.IN_PROGRESS).exclude(
                        previous_status=WorkOrderStatus.IN_PROGRESS),  # a priority change
                    to_attr='started_entries'))
                        .annotate(photo_count=Count(
                'report__attachments',
                filter=Q(report__attachments__deleted_at__isnull=True),
                distinct=True)))


def _live():
    return WorkOrder.objects.alive().filter(report__deleted_at__isnull=True)


def _assigned_to(user_id):
    """Exists() instead of a join, so a work order is never listed twice."""
    return Exists(WorkOrderAssignment.objects.filter(
        work_order=OuterRef('pk'), technician_id=user_id, unassigned_at__isnull=True))


def readable_work_order(user, pk):
    """Administrators read everything. Technicians read the work orders they are
    assigned to, plus any closed one (history). Anything else is a 404."""
    queryset = with_details(_live()).queryset = with_details(_live()).prefetch_related(
        Prefetch('report__attachments', queryset=Attachment.objects.alive()),
        'attachments')
    if user.role != UserRole.ADMINISTRATOR:
        queryset = queryset.filter(
            Q(status=WorkOrderStatus.CLOSED) | Q(_assigned_to(user.pk)))
    work_order = queryset.filter(pk=pk).first()
    if work_order is None:
        raise NotFound('Work order not found.')
    return work_order


# ---------- query string ----------

def _choice(params, name, allowed, default=None):
    value = params.get(name) or default
    if value is not None and value not in allowed:
        raise ValidationError({name: ['Must be one of: ' + ', '.join(allowed) + '.']})
    return value


def _number(params, name, maximum=10 ** 12):
    value = params.get(name)
    if not value:
        return None
    if not (value.isascii() and value.isdigit() and 0 < int(value) <= maximum):
        raise ValidationError({name: ['Must be a positive number.']})
    return int(value)


def _search_query(term, *fields):
    """Match any of ``fields``, or the work order ID written as 12, #12 or WO-12."""
    query = Q()
    for field in fields:
        query |= Q(**{f'{field}__icontains': term})
    number = term.upper().removeprefix('WO-').removeprefix('#')
    if number.isascii() and number.isdigit() and len(number) < 13:
        query |= Q(pk=int(number))
    return query


# ---------- checklist (S08) ----------

def checklist(user, params):
    """Open work orders only. Halted ones are hidden while an edit is reviewed."""
    status = _choice(params, 'status', tuple(s.value for s in OPEN_STATUSES))
    priority = _choice(params, 'priority', tuple(Priority.values))
    sort = _choice(params, 'sort', ('priority', 'newest', 'oldest'), 'priority')
    search = (params.get('search') or '').strip()[:100]

    queryset = _live().filter(status__in=OPEN_STATUSES)
    if user.role != UserRole.ADMINISTRATOR:
        queryset = queryset.filter(_assigned_to(user.pk))  # "technician" is ignored
    else:
        technician = _number(params, 'technician')
        if technician:
            queryset = queryset.filter(_assigned_to(technician))
    if status:
        queryset = queryset.filter(status=status)
    if priority:
        queryset = queryset.filter(report__priority=priority)
    if search:
        queryset = queryset.filter(
            _search_query(search, 'report__title', 'report__location__name'))

    queryset = with_details(queryset)
    if sort == 'newest':
        return queryset.order_by('-created_at', '-id')
    if sort == 'oldest':
        return queryset.order_by('created_at', 'id')
    rank = Case(
        When(report__priority=Priority.HIGH, then=3),
        When(report__priority=Priority.MEDIUM, then=2),
        When(report__priority=Priority.LOW, then=1),
        default=0, output_field=IntegerField())
    return queryset.annotate(rank=rank).order_by('-rank', '-created_at', '-id')


# ---------- history (S05) ----------

def _history_base(params):
    """Closed work orders with every filter except ``resolved``."""
    queryset = _live().filter(status=WorkOrderStatus.CLOSED)
    campus = _number(params, 'campus')
    if campus:  # the location tree is at most 4 levels deep
        queryset = queryset.filter(
            Q(report__location=campus)
            | Q(report__location__parent=campus)
            | Q(report__location__parent__parent=campus)
            | Q(report__location__parent__parent__parent=campus))
    category = params.get('category')
    if category:  # a tag name
        queryset = queryset.filter(report__report_tags__tag__name=category)
    days = _number(params, 'days', maximum=3650)
    if days:
        queryset = queryset.filter(closed_at__gte=timezone.now() - timedelta(days=days))
    search = (params.get('search') or '').strip()[:100]
    if search:
        queryset = queryset.filter(_search_query(search, 'report__title'))
    return queryset


def history(params):
    resolved = _choice(params, 'resolved', ('true', 'false'))
    sort = _choice(params, 'sort', ('newest', 'oldest'), 'newest')
    queryset = _history_base(params)
    if resolved:
        queryset = queryset.filter(completion__is_resolved=resolved == 'true')
    queryset = with_details(queryset)
    if sort == 'oldest':
        return queryset.order_by('closed_at', 'id')
    return queryset.order_by('-closed_at', '-id')


def history_counts(params):
    """Totals for the All / Resolved / Not resolved tabs."""
    return _history_base(params).aggregate(
        all=Count('id'),
        resolved=Count('id', filter=Q(completion__is_resolved=True)),
        notResolved=Count('id', filter=Q(completion__is_resolved=False)))