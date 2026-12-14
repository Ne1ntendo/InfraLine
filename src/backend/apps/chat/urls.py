from django.urls import path

from . import views

urlpatterns = [
    path('conversations', views.conversations_view),
    path('conversations/<int:pk>/messages', views.messages_view),
]