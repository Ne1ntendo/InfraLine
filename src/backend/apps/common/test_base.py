import re
import warnings
warnings.filterwarnings('ignore', message=r'No directory at:.*staticfiles', category=UserWarning)

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.catalog.models import Tag
from apps.common.testing import endpoint_signatures
from apps.files import services as file_services
from apps.files.storage import InMemoryStorage
from apps.notifications.email_client import InMemoryEmailClient
from apps.reports.factories import make_location_tree, make_user

JPG = b'\xff\xd8\xff\xe0' + b'0' * 50
MEMORY_STORAGE = 'apps.files.storage.InMemoryStorage'
MEMORY_EMAIL = 'apps.notifications.email_client.InMemoryEmailClient'


@override_settings(
    FILE_STORAGE_BACKEND=MEMORY_STORAGE,
    EMAIL_CLIENT=MEMORY_EMAIL,
)
class PA4TestBase(APITestCase):
    """Base test case providing isolated storage, email, cache, and core fixtures."""

    def setUp(self):
        super().setUp()
        cache.clear()
        InMemoryStorage.objects.clear()
        InMemoryEmailClient.outbox.clear()
        InMemoryEmailClient.fail = False
        file_services.register_usage_provider(file_services.database_usage)

        self.admin = make_user('admin_main', UserRole.ADMINISTRATOR)
        self.req = make_user('req_main', UserRole.REQUESTER)
        self.req_other = make_user('req_other', UserRole.REQUESTER)
        self.tech1 = make_user('tech_one', UserRole.TECHNICIAN)
        self.tech2 = make_user('tech_two', UserRole.TECHNICIAN)

        self.campus, self.block, self.floor, self.room = make_location_tree()
        self.tag_elec = Tag.objects.get(name='Electrical')
        self.tag_it = Tag.objects.get(name='IT / Network')
        self.tag_plumb = Tag.objects.get(name='Plumbing')

    def tearDown(self):
        cache.clear()
        InMemoryStorage.objects.clear()
        InMemoryEmailClient.outbox.clear()
        InMemoryEmailClient.fail = False
        super().tearDown()

    def _auth(self, user):
        self.client.force_authenticate(user)

    def _items(self, payload):
        if isinstance(payload, dict) and 'items' in payload:
            return payload['items']
        return payload

    def _dispatch(
        self,
        include_terms,
        *,
        pk=None,
        prefer_terms=(),
        exclude_terms=(),
        preferred_methods=('POST', 'PATCH', 'PUT', 'GET'),
        data=None,
        format='json',
        query='',
    ):
        """Resolve an endpoint dynamically from registered URL patterns."""
        normalized = []
        for method, raw_path in endpoint_signatures():
            norm_path = re.sub(r'(<[^>]+>|\{[^}]+\})', '{id}', raw_path)
            has_id = '{id}' in norm_path
            if (pk is not None) != has_id:
                continue
            if not all(term in norm_path for term in include_terms):
                continue
            if any(term in norm_path for term in exclude_terms):
                continue
            normalized.append((method, norm_path))

        self.assertTrue(
            normalized,
            f'No registered endpoint matched include={include_terms}, exclude={exclude_terms}, pk={pk}',
        )
        normalized.sort(
            key=lambda item: (
                0 if (prefer_terms and any(t in item[1] for t in prefer_terms)) else 1,
                preferred_methods.index(item[0])
                if item[0] in preferred_methods
                else len(preferred_methods),
                len(item[1]),
            )
        )
        method, norm_path = normalized[0]
        url = norm_path.replace('{id}', str(pk)) if pk is not None else norm_path
        if query:
            url = f'{url}?{query.lstrip("?")}'
        caller = getattr(self.client, method.lower())
        if method == 'GET':
            return caller(url)
        return caller(url, data, format=format)