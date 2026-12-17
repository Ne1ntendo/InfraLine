from django.db.models import (
    Case, Count, Exists, IntegerField, OuterRef, Prefetch, Q, When)
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import UserRole
from apps.catalog.models import Location, Tag
from apps.workorders.models import OPEN_STATUSES, WorkOrderAssignment, WorkOrderStatus
from apps.files.models import Attachment
from .models import (
    Priority, Report, ReportRevision, ReportStatus, ReportTag, RevisionStatus)

LOCATION_CHAIN = 'location__parent__parent__parent'  # campus > block > floor > room

# A report is on the forum when it is approved and its work order is still open.
ON_FORUM = Q(
    status=ReportStatus.APPROVED,
    work_order__status__in=OPEN_STATUSES,
    work_order__deleted_at__isnull=True,
)


def active_assignments():
    """Current technicians of each report's work order, fetched in one query."""
    return Prefetch(
        'work_order__assignments',
        queryset=(WorkOrderAssignment.objects.filter(unassigned_at__isnull=True)
                  .select_related('technician').order_by('id')),
        to_attr='active_assignments')


def pending_revisions():
    """At most one per report; the payload only needs to know whether it exists."""
    return Prefetch(
        'revisions',
        queryset=ReportRevision.objects.filter(status=RevisionStatus.PENDING),
        to_attr='pending_revisions')


# Files removed by an approved edit stay in the database but are never shown or counted.
PHOTO_COUNT = Count(
    'attachments', filter=Q(attachments__deleted_at__isnull=True), distinct=True)


def with_details(queryset):
    return (queryset
            .select_related('requester', LOCATION_CHAIN, 'work_order')
            .prefetch_related('tags', active_assignments(), pending_revisions()))


def visible_to(user, queryset):
    """Administrators see everything; others see forum reports, closed reports
    (they are listed in history, UC-08) and their own."""
    if user.role == UserRole.ADMINISTRATOR:
        return queryset
    return queryset.filter(
        ON_FORUM | Q(status=ReportStatus.CLOSED) | Q(requester=user))

def visible_report(user, pk):
    """One report with everything the detail payload needs, or 404."""
    queryset = visible_to(
        user, with_details(Report.objects.alive()).prefetch_related(Prefetch('attachments', queryset=Attachment.objects.alive())))
    report = queryset.filter(pk=pk).first()
    if report is None:  # 404, not 403: never reveal that a hidden report exists
        raise NotFound('Report not found.')
    return report


# ---------- moderation queue (S06) ----------

def moderation_queue(params):
    """Reports waiting for an administrator, oldest first unless sort=newest."""
    sort = _choice(params, 'sort', ('oldest', 'newest'), 'oldest')
    queryset = with_details(
        Report.objects.alive().filter(status=ReportStatus.PENDING)
    ).annotate(photo_count=PHOTO_COUNT)
    if sort == 'newest':
        return queryset.order_by('-created_at', '-id')
    return queryset.order_by('created_at', 'id')

# ---------- forum ----------

SCOPES = ('all', 'mine', 'assigned')
SORTS = ('newest', 'oldest', 'priority')
WORK_ORDER_FILTERS = (WorkOrderStatus.ASSIGNED.value, WorkOrderStatus.IN_PROGRESS.value)
REPORT_FILTERS = (ReportStatus.PENDING.value, ReportStatus.REJECTED.value)


def forum_queryset():
    return Report.objects.alive().filter(ON_FORUM)


def mine_queryset(user):
    """The requester's own reports that are still in play (not closed/archived)."""
    return (Report.objects.alive().filter(requester=user)
            .exclude(status__in=(ReportStatus.CLOSED, ReportStatus.ARCHIVED)))


def _choice(params, name, allowed, default):
    value = params.get(name) or default
    if value not in allowed:
        raise ValidationError({name: ['Must be one of: ' + ', '.join(allowed) + '.']})
    return value


def parse_filters(params):
    """Validate the query string once, so every forum endpoint behaves the same."""
    status = params.get('status') or None
    if status is not None and status not in (*WORK_ORDER_FILTERS, *REPORT_FILTERS):
        raise ValidationError({'status': [
            'Must be one of: ' + ', '.join((*WORK_ORDER_FILTERS, *REPORT_FILTERS)) + '.']})
    campus = params.get('campus') or None
    if campus is not None and not (campus.isascii() and campus.isdigit()):
        raise ValidationError({'campus': ['Must be a location id.']})
    return {
        'scope': _choice(params, 'scope', SCOPES, 'all'),
        'sort': _choice(params, 'sort', SORTS, 'newest'),
        'status': status,
        'category': params.get('category') or None,  # a tag name, e.g. "IT / Network"
        'campus': int(campus) if campus else None,
        'search': (params.get('search') or '').strip()[:100],
    }


