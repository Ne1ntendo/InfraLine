from django.db.models import Prefetch
from rest_framework import serializers

from apps.catalog.models import LEVEL_NAMES, Location, Tag
from apps.files.models import Attachment
from apps.files.thumbnails import with_thumbnail

from apps.workorders.records import (
    activity_payload, attachments_payload, closure_payload)
from apps.workorders.serializers import AssignmentSerializer

from .models import ModerationAction, Priority, ReportStatus, RevisionStatus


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

class RevisionSerializer(ReportCreateSerializer):
    """S04 "Submit edit": the whole form again, plus the files of the report that the
    author removed. New files are read from request.FILES by the view."""
    removeAttachmentIds = serializers.ListField(
        child=serializers.IntegerField(min_value=1), source='remove_attachment_ids',
        required=False)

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

class EditApproveSerializer(AssignmentSerializer):
    """Approving an EDIT: everything is optional and defaults to the current values."""
    priority = serializers.ChoiceField(
        choices=Priority.values, required=False,
        error_messages={'invalid_choice': 'Priority must be Low, Medium or High.'})
    technicianIds = serializers.ListField(
        child=serializers.IntegerField(min_value=1), source='technicians',
        required=False, allow_empty=True)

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

def _cached_pending_revision(report):
    """The pending edit, from the selector's prefetch when there is one."""
    revisions = getattr(report, 'pending_revisions', None)
    if revisions is None:
        revisions = list(report.revisions.filter(status=RevisionStatus.PENDING))
    return revisions[0] if revisions else None


def revision_payload(report):
    """The pending edit with everything S06 needs for its New version / Old version
    tabs, or None. One report only, so a few extra queries are fine."""
    revision = (report.revisions.filter(status=RevisionStatus.PENDING)
                .select_related('location__parent__parent__parent', 'edited_by')
                .prefetch_related(
                    'tags', 'removed_attachments',
                    Prefetch('attachments', queryset=Attachment.objects.alive()))
                .first())
    if revision is None:
        return None
    tags = list(revision.tags.all())
    removed_ids = sorted(a.pk for a in revision.removed_attachments.all())
    new_attachments = attachments_payload(revision.attachments.all())
    changed = []
    if revision.title != report.title:
        changed.append('title')
    if revision.description != report.description:
        changed.append('description')
    if revision.location_id != report.location_id:
        changed.append('location')
    if {t.id for t in tags} != {t.id for t in report.tags.all()}:
        changed.append('tags')
    if new_attachments or removed_ids:
        changed.append('attachments')
    return {
        'id': revision.id,
        'revisionNumber': revision.revision_number,
        'title': revision.title,
        'description': revision.description,
        'location': location_payload(revision.location),
        'tags': [t.name for t in tags],
        'tagIds': [t.id for t in tags],
        'newAttachments': new_attachments,
        'removedAttachmentIds': removed_ids,
        'changedFields': changed,
        'submittedAt': _iso(revision.created_at),
        'submittedBy': {'id': revision.edited_by_id,
                        'fullName': revision.edited_by.full_name},
    }

def summary_payload(report):
    work_order = _live_work_order(report)
    revision = _cached_pending_revision(report)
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
        'isEdited': revision is not None,  # EDITED tag in S06
        'pendingTitle': revision.title if revision else None,  # `title` is still the old one
        'status': report.status,
        'priority': report.priority,
        'workOrderStatus': work_order.status if work_order else None,
        'technicianIds': [t.id for t in technicians],
        'technicians': [{'id': t.id, 'fullName': t.full_name} for t in technicians],
        'photoCount': photo_count,
    }


def detail_payload(report):
    data = summary_payload(report)
    work_order = _live_work_order(report)
    data.update({
        'updatedAt': _iso(report.updated_at),
        'rejectionReason': _rejection_reason(report),
        'attachments': attachments_payload(report.attachments.all()),
        'workOrder': ({
            'id': work_order.id,
            'status': work_order.status,
            'createdAt': _iso(work_order.created_at),
        } if work_order else None),
        'closure': closure_payload(work_order),
        'pendingRevision': revision_payload(report) if data['isEdited'] else None,
        'activity': activity_payload(report, work_order),
    })
    return data


class ReportSummarySerializer(serializers.BaseSerializer):
    """Forum list items."""

    def to_representation(self, report):
        return with_thumbnail(summary_payload(report), report)