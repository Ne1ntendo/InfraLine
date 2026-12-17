from django.urls import path

from . import views

urlpatterns = [
    path('notifications', views.NotificationListView.as_view()),
    path('notifications/read-all', views.notifications_read_all_view),
    path('notifications/<int:pk>/read', views.notification_read_view),
    path('header-counts', views.header_counts_view),
]