def assigned_queryset(user):
    """Forum reports whose work order is assigned to this technician right now."""
    return forum_queryset().filter(Exists(WorkOrderAssignment.objects.filter(
        work_order__report=OuterRef('pk'), technician=user, unassigned_at__isnull=True)))


def apply_scope(user, scope):
    if scope == 'mine':
        return mine_queryset(user)
    if scope == 'assigned':
        return assigned_queryset(user)
    return forum_queryset()


def apply_filters(queryset, f, skip=()):
    if f['status'] and 'status' not in skip:
        if f['status'] in WORK_ORDER_FILTERS:
            queryset = queryset.filter(work_order__status=f['status'])
        else:
            queryset = queryset.filter(status=f['status'])
    if f['category'] and 'category' not in skip:
        queryset = queryset.filter(report_tags__tag__name=f['category'])
    if f['campus'] and 'campus' not in skip:
        c = f['campus']  # the tree is at most 4 levels deep, so 4 cases cover it
        queryset = queryset.filter(
            Q(location=c) | Q(location__parent=c) | Q(location__parent__parent=c)
            | Q(location__parent__parent__parent=c))
    if f['search'] and 'search' not in skip:
        for term in f['search'].split()[:5]:
            queryset = queryset.filter(
                Q(title__icontains=term) | Q(description__icontains=term)
                | Q(location__name__icontains=term))
    return queryset


def apply_sort(queryset, sort):
    if sort == 'oldest':
        return queryset.order_by('created_at', 'id')
    if sort == 'priority':  # High first, reports without a priority last
        rank = Case(
            When(priority=Priority.HIGH, then=3),
            When(priority=Priority.MEDIUM, then=2),
            When(priority=Priority.LOW, then=1),
            default=0, output_field=IntegerField())
        return queryset.annotate(priority_rank=rank).order_by(
            '-priority_rank', '-created_at', '-id')
    return queryset.order_by('-created_at', '-id')


def forum_list(user, params):
    f = parse_filters(params)
    queryset = apply_filters(apply_scope(user, f['scope']), f)
    queryset = with_details(queryset).annotate(
        photo_count=PHOTO_COUNT)
    return apply_sort(queryset, f['sort'])


def forum_counts(user, params):
    """Facet counts. Status and category are ignored so each facet shows its own total."""
    f = parse_filters(params)
    base = apply_filters(apply_scope(user, f['scope']), f, skip=('status', 'category'))
    totals = base.aggregate(
        total=Count('id'),
        assigned=Count('id', filter=Q(work_order__status=WorkOrderStatus.ASSIGNED)),
        in_progress=Count('id', filter=Q(work_order__status=WorkOrderStatus.IN_PROGRESS)),
        pending=Count('id', filter=Q(status=ReportStatus.PENDING)),
        rejected=Count('id', filter=Q(status=ReportStatus.REJECTED)),
    )
    rows = (ReportTag.objects.filter(report__in=base.values('pk'))
            .order_by().values('tag__name').annotate(n=Count('id')))
    by_name = {row['tag__name']: row['n'] for row in rows}
    return {
        'total': totals.pop('total'),
        'byStatus': totals,
        'byCategory': {tag.name: by_name.get(tag.name, 0) for tag in Tag.objects.all()},
    }


def forum_campuses(user, params):
    """Campuses that have reports in this scope, for the campus filter (S01)."""
    f = parse_filters(params)
    base = apply_filters(apply_scope(user, f['scope']), f, skip=('campus',))
    rows = (base.order_by()
            .values('location_id', 'location__parent_id', 'location__parent__parent_id',
                    'location__parent__parent__parent_id')
            .annotate(n=Count('id')))
    counts = {}
    for row in rows:
        campus_id = (row['location__parent__parent__parent_id']
                     or row['location__parent__parent_id']
                     or row['location__parent_id']
                     or row['location_id'])
        counts[campus_id] = counts.get(campus_id, 0) + row['n']
    names = dict(Location.objects.filter(pk__in=list(counts)).values_list('pk', 'name'))
    return sorted(
        ({'id': pk, 'name': names[pk], 'count': n} for pk, n in counts.items()),
        key=lambda item: item['name'])