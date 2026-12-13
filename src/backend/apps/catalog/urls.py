from django.urls import path

from . import views

urlpatterns = [
    path('locations', views.LocationListView.as_view()),
    path('tags', views.TagListView.as_view()),
]
