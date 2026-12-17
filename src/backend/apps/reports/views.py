from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response

from apps.accounts.permissions import IsAdministrator, IsRequester
from apps.files.exceptions import FileRejected
from apps.files.thumbnails import ThumbnailMixin
from apps.files.validators import validate_files
from apps.workorders.services import UNSET

from . import selectors, services
from .selectors import visible_report
from .serializers import (
    ApproveSerializer, PrioritySerializer, RejectSerializer, ReportCreateSerializer,
    ReportSummarySerializer, TagUpdateSerializer, EditApproveSerializer, RevisionSerializer, detail_payload)


def _validated_report_input(request, serializer_class=ReportCreateSerializer):
    """Check the fields AND the files, so S02/S04 can show every error in one go."""
    errors = {}
    serializer = serializer_class(data=request.data)
    if not serializer.is_valid():
        errors.update(serializer.errors)
    files = request.FILES.getlist('files')
    limit = settings.MAX_FILES_PER_REPORT
    if len(files) > limit:
        errors['files'] = [f'You can attach at most {limit} files.']
    else:
        try:
            validate_files(files)
        except FileRejected as exc:
            errors.update(exc.detail)
    if errors:
        raise ValidationError(errors)
    return serializer.validated_data, files


@api_view(['POST'])
@permission_classes([IsRequester])
def report_create_view(request):
    data, files = _validated_report_input(request)
    report = services.create_report(
        requester=request.user, title=data['title'], description=data['description'],
        location=data['location'], tags=data.get('tags', []), files=files)
    return Response(detail_payload(visible_report(request.user, report.pk)), status=201)


@api_view(['GET'])
def report_detail_view(request, pk):
    return Response(detail_payload(visible_report(request.user, pk)))


@api_view(['PUT'])
def report_tags_view(request, pk):
    report = visible_report(request.user, pk)
    services.ensure_tag_editor(report, request.user)  # 403 before body validation
    serializer = TagUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    services.set_report_tags(
        report=report, actor=request.user, tags=serializer.validated_data['tags'])
    return Response(detail_payload(visible_report(request.user, pk)))

@api_view(['POST'])
@permission_classes([IsRequester])
def report_revision_create_view(request, pk):
    """S04 "Submit edit" (UC-02). Multipart, like create: the full form, files, and
    removeAttachmentIds for the existing files the author took out."""
    report = visible_report(request.user, pk)  # 404 if the report is hidden from them
    if report.requester_id != request.user.id:
        raise PermissionDenied('Only the author can edit this report.')
    data, files = _validated_report_input(request, RevisionSerializer)
    services.submit_revision(
        report_id=pk, actor=request.user, title=data['title'],
        description=data['description'], location=data['location'],
        tags=data.get('tags', []),
        remove_attachment_ids=data.get('remove_attachment_ids', []), files=files)
    return Response(detail_payload(visible_report(request.user, pk)), status=201)


# ---------- moderation (administrators only) ----------

class ModerationQueueView(ThumbnailMixin, ListAPIView):
    """S06 queue. Query: sort=oldest|newest, page, pageSize."""
    serializer_class = ReportSummarySerializer
    permission_classes = [IsAdministrator]

    def get_queryset(self):
        return selectors.moderation_queue(self.request.query_params)


@api_view(['POST'])
@permission_classes([IsAdministrator])
def report_approve_view(request, pk):
    """Body: {priority, technicianIds, notes?}. One request, one transaction."""
    serializer_class = (
        EditApproveSerializer if services.has_pending_edit(pk) else ApproveSerializer)
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    services.approve_report(
        report_id=pk, admin=request.user, priority=data.get('priority'),
        technicians=data.get('technicians'), notes=data.get('notes', UNSET))
    return Response(detail_payload(visible_report(request.user, pk)))


@api_view(['POST'])
@permission_classes([IsAdministrator])
def report_reject_view(request, pk):
    serializer = RejectSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    services.reject_report(
        report_id=pk, admin=request.user, reason=serializer.validated_data['reason'])
    return Response(detail_payload(visible_report(request.user, pk)))


@api_view(['PATCH'])
@permission_classes([IsAdministrator])
def report_priority_view(request, pk):
    serializer = PrioritySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    services.set_priority(
        report_id=pk, admin=request.user, priority=serializer.validated_data['priority'])
    return Response(detail_payload(visible_report(request.user, pk)))


# ---------- forum ----------

class ForumReportListView(ThumbnailMixin, ListAPIView):
    """S01. Query: scope=all|mine, category=<tag name>, status, campus=<id>,
    search, sort=newest|oldest|priority, page, pageSize."""
    serializer_class = ReportSummarySerializer

    def get_queryset(self):
        return selectors.forum_list(self.request.user, self.request.query_params)


@api_view(['GET'])
def forum_counts_view(request):
    return Response(selectors.forum_counts(request.user, request.query_params))


@api_view(['GET'])
def forum_locations_view(request):
    return Response(selectors.forum_campuses(request.user, request.query_params))