from django.urls import path

from . import views

urlpatterns = [
    path('work-orders', views.WorkOrderListView.as_view()),
    path('work-orders/<int:pk>', views.work_order_detail_view),
    path('work-orders/<int:pk>/status', views.work_order_status_view),
    path('work-orders/<int:pk>/close', views.work_order_close_view),
    path('work-orders/<int:pk>/assignments', views.work_order_assignments_view),
    path('history', views.HistoryListView.as_view()),
    path('history/counts', views.history_counts_view),
]