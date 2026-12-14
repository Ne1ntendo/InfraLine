from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.common.views import health

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path('api/', include('apps.accounts.urls')),
    path('api/', include('apps.catalog.urls')),
    path('api/', include('apps.reports.urls')),
    path('api/', include('apps.workorders.urls')),
    path('api/', include('apps.notifications.urls')),
    path('api/', include('apps.chat.urls')),
    path('api/health', health),
]

handler404 = 'apps.common.views.not_found'
handler500 = 'apps.common.views.server_error'