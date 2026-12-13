from django.test import TestCase

from apps.accounts.models import UserRole
from apps.reports.factories import make_location_tree, make_report, make_user

from .models import Notification, NotificationType
from .services import notify, notify_many


class NotifyTests(TestCase):
    def setUp(self):
        self.a = make_user('a')
        self.b = make_user('b', UserRole.TECHNICIAN)
        self.report = make_report(self.a, make_location_tree()[3])

    def test_one_row_per_distinct_recipient_and_none_is_skipped(self):
        notify_many([self.a, self.b, self.a, None],
                    type=NotificationType.REPORT_APPROVED, title='Hi', report=self.report)
        self.assertEqual(Notification.objects.count(), 2)
        row = Notification.objects.get(recipient=self.a)
        self.assertEqual((row.title, row.report_id, row.read_at), ('Hi', self.report.id, None))

    def test_notify_single(self):
        notify(self.b, type=NotificationType.PRIORITY_UPDATED, title='P', content='c')
        self.assertEqual(Notification.objects.get().content, 'c')