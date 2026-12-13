from django.urls import path

from . import views

urlpatterns = [
    path('work-orders/<int:pk>/assignments', views.work_order_assignments_view),
]