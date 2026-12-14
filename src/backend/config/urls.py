from django.contrib import admin
from django.urls import include, path

from apps.common.views import health

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('apps.accounts.urls')),
    path('api/', include('apps.catalog.urls')),
    path('api/', include('apps.reports.urls')),
    path('api/', include('apps.workorders.urls')),
    path('api/', include('apps.notifications.urls')),
    path('api/', include('apps.chat.urls')),
    path('api/health', health),
]