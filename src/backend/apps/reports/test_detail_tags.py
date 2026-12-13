from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.catalog.models import Tag
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage
from apps.workorders.models import WorkOrderStatus

from .factories import (
    MEMORY, make_forum_report, make_location_tree, make_report, make_user)
from .models import ReportStatus


@override_settings(FILE_STORAGE_BACKEND=MEMORY, SIGNED_URL_TTL_SECONDS=600)
class AccessTestCase(APITestCase):
    def setUp(self):
        InMemoryStorage.objects.clear()
        self.addCleanup(InMemoryStorage.objects.clear)
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.author = make_user('author')
        self.other = make_user('other')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        *_, self.room = make_location_tree()
        self.pending = make_report(self.author, self.room, tags=['Electrical'])
        self.live = make_forum_report(self.author, self.room, self.admin)

    def get(self, user, report):
        self.client.force_authenticate(user)
        return self.client.get(f'/api/reports/{report.id}')

    def put_tags(self, user, report, ids):
        self.client.force_authenticate(user)
        return self.client.put(
            f'/api/reports/{report.id}/tags', {'tagIds': ids}, format='json')

    def tag_id(self, name):
        return Tag.objects.get(name=name).id


class DetailTests(AccessTestCase):
    def test_login_is_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f'/api/reports/{self.pending.id}').status_code, 401)

    def test_a_pending_report_is_private(self):
        self.assertEqual(self.get(self.author, self.pending).status_code, 200)
        self.assertEqual(self.get(self.admin, self.pending).status_code, 200)
        self.assertEqual(self.get(self.other, self.pending).status_code, 404)
        self.assertEqual(self.get(self.tech, self.pending).status_code, 404)

    def test_a_forum_report_is_visible_to_everyone(self):
        for user in (self.author, self.other, self.tech, self.admin):
            response = self.get(user, self.live)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['workOrderStatus'], 'assigned')
            self.assertEqual(response.json()['priority'], 'Medium')

    def test_a_halted_or_closed_report_leaves_everyone_but_author_and_admin(self):
        halted = make_forum_report(
            self.author, self.room, self.admin, wo_status=WorkOrderStatus.HALTED)
        self.assertEqual(self.get(self.other, halted).status_code, 404)
        self.assertEqual(self.get(self.author, halted).status_code, 200)
        self.assertEqual(self.get(self.admin, halted).status_code, 200)

    def test_a_deleted_report_is_hidden_from_everyone(self):
        self.pending.delete()
        self.assertEqual(self.get(self.admin, self.pending).status_code, 404)
        self.assertEqual(self.get(self.author, self.pending).status_code, 404)

    def test_unknown_report_has_the_standard_error_body(self):
        response = self.client.get('/api/reports/99999')
        self.client.force_authenticate(self.admin)
        response = self.client.get('/api/reports/99999')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error']['code'], 'not_found')

    def test_payload_matches_the_frontend_mock_shape(self):
        body = self.get(self.author, self.pending).json()
        for key in ('id', 'title', 'description', 'requesterId', 'tags', 'location',
                    'createdAt', 'isUpdated', 'status', 'priority', 'workOrderStatus',
                    'technicianIds', 'photoCount'):
            self.assertIn(key, body)
        self.assertEqual(
            set(body['location']) & {'campus', 'block', 'floor', 'room'},
            {'campus', 'block', 'floor', 'room'})
        self.assertEqual(body['tags'], ['Electrical'])
        self.assertFalse(body['isUpdated'])

    def test_attachments_get_signed_urls_and_a_bad_one_does_not_break_the_page(self):
        InMemoryStorage.objects['reports/2026/12/a.png'] = (b'x', 'image/png')
        for name, key in (('a.png', 'reports/2026/12/a.png'),
                          ('lost.png', 'reports/2026/12/lost.png')):
            Attachment.objects.create(
                report=self.pending, uploaded_by=self.author, file_name=name,
                file_url=key, file_size=1, attachment_type='image')
        body = self.get(self.author, self.pending).json()
        self.assertEqual(body['photoCount'], 2)
        self.assertEqual(body['attachments'][0]['url'],
                         'https://storage.test/reports/2026/12/a.png?expires=600')
        self.assertIsNone(body['attachments'][1]['url'])


class TagTests(AccessTestCase):
    def test_author_sets_and_clears_tags_while_pending(self):
        response = self.put_tags(
            self.author, self.pending, [self.tag_id('Plumbing'), self.tag_id('Other')])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['tags'], ['Plumbing', 'Other'])
        self.assertEqual(self.put_tags(self.author, self.pending, []).json()['tags'], [])

    def test_replacing_keeps_tags_that_stay(self):
        electrical, plumbing = self.tag_id('Electrical'), self.tag_id('Plumbing')
        response = self.put_tags(self.author, self.pending, [electrical, plumbing])
        self.assertEqual(sorted(response.json()['tagIds']), sorted([electrical, plumbing]))
        response = self.put_tags(self.author, self.pending, [plumbing])
        self.assertEqual(response.json()['tagIds'], [plumbing])

    def test_author_cannot_change_tags_after_approval(self):
        response = self.put_tags(self.author, self.live, [self.tag_id('Plumbing')])
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['code'], 'report_not_editable')

    def test_administrator_can_change_tags_of_a_pending_or_approved_report(self):
        for report in (self.pending, self.live):
            response = self.put_tags(self.admin, report, [self.tag_id('Furniture')])
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['tags'], ['Furniture'])

    def test_administrator_cannot_edit_a_rejected_report(self):
        rejected = make_report(self.author, self.room, status=ReportStatus.REJECTED)
        self.assertEqual(self.put_tags(self.admin, rejected, []).status_code, 409)

    def test_others_are_refused(self):
        self.assertEqual(self.put_tags(self.other, self.live, []).status_code, 403)
        self.assertEqual(self.put_tags(self.tech, self.live, []).status_code, 403)
        # a hidden report stays hidden
        self.assertEqual(self.put_tags(self.other, self.pending, []).status_code, 404)

    def test_bad_input(self):
        self.assertEqual(
            self.put_tags(self.author, self.pending, [99999]).status_code, 400)
        self.client.force_authenticate(self.author)
        response = self.client.put(
            f'/api/reports/{self.pending.id}/tags', {}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_login_is_required(self):
        self.client.force_authenticate(None)
        response = self.client.put(
            f'/api/reports/{self.pending.id}/tags', {'tagIds': []}, format='json')
        self.assertEqual(response.status_code, 401)