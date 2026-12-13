from django.apps import AppConfig


class FilesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.files'

    def ready(self):
        # NFR-07: the 800 MB quota counts every saved attachment.
        from . import services
        services.register_usage_provider(services.database_usage)