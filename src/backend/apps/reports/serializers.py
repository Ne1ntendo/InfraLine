from rest_framework import serializers

from apps.catalog.models import LEVEL_NAMES, Location, Tag
from apps.files.services import signed_download_urls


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


def summary_payload(report):
    work_order = getattr(report, 'work_order', None)
    if work_order is not None and work_order.deleted_at is not None:
        work_order = None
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
        'technicianIds': [],  # filled in by Phase 4 (assignments)
        'photoCount': photo_count,
    }


def detail_payload(report):
    data = summary_payload(report)
    attachments = list(report.attachments.all())
    urls = signed_download_urls(a.file_url for a in attachments)
    work_order = getattr(report, 'work_order', None)
    if work_order is not None and work_order.deleted_at is not None:
        work_order = None
    data.update({
        'updatedAt': _iso(report.updated_at),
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