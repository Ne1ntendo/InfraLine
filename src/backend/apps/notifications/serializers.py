from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    reportId = serializers.IntegerField(source='report_id', read_only=True)
    workOrderId = serializers.IntegerField(source='work_order_id', read_only=True)
    isRead = serializers.SerializerMethodField()
    readAt = serializers.DateTimeField(source='read_at', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = Notification
        fields = ('id', 'type', 'title', 'content', 'reportId', 'workOrderId',
                  'isRead', 'readAt', 'createdAt')

    def get_isRead(self, notification):
        return notification.read_at is not None