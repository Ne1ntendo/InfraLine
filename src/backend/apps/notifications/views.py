from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response

from apps.accounts.models import UserRole
from apps.reports.models import Report, ReportStatus
from apps.chat.selectors import unread_message_count

from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(ListAPIView):
    """Your own notifications, newest first. Query: unread=true|false, page, pageSize."""
    serializer_class = NotificationSerializer

    def get_queryset(self):
        rows = Notification.objects.filter(recipient=self.request.user)
        unread = self.request.query_params.get('unread')
        if unread:
            if unread not in ('true', 'false'):
                raise ValidationError({'unread': ['Must be one of: true, false.']})
            rows = rows.filter(read_at__isnull=unread == 'true')
        return rows.order_by('-created_at', '-id')


@api_view(['POST'])
def notification_read_view(request, pk):
    rows = Notification.objects.filter(pk=pk, recipient=request.user)
    rows.filter(read_at__isnull=True).update(read_at=timezone.now())  # keeps the first time
    notification = rows.first()
    if notification is None:  # also for other people's notifications
        raise NotFound('Notification not found.')
    return Response(NotificationSerializer(notification).data)


@api_view(['POST'])
def notifications_read_all_view(request):
    marked = (Notification.objects.filter(recipient=request.user, read_at__isnull=True)
              .update(read_at=timezone.now()))
    return Response({'marked': marked})


@api_view(['GET'])
def header_counts_view(request):
    pending = 0
    if request.user.role == UserRole.ADMINISTRATOR:
        pending = Report.objects.alive().filter(status=ReportStatus.PENDING).count()
    return Response({
        'unreadNotifications': Notification.objects.filter(
            recipient=request.user, read_at__isnull=True).count(),
        'pendingReviews': pending,
        'unreadMessages': unread_message_count(request.user),
    })