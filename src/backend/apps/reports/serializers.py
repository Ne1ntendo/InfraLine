from rest_framework import serializers

from apps.catalog.models import LEVEL_NAMES, Location, Tag
from apps.files.services import signed_download_urls

from apps.workorders.serializers import AssignmentSerializer

from .models import ModerationAction, Priority, ReportStatus


# ---------- input ----------

def resolve_tags(ids):
    ids = list(dict.fromkeys(ids))  # drop duplicates, keep order
    tags = list(Tag.objects.filter(pk__in=ids))
    if len(tags) != len(ids):
        raise serializers.ValidationError('One or more tags do not exist.')
    return tags


class ReportCreateSerializer(serializers.Serializer):
    title = serializers.CharField(
        max_length=255,
        error_messages={
            'required': 'Please enter a title.',
            'blank': 'Please enter a title.',
            'null': 'Please enter a title.',
            'max_length': 'The title is too long (max 255 characters).',
        })
    description = serializers.CharField(
        max_length=2000,
        error_messages={
            'required': 'Please enter a description.',
            'blank': 'Please enter a description.',
            'null': 'Please enter a description.',
            'max_length': 'The description is too long (max 2,000 characters).',
        })
    locationId = serializers.IntegerField(
        source='location',
        error_messages={
            'required': 'Please select a location.',
            'null': 'Please select a location.',
            'invalid': 'Please select a location.',
        })
    tagIds = serializers.ListField(
        child=serializers.IntegerField(min_value=1), source='tags', required=False)

    def validate_locationId(self, value):
        location = Location.objects.filter(pk=value).first()
        if location is None or not location.is_selectable():
            raise serializers.ValidationError('Please select a location.')
        return location

    def validate_tagIds(self, value):
        return resolve_tags(value)


class TagUpdateSerializer(serializers.Serializer):
    tagIds = serializers.ListField(
        child=serializers.IntegerField(min_value=1), source='tags', allow_empty=True)

    def validate_tagIds(self, value):
        return resolve_tags(value)

# ---------- moderation input (S06, S03) ----------

class ApproveSerializer(AssignmentSerializer):
    """Everything S06 collects before "Approve & send work order"."""
    priority = serializers.ChoiceField(
        choices=Priority.values,
        error_messages={
            'required': 'Please set a priority.',
            'null': 'Please set a priority.',
            'invalid_choice': 'Priority must be Low, Medium or High.',
        })


class PrioritySerializer(serializers.Serializer):
    priority = serializers.ChoiceField(
        choices=Priority.values,
        error_messages={
            'required': 'Please set a priority.',
            'null': 'Please set a priority.',
            'invalid_choice': 'Priority must be Low, Medium or High.',
        })


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=500,
        error_messages={
            'required': 'Please enter a reason for rejection.',
            'blank': 'Please enter a reason for rejection.',
            'null': 'Please enter a reason for rejection.',
            'max_length': 'The reason is too long (max 500 characters).',
        })

# ---------- output (shaped like MOCK_REPORTS in the frontend) ----------

def _iso(value):
    return value.isoformat() if value else None


def location_payload(location):
    chain = [*location.ancestors(), location]  # no queries when select_related is used
    payload = {level: None for level in LEVEL_NAMES}
    for level, node in zip(LEVEL_NAMES, chain):
        payload[level] = node.name
    payload.update({
        'id': location.id,
        'campusId': chain[0].id,
        'path': ' › '.join(node.name for node in chain),
    })
    return payload


def _live_work_order(report):
    work_order = getattr(report, 'work_order', None)
    if work_order is None or work_order.deleted_at is not None:
        return None
    return work_order


def _technicians(work_order):
    """Currently assigned technicians. Uses the selector's prefetch when present."""
    if work_order is None:
        return []
    assignments = getattr(work_order, 'active_assignments', None)
    if assignments is None:
        assignments = (work_order.assignments.filter(unassigned_at__isnull=True)
                       .select_related('technician').order_by('id'))
    return [a.technician for a in assignments]


def _rejection_reason(report):
    if report.status != ReportStatus.REJECTED:
        return None
    record = report.moderation_records.filter(action=ModerationAction.REJECTED).first()
    return record.reason if record else None


def summary_payload(report):
    work_order = _live_work_order(report)
    technicians = _technicians(work_order)
    tags = list(report.tags.all())
    photo_count = getattr(report, 'photo_count', None)
    if photo_count is None:
        photo_count = len(report.attachments.all())
    return {
        'id': report.id,
        'title': report.title,
        'description': report.description,
        'requesterId': report.requester_id,
        'requester': {'id': report.requester_id, 'fullName': report.requester.full_name},
        'tags': [tag.name for tag in tags],
        'tagIds': [tag.id for tag in tags],
        'location': location_payload(report.location),
        'createdAt': _iso(report.created_at),
        'isUpdated': report.is_updated,
        'status': report.status,
        'priority': report.priority,
        'workOrderStatus': work_order.status if work_order else None,
        'technicianIds': [t.id for t in technicians],
        'technicians': [{'id': t.id, 'fullName': t.full_name} for t in technicians],
        'photoCount': photo_count,
    }


def detail_payload(report):
    data = summary_payload(report)
    attachments = list(report.attachments.all())
    urls = signed_download_urls(a.file_url for a in attachments)
    work_order = _live_work_order(report)
    data.update({
        'updatedAt': _iso(report.updated_at),
        'rejectionReason': _rejection_reason(report),
        'attachments': [{
            'id': a.id,
            'fileName': a.file_name,
            'fileSize': a.file_size,
            'type': a.attachment_type,
            'url': urls.get(a.file_url),  # null if signing failed
        } for a in attachments],
        'workOrder': ({
            'id': work_order.id,
            'status': work_order.status,
            'createdAt': _iso(work_order.created_at),
        } if work_order else None),
    })
    return data


class ReportSummarySerializer(serializers.BaseSerializer):
    """Forum list items."""

    def to_representation(self, report):
        return summary_payload(report)