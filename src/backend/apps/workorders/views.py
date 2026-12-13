from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.permissions import IsAdministrator
from apps.reports.selectors import visible_report
from apps.reports.serializers import detail_payload

from . import services
from .models import WorkOrder
from .serializers import AssignmentSerializer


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