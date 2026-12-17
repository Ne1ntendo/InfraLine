import base64
from unittest import mock

import requests
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.test import APITestCase

from apps.accounts.models import User

from . import services
from .exceptions import FileRejected, StorageFull, StorageUnavailable
from .storage import InMemoryStorage, SupabaseStorage
from .validators import clean_file_name

JPG = b'\xff\xd8\xff\xe0' + b'0' * 50
PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/'
    'iZk9HQAAAABJRU5ErkJggg==')
PDF = b'%PDF-1.7\n%test\n'
MEMORY = 'apps.files.storage.InMemoryStorage'


def upload(name, content, content_type='application/octet-stream'):
    return SimpleUploadedFile(name, content, content_type=content_type)


@api_view(['POST'])
def upload_view(request):
    stored = services.store_files(request.FILES.getlist('files'), 'reports')
    return Response({'keys': [s.key for s in stored]}, status=201)


urlpatterns = [path('api/test-upload', upload_view)]


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class StorageTestCase(SimpleTestCase):
    def setUp(self):
        InMemoryStorage.objects.clear()
        services.register_usage_provider(lambda: 0)
        self.addCleanup(services.register_usage_provider, lambda: 0)


class ValidationTests(StorageTestCase):
    def test_valid_files_are_stored_with_detected_type(self):
        stored = services.store_files(
            [upload('a.jpg', JPG), upload('b.png', PNG), upload('c.pdf', PDF)], 'reports')
        self.assertEqual([s.attachment_type for s in stored], ['image', 'image', 'document'])
        self.assertEqual([s.content_type for s in stored],
                         ['image/jpeg', 'image/png', 'application/pdf'])
        self.assertEqual(stored[1].file_size, len(PNG))
        self.assertEqual(InMemoryStorage.objects[stored[1].key][0], PNG)
        self.assertEqual(len(InMemoryStorage.objects), 3)

    def test_type_comes_from_content_not_name_or_header(self):
        # an executable renamed to .png, claiming to be an image
        with self.assertRaises(FileRejected) as ctx:
            services.store_files(
                [upload('evil.png', b'MZ\x90\x00 program', 'image/png')], 'reports')
        self.assertEqual(ctx.exception.detail['files'][0],
                         'evil.png is not a JPG, PNG or PDF file.')
        # a real PNG with a wrong extension is fine and gets the right one
        stored = services.store_files([upload('photo.txt', PNG, 'text/plain')], 'reports')
        self.assertTrue(stored[0].key.endswith('.png'))

    def test_storage_key_ignores_user_file_name(self):
        stored = services.store_files([upload('../../etc/passwd.png', PNG)], 'evidence')[0]
        self.assertEqual(stored.file_name, 'passwd.png')
        self.assertRegex(stored.key, r'^evidence/\d{4}/\d{2}/[0-9a-f]{32}\.png$')

    def test_two_uploads_never_share_a_key(self):
        a, b = (services.store_files([upload('x.png', PNG)], 'reports')[0] for _ in range(2))
        self.assertNotEqual(a.key, b.key)

    @override_settings(MAX_UPLOAD_BYTES=100)
    def test_too_large_file_uses_the_screen_message(self):
        big = upload('big.pdf', PDF + b'0' * 100)
        with self.assertRaises(FileRejected) as ctx:
            services.store_files([big], 'reports')
        self.assertEqual(
            ctx.exception.detail['files'][0],
            'big.pdf is larger than 0 MB. Please choose a smaller file.')

    def test_exactly_ten_mb_is_allowed_and_one_byte_more_is_not(self):
        ok = upload('ok.pdf', PDF + b'0' * (10 * 1024 * 1024 - len(PDF)))
        self.assertEqual(services.store_files([ok], 'reports')[0].file_size, 10 * 1024 * 1024)
        too_big = upload('big.pdf', PDF + b'0' * (10 * 1024 * 1024 - len(PDF) + 1))
        with self.assertRaises(FileRejected) as ctx:
            services.store_files([too_big], 'reports')
        self.assertEqual(
            ctx.exception.detail['files'][0],
            'big.pdf is larger than 10 MB. Please choose a smaller file.')

    def test_empty_file_is_rejected(self):
        with self.assertRaises(FileRejected):
            services.store_files([upload('empty.png', b'')], 'reports')

    def test_all_errors_are_reported_and_nothing_is_uploaded(self):
        with self.assertRaises(FileRejected) as ctx:
            services.store_files(
                [upload('good.png', PNG), upload('a.exe', b'MZ'), upload('b.zip', b'PK\x03\x04')],
                'reports')
        self.assertEqual(len(ctx.exception.detail['files']), 2)
        self.assertEqual(InMemoryStorage.objects, {})

    def test_no_files_is_fine(self):
        self.assertEqual(services.store_files([], 'reports'), [])

    def test_unknown_folder_is_a_programming_error(self):
        with self.assertRaises(ValueError):
            services.store_files([upload('a.png', PNG)], 'somewhere')

    def test_clean_file_name(self):
        self.assertEqual(clean_file_name('C:\\Users\\x\\fix.JPG'), 'fix.JPG')
        self.assertEqual(clean_file_name(''), 'file')
        long = clean_file_name('a' * 400 + '.png')
        self.assertEqual(len(long), 255)
        self.assertTrue(long.endswith('.png'))


