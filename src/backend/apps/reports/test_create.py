from unittest import mock

from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.catalog.models import Tag
from apps.files import services as file_services
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage

from .factories import MEMORY, PDF, PNG, make_location_tree, make_user, upload
from .models import Report


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class CreateReportTests(APITestCase):
    def setUp(self):
        InMemoryStorage.objects.clear()
        self.addCleanup(InMemoryStorage.objects.clear)
        file_services.register_usage_provider(file_services.database_usage)
        self.requester = make_user('req')
        self.campus, self.block, self.floor, self.room = make_location_tree()
        self.electrical = Tag.objects.get(name='Electrical')
        self.mechanical = Tag.objects.get(name='Mechanical')
        self.client.force_authenticate(self.requester)

    def data(self, **overrides):
        data = {'title': 'Projector broken', 'description': 'No picture.',
                'locationId': self.room.id}
        data.update(overrides)
        return data

    def post(self, data):
        return self.client.post('/api/reports', data, format='multipart')

    def errors(self, response):
        self.assertEqual(response.status_code, 400)
        return response.json()['error']['fields']

    def test_creates_a_pending_report_with_tags_and_files(self):
        response = self.post(self.data(
            tagIds=[self.electrical.id, self.mechanical.id],
            files=[upload('a.png'), upload('b.pdf', PDF)]))
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body['status'], 'pending')
        self.assertIsNone(body['priority'])
        self.assertIsNone(body['workOrderStatus'])
        self.assertEqual(body['tags'], ['Electrical', 'Mechanical'])
        self.assertEqual(body['photoCount'], 2)
        self.assertEqual(body['requesterId'], self.requester.id)
        self.assertEqual(body['location']['room'], 'A.301')
        self.assertEqual(body['location']['campus'], 'Nguyen Van Cu')
        self.assertEqual(len(body['attachments']), 2)
        self.assertTrue(body['attachments'][0]['url'].startswith('https://storage.test/'))
        self.assertEqual(Report.objects.count(), 1)
        self.assertEqual(Attachment.objects.count(), 2)
        self.assertEqual(len(InMemoryStorage.objects), 2)

    def test_tags_and_files_are_optional_and_location_can_stop_at_a_floor(self):
        response = self.post(self.data(locationId=self.floor.id))
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.json()['location']['room'])
        self.assertEqual(response.json()['location']['floor'], 'Floor 3')

    def test_only_requesters_can_create(self):
        for role in (UserRole.TECHNICIAN, UserRole.ADMINISTRATOR):
            self.client.force_authenticate(make_user(f'u_{role.lower()}', role))
            self.assertEqual(self.post(self.data()).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.post(self.data()).status_code, 401)
        self.assertEqual(Report.objects.count(), 0)

    def test_empty_form_gets_the_screen_messages(self):
        fields = self.errors(self.post({}))
        self.assertEqual(fields['title'], ['Please enter a title.'])
        self.assertEqual(fields['description'], ['Please enter a description.'])
        self.assertEqual(fields['locationId'], ['Please select a location.'])

    def test_whitespace_only_title_is_blank(self):
        fields = self.errors(self.post(self.data(title='   ')))
        self.assertEqual(fields['title'], ['Please enter a title.'])

    def test_length_limits(self):
        self.assertEqual(self.post(self.data(title='t' * 255, description='d' * 2000))
                         .status_code, 201)
        fields = self.errors(self.post(self.data(title='t' * 256, description='d' * 2001)))
        self.assertEqual(fields['title'], ['The title is too long (max 255 characters).'])
        self.assertEqual(fields['description'],
                         ['The description is too long (max 2,000 characters).'])

    def test_unknown_or_inactive_location_is_rejected(self):
        self.assertIn('locationId', self.errors(self.post(self.data(locationId=99999))))
        self.campus.is_active = False
        self.campus.save()  # the room is now unselectable because its campus is inactive
        self.assertIn('locationId', self.errors(self.post(self.data())))

    def test_unknown_tag_is_rejected(self):
        self.assertIn('tagIds', self.errors(self.post(self.data(tagIds=[99999]))))

    def test_field_and_file_errors_come_back_together(self):
        fields = self.errors(self.post(
            self.data(title='', files=[upload('virus.exe', b'MZ')])))
        self.assertIn('title', fields)
        self.assertEqual(fields['files'], ['virus.exe is not a JPG, PNG or PDF file.'])
        self.assertEqual(InMemoryStorage.objects, {})

    @override_settings(MAX_FILES_PER_REPORT=2)
    def test_too_many_files(self):
        fields = self.errors(self.post(
            self.data(files=[upload(f'{i}.png') for i in range(3)])))
        self.assertEqual(fields['files'], ['You can attach at most 2 files.'])

    def test_failure_while_saving_removes_the_uploads(self):
        with mock.patch('apps.reports.services.attach_files', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.post(self.data(files=[upload('a.png')]))
        self.assertEqual(Report.objects.count(), 0)
        self.assertEqual(Attachment.objects.count(), 0)
        self.assertEqual(InMemoryStorage.objects, {})

    @override_settings(TOTAL_STORAGE_QUOTA_BYTES=10)
    def test_full_storage_is_507_and_saves_nothing(self):
        response = self.post(self.data(files=[upload('a.png')]))
        self.assertEqual(response.status_code, 507)
        self.assertEqual(Report.objects.count(), 0)

    def test_saved_attachments_count_towards_the_quota(self):
        self.post(self.data(files=[upload('a.png'), upload('b.pdf', PDF)]))
        self.assertEqual(file_services.get_total_usage(), len(PNG) + len(PDF))