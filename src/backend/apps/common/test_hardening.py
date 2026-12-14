import json

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.reports.factories import PNG, make_user

from .views import server_error


class ErrorHandlerTests(APITestCase):
    def test_unknown_api_path_returns_json(self):
        response = self.client.get('/api/does-not-exist')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error']['code'], 'not_found')

    def test_server_error_handler_returns_json_for_api_paths(self):
        response = server_error(RequestFactory().get('/api/anything'))
        self.assertEqual(response.status_code, 500)
        self.assertEqual(json.loads(response.content)['error']['code'], 'server_error')

    def test_pages_outside_the_api_keep_the_html_404(self):
        response = self.client.get('/definitely-not-here')
        self.assertEqual(response.status_code, 404)
        self.assertIn('text/html', response['Content-Type'])

    def test_admin_path_comes_from_settings(self):
        from django.conf import settings
        self.assertEqual(reverse('admin:index'), '/' + settings.ADMIN_URL)


@override_settings(SECURE_SSL_REDIRECT=True, SECURE_REDIRECT_EXEMPT=[r'^api/health$'],
                   SECURE_HSTS_SECONDS=3600, SECURE_PROXY_SSL_HEADER=None)
class TransportSecurityTests(APITestCase):
    def test_plain_http_is_redirected_to_https(self):
        response = self.client.get('/api/auth/me')
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response['Location'].startswith('https://'))

    def test_health_check_is_not_redirected(self):
        self.assertEqual(self.client.get('/api/health').status_code, 200)

    def test_security_headers(self):
        response = self.client.get('/api/health', secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.assertEqual(response['Referrer-Policy'], 'same-origin')
        self.assertIn('max-age=3600', response['Strict-Transport-Security'])


class RequestSizeTests(APITestCase):
    @override_settings(MAX_JSON_REQUEST_BYTES=200)
    def test_large_json_body_is_refused(self):
        response = self.client.post(
            '/api/auth/login', {'identifier': 'x' * 500, 'password': 'y'}, format='json')
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()['error']['code'], 'payload_too_large')

    @override_settings(MAX_UPLOAD_REQUEST_BYTES=2000)
    def test_large_upload_is_refused(self):
        big = SimpleUploadedFile('big.png', PNG + b'0' * 5000, content_type='image/png')
        response = self.client.post(
            '/api/reports', {'title': 'T', 'files': big}, format='multipart')
        self.assertEqual(response.status_code, 413)

    def test_normal_requests_still_pass(self):
        response = self.client.post(
            '/api/auth/login', {'identifier': 'a', 'password': 'b'}, format='json')
        self.assertEqual(response.status_code, 400)


class LoginThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        make_user('req')

    def attempt(self, identifier, **extra):
        return self.client.post(
            '/api/auth/login', {'identifier': identifier, 'password': 'wrong'},
            format='json', **extra)

    @override_settings(LOGIN_THROTTLE_RATES={'login_ip': '1000/min', 'login_identifier': '2/min'})
    def test_per_identifier_limit(self):
        self.assertEqual(self.attempt('req').status_code, 400)
        self.assertEqual(self.attempt('req').status_code, 400)
        blocked = self.attempt('REQ')  # case does not matter
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.json()['error']['code'], 'throttled')
        self.assertIn('Retry-After', blocked)
        self.assertEqual(self.attempt('someone-else').status_code, 400)

    @override_settings(LOGIN_THROTTLE_RATES={'login_ip': '3/min', 'login_identifier': '1000/min'})
    def test_per_ip_limit(self):
        for name in ('a', 'b', 'c'):
            self.assertEqual(self.attempt(name).status_code, 400)
        blocked = self.attempt('d')
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.json()['error']['code'], 'throttled')
        self.assertEqual(self.attempt('e', REMOTE_ADDR='10.0.0.9').status_code, 400)

    @override_settings(LOGIN_THROTTLE_RATES={'login_ip': '2/min', 'login_identifier': '1000/min'})
    def test_a_correct_login_after_the_limit_is_still_refused(self):
        self.attempt('a'), self.attempt('b')
        response = self.client.post(
            '/api/auth/login', {'identifier': 'req', 'password': 'Passw0rd!'}, format='json')
        self.assertEqual(response.status_code, 429)
        self.assertNotIn('token', response.json())