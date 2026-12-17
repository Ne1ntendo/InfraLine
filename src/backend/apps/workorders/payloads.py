"""Output shapes for the checklist (S08), work order detail (S09) and history (S05)."""
from rest_framework import serializers

from apps.files.thumbnails import with_thumbnail
from apps.reports.serializers import _iso, _technicians, location_payload

from .records import activity_payload, attachments_payload, closure_payload, person


def work_order_summary_payload(work_order):
    """Expects a queryset prepared by ``selectors.with_details``."""
    report = work_order.report
    tags = list(report.tags.all())
    technicians = _technicians(work_order)
    record = getattr(work_order, 'completion', None)
    started = work_order.started_entries
    return {
        'id': work_order.id,
        'reportId': report.id,
        'title': report.title,
        'status': work_order.status,
        'priority': report.priority,
        'location': location_payload(report.location),
        'tags': [tag.name for tag in tags],
        'tagIds': [tag.id for tag in tags],
        'requester': person(report.requester),
        'technicianIds': [t.id for t in technicians],
        'technicians': [person(t) for t in technicians],
        'assignedBy': person(work_order.assigned_by),
        'photoCount': work_order.photo_count,
        'createdAt': _iso(work_order.created_at),
        'startedAt': _iso(started[0].created_at) if started else None,
        'closedAt': _iso(work_order.closed_at),
        'resolved': record.is_resolved if record else None,
        'closedBy': person(record.closed_by) if record else None,
    }


def work_order_detail_payload(work_order):
    report = work_order.report
    data = work_order_summary_payload(work_order)
    data.update({
        'description': report.description,
        'notes': work_order.notes,
        'attachments': attachments_payload(report.attachments.all()),
        'closure': closure_payload(work_order),
        'activity': activity_payload(report, work_order),
    })
    return data


class WorkOrderSummarySerializer(serializers.BaseSerializer):
    def to_representation(self, work_order):
        return with_thumbnail(work_order_summary_payload(work_order), work_order)