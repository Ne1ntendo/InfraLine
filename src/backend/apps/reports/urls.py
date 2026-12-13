from django.urls import path

from . import views

urlpatterns = [
    path('reports', views.report_create_view),
    path('reports/<int:pk>', views.report_detail_view),
    path('reports/<int:pk>/tags', views.report_tags_view),
    path('forum/reports', views.ForumReportListView.as_view()),
    path('forum/counts', views.forum_counts_view),
    path('forum/locations', views.forum_locations_view),
]