class QuotaTests(StorageTestCase):
    @override_settings(TOTAL_STORAGE_QUOTA_BYTES=1000)
    def test_quota_counts_existing_usage_and_the_whole_batch(self):
        services.register_usage_provider(lambda: 900)
        with self.assertRaises(StorageFull):
            services.store_files([upload('a.png', PNG)] * 2 + [upload('b.pdf', PDF + b'0' * 40)],
                                 'reports')
        self.assertEqual(InMemoryStorage.objects, {})

    @override_settings(TOTAL_STORAGE_QUOTA_BYTES=len(PNG))
    def test_filling_the_quota_exactly_is_allowed(self):
        self.assertEqual(len(services.store_files([upload('a.png', PNG)], 'reports')), 1)
        services.register_usage_provider(lambda: len(PNG))
        with self.assertRaises(StorageFull):
            services.store_files([upload('b.png', PNG)], 'reports')

    def test_real_quota_is_800_mb(self):
        from django.conf import settings
        self.assertEqual(settings.TOTAL_STORAGE_QUOTA_BYTES, 800 * 1024 * 1024)
        self.assertEqual(settings.MAX_UPLOAD_BYTES, 10 * 1024 * 1024)


class CleanupTests(StorageTestCase):
    def test_failed_upload_halfway_removes_the_earlier_ones(self):
        real_upload = InMemoryStorage.upload
        calls = []

        def flaky(self, key, data, content_type):
            calls.append(key)
            if len(calls) == 2:
                raise StorageUnavailable()
            real_upload(self, key, data, content_type)

        with mock.patch.object(InMemoryStorage, 'upload', flaky):
            with self.assertRaises(StorageUnavailable):
                services.store_files([upload('a.png', PNG), upload('b.png', PNG)], 'reports')
        self.assertEqual(InMemoryStorage.objects, {})

    def test_discard_files_removes_uploads(self):
        stored = services.store_files([upload('a.png', PNG)], 'reports')
        services.discard_files(stored)
        self.assertEqual(InMemoryStorage.objects, {})

    def test_discard_survives_a_storage_error(self):
        stored = services.store_files([upload('a.png', PNG)], 'reports')
        with mock.patch.object(InMemoryStorage, 'delete', side_effect=RuntimeError):
            services.discard_files(stored)  # must not raise


class SignedUrlTests(StorageTestCase):
    @override_settings(SIGNED_URL_TTL_SECONDS=123)
    def test_signed_url_uses_the_configured_lifetime(self):
        stored = services.store_files([upload('a.png', PNG)], 'reports')[0]
        self.assertEqual(services.signed_download_url(stored.key),
                         f'https://storage.test/{stored.key}?expires=123')

    def test_signed_url_for_a_missing_file_fails(self):
        with self.assertRaises(StorageUnavailable):
            services.signed_download_url('reports/2026/12/nothing.png')


def fake_response(status=200, json=None, text=''):
    response = mock.Mock(ok=status < 400, status_code=status, text=text)
    response.json.return_value = json or {}
    return response


