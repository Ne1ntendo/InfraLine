from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.reports.factories import make_location_tree, make_report, make_user

from .models import NotificationType
from .services import notify


class NotificationApiTests(APITestCase):
    def setUp(self):
        self.a = make_user('a')
        self.b = make_user('b')
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        kind = NotificationType.PRIORITY_UPDATED
        self.mine = notify(self.a, type=kind, title='Mine')[0]
        self.theirs = notify(self.b, type=kind, title='Theirs')[0]
        self.client.force_authenticate(self.a)

    def read(self, pk):
        return self.client.post(f'/api/notifications/{pk}/read')

    def test_login_is_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/notifications').status_code, 401)
        self.assertEqual(self.client.get('/api/header-counts').status_code, 401)
        self.assertEqual(self.read(self.mine.pk).status_code, 401)

    def test_only_your_own_are_listed_and_readable(self):
        items = self.client.get('/api/notifications').json()['items']
        self.assertEqual([i['title'] for i in items], ['Mine'])
        self.assertEqual(self.read(self.theirs.pk).status_code, 404)
        self.theirs.refresh_from_db()
        self.assertIsNone(self.theirs.read_at)

    def test_reading_twice_keeps_the_first_time(self):
        first = self.read(self.mine.pk).json()
        self.assertTrue(first['isRead'])
        self.assertEqual(self.read(self.mine.pk).json()['readAt'], first['readAt'])
        unread = self.client.get('/api/notifications?unread=true').json()
        self.assertEqual(unread['total'], 0)
        self.assertEqual(
            self.client.get('/api/notifications?unread=yes').status_code, 400)

    def test_read_all_marks_only_your_own_and_keeps_earlier_times(self):
        first = self.read(self.mine.pk).json()['readAt']
        notify(self.a, type=NotificationType.PRIORITY_UPDATED, title='Second')
        response = self.client.post('/api/notifications/read-all')
        self.assertEqual((response.status_code, response.json()), (200, {'marked': 1}))
        items = self.client.get('/api/notifications').json()['items']
        self.assertTrue(all(i['isRead'] for i in items))
        self.assertEqual(items[-1]['readAt'], first)
        self.theirs.refresh_from_db()
        self.assertIsNone(self.theirs.read_at)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post('/api/notifications/read-all').status_code, 401)

    def test_header_counts(self):
        make_report(self.a, make_location_tree()[3])
        self.assertEqual(self.client.get('/api/header-counts').json(),
                         {'unreadNotifications': 1, 'pendingReviews': 0, 'unreadMessages': 0})
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/header-counts').json(),
                         {'unreadNotifications': 0, 'pendingReviews': 1, 'unreadMessages': 0})