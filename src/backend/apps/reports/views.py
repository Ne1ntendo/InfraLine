from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import IsRequester
from apps.files.exceptions import FileRejected
from apps.files.validators import validate_files

from . import services
from .models import Report
from .selectors import visible_to, with_details
from .serializers import ReportCreateSerializer, TagUpdateSerializer, detail_payload

from rest_framework.generics import ListAPIView

from . import selectors
from .serializers import ReportSummarySerializer


def _visible_report(user, pk):
    queryset = visible_to(
        user, with_details(Report.objects.alive()).prefetch_related('attachments'))
    report = queryset.filter(pk=pk).first()
    if report is None:  # 404, not 403: never reveal that a hidden report exists
        raise NotFound('Report not found.')
    return report


def _validated_report_input(request):
    """Check the fields AND the files, so S02 can show every error in one go."""
    errors = {}
    serializer = ReportCreateSerializer(data=request.data)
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
    return Response(detail_payload(_visible_report(request.user, report.pk)), status=201)


@api_view(['GET'])
def report_detail_view(request, pk):
    return Response(detail_payload(_visible_report(request.user, pk)))


@api_view(['PUT'])
def report_tags_view(request, pk):
    report = _visible_report(request.user, pk)
    services.ensure_tag_editor(report, request.user)  # 403 before body validation
    serializer = TagUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    services.set_report_tags(
        report=report, actor=request.user, tags=serializer.validated_data['tags'])
    return Response(detail_payload(_visible_report(request.user, pk)))

class ForumReportListView(ListAPIView):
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