class SupabaseStorageTests(SimpleTestCase):
    def make(self):
        return SupabaseStorage('https://abc.supabase.co/', 'service-key', 'my-bucket')

    def test_not_configured_is_storage_unavailable(self):
        with override_settings(SUPABASE_URL='', SUPABASE_SERVICE_ROLE_KEY='', SUPABASE_BUCKET='b'):
            with self.assertRaises(StorageUnavailable):
                SupabaseStorage()

    def test_upload_request(self):
        storage = self.make()
        with mock.patch.object(storage.session, 'request', return_value=fake_response()) as req:
            storage.upload('reports/2026/12/k.png', b'data', 'image/png')
        args, kwargs = req.call_args
        self.assertEqual(args, ('POST',
                         'https://abc.supabase.co/storage/v1/object/my-bucket/reports/2026/12/k.png'))
        self.assertEqual(kwargs['data'], b'data')
        self.assertEqual(kwargs['headers'], {'Content-Type': 'image/png', 'x-upsert': 'false'})
        self.assertIn('timeout', kwargs)
        self.assertEqual(storage.session.headers['Authorization'], 'Bearer service-key')
        self.assertEqual(storage.session.headers['apikey'], 'service-key')

    def test_signed_url_is_made_absolute(self):
        storage = self.make()
        body = {'signedURL': '/object/sign/my-bucket/k.png?token=abc'}
        with mock.patch.object(storage.session, 'request',
                               return_value=fake_response(json=body)) as req:
            url = storage.signed_url('k.png', 600)
        self.assertEqual(url, 'https://abc.supabase.co/storage/v1/object/sign/my-bucket/k.png?token=abc')
        self.assertEqual(req.call_args.kwargs['json'], {'expiresIn': 600})

    def test_missing_signed_url_in_reply_is_an_error(self):
        storage = self.make()
        with mock.patch.object(storage.session, 'request', return_value=fake_response(json={})):
            with self.assertRaises(StorageUnavailable):
                storage.signed_url('k.png', 600)

    def test_many_urls_are_signed_in_one_request(self):
        storage = self.make()
        body = [{'path': 'a.png', 'signedURL': '/object/sign/my-bucket/a.png?token=1', 'error': None},
                {'path': 'gone.png', 'signedURL': None, 'error': 'Not found'}]
        with mock.patch.object(storage.session, 'request',
                               return_value=fake_response(json=body)) as req:
            urls = storage.signed_urls(['a.png', 'gone.png'], 600)
        self.assertEqual(urls, {
            'a.png': 'https://abc.supabase.co/storage/v1/object/sign/my-bucket/a.png?token=1'})
        req.assert_called_once_with(
            'POST', 'https://abc.supabase.co/storage/v1/object/sign/my-bucket',
            timeout=storage.LIST_TIMEOUT,
            json={'expiresIn': 600, 'paths': ['a.png', 'gone.png']})

    def test_delete_request(self):
        storage = self.make()
        with mock.patch.object(storage.session, 'request', return_value=fake_response()) as req:
            storage.delete('k.png')
        self.assertEqual(req.call_args.args,
                         ('DELETE', 'https://abc.supabase.co/storage/v1/object/my-bucket'))
        self.assertEqual(req.call_args.kwargs['json'], {'prefixes': ['k.png']})

    def test_http_errors_and_network_errors_become_unavailable(self):
        storage = self.make()
        with mock.patch.object(storage.session, 'request',
                               return_value=fake_response(500, text='boom')):
            with self.assertRaises(StorageUnavailable):
                storage.upload('k.png', b'x', 'image/png')
        with mock.patch.object(storage.session, 'request',
                               side_effect=requests.ConnectionError):
            with self.assertRaises(StorageUnavailable):
                storage.upload('k.png', b'x', 'image/png')

    def test_secret_key_is_never_in_an_error(self):
        storage = self.make()
        with mock.patch.object(storage.session, 'request',
                               return_value=fake_response(500, text='boom')):
            with self.assertRaises(StorageUnavailable) as ctx:
                storage.upload('k.png', b'x', 'image/png')
        self.assertNotIn('service-key', str(ctx.exception.detail))


@override_settings(ROOT_URLCONF='apps.files.tests', FILE_STORAGE_BACKEND=MEMORY)
class UploadThroughApiTests(APITestCase):
    """Multipart parsing and the standard error body, end to end."""

    def setUp(self):
        InMemoryStorage.objects.clear()
        self.client.force_authenticate(
            User.objects.create_user('an', 'an@example.com', 'Passw0rd!', full_name='An'))

    def test_multipart_upload(self):
        response = self.client.post(
            '/api/test-upload', {'files': [upload('a.png', PNG), upload('b.pdf', PDF)]},
            format='multipart')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json()['keys']), 2)

    def test_rejected_file_gives_standard_error_body(self):
        response = self.client.post(
            '/api/test-upload', {'files': [upload('a.exe', b'MZ')]}, format='multipart')
        self.assertEqual(response.status_code, 400)
        body = response.json()['error']
        self.assertEqual(body['code'], 'validation_error')
        self.assertEqual(body['fields']['files'], ['a.exe is not a JPG, PNG or PDF file.'])

    @override_settings(TOTAL_STORAGE_QUOTA_BYTES=1)
    def test_full_storage_is_507(self):
        response = self.client.post(
            '/api/test-upload', {'files': [upload('a.png', PNG)]}, format='multipart')
        self.assertEqual(response.status_code, 507)
        self.assertEqual(response.json()['error']['code'], 'storage_full')

    def test_unavailable_storage_is_503(self):
        with mock.patch.object(InMemoryStorage, 'upload', side_effect=StorageUnavailable):
            response = self.client.post(
                '/api/test-upload', {'files': [upload('a.png', PNG)]}, format='multipart')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error']['code'], 'storage_unavailable')

    def test_login_is_required(self):
        self.client.force_authenticate(None)
        response = self.client.post(
            '/api/test-upload', {'files': [upload('a.png', PNG)]}, format='multipart')
        self.assertEqual(response.status_code, 401)
