from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response

from apps.accounts.permissions import IsAdministrator, IsTechnicianOrAdministrator
from apps.files.exceptions import FileRejected
from apps.files.thumbnails import ThumbnailMixin
from apps.files.validators import validate_files
from apps.reports.selectors import visible_report
from apps.reports.serializers import detail_payload

from . import selectors, services
from .models import WorkOrder
from .payloads import WorkOrderSummarySerializer, work_order_detail_payload
from .serializers import AssignmentSerializer, CloseSerializer, StatusSerializer


def _work_order_response(user, pk):
    return Response(work_order_detail_payload(selectors.readable_work_order(user, pk)))


class WorkOrderListView(ThumbnailMixin, ListAPIView):
    """S08. Query: status, priority, technician, search,
    sort=priority|newest|oldest, page, pageSize."""
    serializer_class = WorkOrderSummarySerializer
    report_id_field = 'report_id'
    permission_classes = [IsTechnicianOrAdministrator]

    def get_queryset(self):
        return selectors.checklist(self.request.user, self.request.query_params)


@api_view(['GET'])
@permission_classes([IsTechnicianOrAdministrator])
def work_order_detail_view(request, pk):
    return _work_order_response(request.user, pk)


@api_view(['PATCH'])
@permission_classes([IsTechnicianOrAdministrator])
def work_order_status_view(request, pk):
    serializer = StatusSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    services.update_status(
        work_order_id=pk, actor=request.user,
        status=serializer.validated_data['status'])
    return _work_order_response(request.user, pk)


@api_view(['POST'])
@permission_classes([IsTechnicianOrAdministrator])
def work_order_close_view(request, pk):
    """S10. Multipart: reason, resolved, files (repeatable)."""
    errors = {}
    serializer = CloseSerializer(data=request.data)
    if not serializer.is_valid():
        errors.update(serializer.errors)
    files = request.FILES.getlist('files')
    limit = settings.MAX_FILES_PER_REPORT
    said_yes = (isinstance(request.data, dict)
                and str(request.data.get('resolved')).lower() == 'true')
    if len(files) > limit:
        errors['files'] = [f'You can attach at most {limit} files.']
    elif not files and said_yes:
        errors['files'] = [services.NO_EVIDENCE]
    else:
        try:
            validate_files(files)
        except FileRejected as exc:
            errors.update(exc.detail)
    if errors:  # S10 shows every problem at once
        raise ValidationError(errors)
    data = serializer.validated_data
    work_order = services.close_work_order(
        work_order_id=pk, actor=request.user, reason=data['reason'],
        resolved=data['resolved'], files=files)
    response = _work_order_response(request.user, pk)
    response.data['emailStatus'] = (
        work_order.email_logs.values_list('status', flat=True).first())
    return response


class HistoryListView(ListAPIView):
    """S05, any logged-in user. Query: search, resolved=true|false, campus,
    category, days, sort=newest|oldest, page, pageSize."""
    serializer_class = WorkOrderSummarySerializer

    def get_queryset(self):
        return selectors.history(self.request.query_params)


@api_view(['GET'])
def history_counts_view(request):
    return Response(selectors.history_counts(request.query_params))


@api_view(['PUT'])
@permission_classes([IsAdministrator])
def work_order_assignments_view(request, pk):
    """S07 opened from S03. Replaces the technician list; returns the report detail."""
    serializer = AssignmentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    work_order = WorkOrder.objects.alive().filter(pk=pk).first()
    if work_order is None:
        raise NotFound('Work order not found.')
    services.set_assignments(
        work_order=work_order, admin=request.user, technicians=data['technicians'],
        notes=data.get('notes', services.UNSET))
    return Response(detail_payload(visible_report(request.user, work_order.report_id)))