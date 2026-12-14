from django.urls import path

from . import views

urlpatterns = [
    path('reports', views.report_create_view),
    path('reports/<int:pk>', views.report_detail_view),
    path('reports/<int:pk>/tags', views.report_tags_view),
    path('reports/<int:pk>/revisions', views.report_revision_create_view),
    path('reports/<int:pk>/approve', views.report_approve_view),
    path('reports/<int:pk>/reject', views.report_reject_view),
    path('reports/<int:pk>/priority', views.report_priority_view),
    path('moderation/reports', views.ModerationQueueView.as_view()),
    path('forum/reports', views.ForumReportListView.as_view()),
    path('forum/counts', views.forum_counts_view),
    path('forum/locations', views.forum_locations_view),
]