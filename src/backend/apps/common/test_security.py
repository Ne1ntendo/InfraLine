"""NFR-03: the ten scripted attacks, as automated tests."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.models import AccountStatus, User
from apps.files.storage import InMemoryStorage
from apps.files.models import Attachment
from apps.notifications.models import Notification, NotificationType
from apps.notifications.services import notify
from apps.reports.factories import MEMORY, PASSWORD, PNG, make_report, upload
from apps.reports.models import Report
from apps.workorders.models import CompletionRecord, WorkOrder

from .testing import PUBLIC_ROUTES, World, api_routes

PAYLOADS = [
    "' OR '1'='1",
    "'; DROP TABLE accounts_user; --",
    '" OR ""="',
    "1' UNION SELECT username,password FROM accounts_user--",
    "admin'--",
    "%' OR 1=1 --",
]


def raw_multipart(fields, file_field, file_name, file_bytes, content_type='image/png'):
    """Build a multipart body by hand, so the file name reaches the server unchanged."""
    boundary = 'infraLineTestBoundary'
    lines = []
    for name, value in fields.items():
        lines += [f'--{boundary}'.encode(),
                  f'Content-Disposition: form-data; name="{name}"'.encode(),
                  b'', str(value).encode()]
    lines += [f'--{boundary}'.encode(),
              (f'Content-Disposition: form-data; name="{file_field}"; '
               f'filename="{file_name}"').encode(),
              f'Content-Type: {content_type}'.encode(), b'', file_bytes,
              f'--{boundary}--'.encode(), b'']
    return b'\r\n'.join(lines), f'multipart/form-data; boundary={boundary}'


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class SecurityAttackTests(World, APITestCase):
    def setUp(self):
        self.build_world()

    # ---- helpers ----
    def send(self, method, url):
        if method == 'get':
            return self.client.get(url)
        return getattr(self.client, method)(url, {}, format='json')

    def real_token(self, user):
        self.client.credentials()
        self.client.force_authenticate(None)
        response = self.client.post(
            '/api/auth/login', {'identifier': user.username, 'password': PASSWORD},
            format='json')
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()['token']

    def admin_only(self):
        r, w = self.forum.id, self.wo.id
        return [('get', '/api/users'), ('get', '/api/moderation/reports'),
                ('post', f'/api/reports/{r}/approve'), ('post', f'/api/reports/{r}/reject'),
                ('patch', f'/api/reports/{r}/priority'),
                ('put', f'/api/work-orders/{w}/assignments')]

    def staff_only(self):
        w = self.wo.id
        return [('get', '/api/work-orders'), ('get', f'/api/work-orders/{w}'),
                ('patch', f'/api/work-orders/{w}/status'),
                ('post', f'/api/work-orders/{w}/close')]

    def new_report(self, files):
        return self.client.post('/api/reports', {
            'title': 'T', 'description': 'D', 'locationId': self.room.id,
            'files': files}, format='multipart')

    # ---- 1. unauthenticated access ----
    def test_attack_01_unauthenticated_access(self):
        routes = api_routes()
        self.assertGreaterEqual(len(routes), 25, 'route discovery found too few routes')
        self.client.force_authenticate(None)
        for route in routes:
            if route in PUBLIC_ROUTES:
                continue
            for method in ('get', 'post', 'put', 'patch', 'delete'):
                response = getattr(self.client, method)('/' + route)
                self.assertEqual(
                    response.status_code, 401, f'{method.upper()} /{route} is not protected')
        self.assertEqual(self.client.get('/api/health').status_code, 200)
        self.assertEqual(self.client.post('/api/auth/login', {}, format='json').status_code, 400)

    # ---- 2. forged, logged-out, suspended and revoked tokens ----
    def test_attack_02_bad_tokens(self):
        for header in ('Token ' + 'a' * 40, 'Token', 'Token a b', 'Bearer ' + 'a' * 40,
                       'Basic YTpi', 'Token ' + '0' * 40, ''):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.get('/api/auth/me').status_code, 401, header)

        token = self.real_token(self.req)  # logged out
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.assertEqual(self.client.get('/api/auth/me').status_code, 200)
        self.assertEqual(self.client.post('/api/auth/logout').status_code, 204)
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)

        token = self.real_token(self.other)  # suspended
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.other.status = AccountStatus.SUSPENDED
        self.other.save()
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)

        token = self.real_token(self.tech)  # password changed
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.tech.set_password('An0ther!pass')
        self.tech.save()
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)

    # ---- 3. SQL injection ----
    def test_attack_03_sql_injection(self):
        users_before = User.objects.count()
        reports_before = Report.objects.count()
        for payload in PAYLOADS:
            for body in ({'identifier': payload, 'password': payload},
                         {'identifier': 'req', 'password': payload},
                         {'identifier': payload, 'password': PASSWORD}):
                response = self.client.post('/api/auth/login', body, format='json')
                self.assertEqual(response.status_code, 400, (body, response.content))
                self.assertNotIn('token', response.json())

        self.client.force_authenticate(self.req)
        for payload in PAYLOADS:
            for url, params in (
                    ('/api/forum/reports', {'search': payload}),
                    ('/api/forum/reports', {'category': payload}),
                    ('/api/forum/counts', {'search': payload}),
                    ('/api/history', {'search': payload}),
                    ('/api/history', {'category': payload})):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 200, (url, payload))
                self.assertEqual(response.json()['total'], 0, (url, payload))

        for path in ('/api/reports/1%20OR%201=1',
                     '/api/work-orders/1%27%20OR%20%271%27=%271'):
            self.assertEqual(self.client.get(path).status_code, 404, path)
        response = self.client.get('/api/conversations', {'reportId': "1' OR '1'='1"})
        self.assertEqual(response.status_code, 400)

        self.client.force_authenticate(self.admin)
        for url, params in (('/api/work-orders', {'technician': "1' OR '1'='1"}),
                            ('/api/forum/reports', {'campus': "1' OR '1'='1"}),
                            ('/api/forum/reports', {'status': "x' OR '1'='1"})):
            self.assertEqual(self.client.get(url, params).status_code, 400, params)

        self.client.force_authenticate(self.req)  # stored literally, never executed
        response = self.client.patch(
            '/api/auth/me', {'fullName': PAYLOADS[1]}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['fullName'], PAYLOADS[1])
        self.assertEqual(User.objects.count(), users_before)
        self.assertEqual(Report.objects.count(), reports_before)

    # ---- 4. a role calling another role's endpoints ----
    def test_attack_04_role_boundaries(self):
        self.client.force_authenticate(self.req)
        for method, url in self.admin_only() + self.staff_only():
            self.assertEqual(self.send(method, url).status_code, 403, (method, url))
        self.client.force_authenticate(self.tech)
        for method, url in self.admin_only():
            self.assertEqual(self.send(method, url).status_code, 403, (method, url))
        self.assertEqual(self.send('post', '/api/reports').status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.send('post', '/api/reports').status_code, 403)
        self.pending.refresh_from_db()
        self.assertEqual((self.pending.status, self.pending.priority), ('pending', None))
        self.assertEqual(WorkOrder.objects.filter(report=self.pending).count(), 0)

    # ---- 5. reading another user's pending or rejected report ----
    def test_attack_05_other_users_reports(self):
        for report in (self.pending, self.rejected):
            url = f'/api/reports/{report.id}'
            for intruder in (self.other, self.stranger, self.tech):
                self.client.force_authenticate(intruder)
                self.assertEqual(self.client.get(url).status_code, 404, (intruder, url))
            self.client.force_authenticate(self.other)
            self.assertEqual(self.client.put(
                url + '/tags', {'tagIds': []}, format='json').status_code, 404)
            self.assertEqual(self.client.post(url + '/revisions', {}).status_code, 404)
            ids = [i['id'] for i in self.client.get(
                '/api/forum/reports', {'pageSize': 100}).json()['items']]
            self.assertNotIn(report.id, ids)
            for owner in (self.req, self.admin):
                self.client.force_authenticate(owner)
                self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/forum/reports', {'scope': 'mine'}).json()['total'], 0)
        # a report on the public forum can be read, but only its author may edit the tags
        self.assertEqual(self.client.put(
            f'/api/reports/{self.forum.id}/tags', {'tagIds': []}, format='json'
        ).status_code, 403)

    # ---- 6. a technician acting on a work order they are not assigned to ----
    def test_attack_06_unassigned_technician(self):
        self.client.force_authenticate(self.stranger)
        url = f'/api/work-orders/{self.wo.id}'
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(
            url + '/status', {'status': 'in_progress'}, format='json').status_code, 404)
        response = self.client.post(url + '/close', {
            'reason': 'attack', 'resolved': 'true', 'files': [upload('proof.png')]},
            format='multipart')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.put(
            url + '/assignments', {'technicianIds': [self.stranger.id]}, format='json'
        ).status_code, 403)
        self.assertEqual(self.client.get('/api/work-orders').json()['total'], 0)
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.status, 'assigned')
        self.assertEqual(self.wo.assignments.filter(unassigned_at__isnull=True).count(), 1)
        self.assertFalse(CompletionRecord.objects.filter(work_order=self.wo).exists())
        self.assertEqual(InMemoryStorage.objects, {})

    # ---- 7. chat access by a non-participant or an administrator ----
    def test_attack_07_chat_access(self):
        self.client.force_authenticate(self.req)
        response = self.client.post('/api/conversations', {
            'reportId': self.forum.id, 'technicianId': self.tech.id}, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        chat = response.json()['id']
        self.client.post(f'/api/conversations/{chat}/messages', {'content': 'secret'}, format='json')

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/conversations').status_code, 403)
        self.assertEqual(self.client.get(f'/api/conversations/{chat}/messages').status_code, 403)
        self.assertEqual(self.client.post(
            f'/api/conversations/{chat}/messages', {'content': 'x'}, format='json'
        ).status_code, 403)

        for intruder in (self.other, self.stranger):
            self.client.force_authenticate(intruder)
            self.assertEqual(
                self.client.get(f'/api/conversations/{chat}/messages').status_code, 404)
            self.assertEqual(self.client.post(
                f'/api/conversations/{chat}/messages', {'content': 'x'}, format='json'
            ).status_code, 404)
            self.assertEqual(self.client.get('/api/conversations').json()['total'], 0)
        self.client.force_authenticate(self.other)  # starting a chat on someone else's report
        self.assertEqual(self.client.post(
            '/api/conversations', {'reportId': self.forum.id, 'technicianId': self.tech.id},
            format='json').status_code, 404)
        self.client.force_authenticate(self.stranger)  # not assigned to that report
        self.assertEqual(self.client.post(
            '/api/conversations', {'reportId': self.forum.id}, format='json').status_code, 404)

    # ---- 8. another user's notifications ----
    def test_attack_08_notifications(self):
        mine = notify(self.req, type=NotificationType.PRIORITY_UPDATED, title='Private')[0]
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/notifications').json()['total'], 0)
        self.assertEqual(self.client.post(f'/api/notifications/{mine.pk}/read').status_code, 404)
        self.assertEqual(self.client.get('/api/header-counts').json()['unreadNotifications'], 0)
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.post(f'/api/notifications/{mine.pk}/read').status_code, 404)
        self.assertIsNone(Notification.objects.get(pk=mine.pk).read_at)

    # ---- 9. privilege escalation ----
    def test_attack_09_privilege_escalation(self):
        self.client.force_authenticate(self.req)
        response = self.client.patch('/api/auth/me', {
            'role': 'ADMINISTRATOR', 'status': 'ACTIVE', 'is_staff': True,
            'is_superuser': True, 'username': 'root'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.req.refresh_from_db()
        self.assertEqual((self.req.role, self.req.username), ('REQUESTER', 'req'))
        self.assertFalse(self.req.is_staff or self.req.is_superuser)
        self.assertEqual(self.client.get('/api/users').status_code, 403)

        response = self.client.post('/api/reports', {
            'title': 'T', 'description': 'D', 'locationId': self.room.id,
            'status': 'approved', 'priority': 'High', 'requesterId': self.other.id,
            'workOrder': 1}, format='multipart')
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual((body['status'], body['priority']), ('pending', None))
        self.assertEqual(body['requesterId'], self.req.id)
        self.assertIsNone(body['workOrder'])

    # ---- 10. file attacks ----
    def test_attack_10_files(self):
        self.client.force_authenticate(self.req)
        before = Report.objects.count()
        spoofed = SimpleUploadedFile(
            'evil.png', b'<?php system($_GET[1]); ?>', content_type='image/png')
        response = self.new_report([spoofed])
        self.assertEqual(response.status_code, 400)
        self.assertIn('files', response.json()['error']['fields'])

        exe = SimpleUploadedFile('invoice.pdf', b'MZ\x90\x00' + b'0' * 100,
                                 content_type='application/pdf')
        self.assertEqual(self.new_report([exe]).status_code, 400)

        big = SimpleUploadedFile(
            'big.png', PNG[:8] + b'0' * (10 * 1024 * 1024 + 1), content_type='image/png')
        response = self.new_report([big])
        self.assertEqual(response.status_code, 400)
        self.assertIn('10 MB', response.json()['error']['fields']['files'][0])

        too_many = [upload(f'{i}.png') for i in range(11)]
        self.assertEqual(self.new_report(too_many).status_code, 400)
        self.assertEqual(Report.objects.count(), before)
        self.assertEqual(InMemoryStorage.objects, {})

        body, content_type = raw_multipart(
            {'title': 'T', 'description': 'D', 'locationId': self.room.id},
            'files', '../../etc/passwd.png', PNG)
        response = self.client.post('/api/reports', data=body, content_type=content_type)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['attachments'][0]['fileName'], 'passwd.png')
        for key in InMemoryStorage.objects:
            self.assertTrue(key.startswith('reports/'))
            self.assertNotIn('..', key)

    def test_attack_10_attachment_link_needs_access_to_the_report(self):
        key = 'reports/hidden.png'
        InMemoryStorage.objects[key] = (b'x', 'image/png')
        Attachment.objects.create(
            report=self.pending, uploaded_by=self.req, file_name='hidden.png',
            file_url=key, file_size=1, attachment_type='image')
        url = f'/api/reports/{self.pending.id}'
        self.client.force_authenticate(self.req)
        link = self.client.get(url).json()['attachments'][0]['url']
        self.assertIn('expires=', link)  # short-lived signed link, never a public path
        for intruder in (self.other, self.stranger):
            self.client.force_authenticate(intruder)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 404)
            self.assertNotIn(b'storage.test', response.content)