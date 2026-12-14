from unittest import mock

from django.test import override_settings
from rest_framework.test import APITransactionTestCase

from apps.accounts.models import UserRole
from apps.files.storage import InMemoryStorage
from apps.notifications.email_client import (
    Email, EmailSendError, InMemoryEmailClient, MailjetClient)
from apps.notifications.models import EmailLog
from apps.reports.factories import (
    MEMORY, PNG, make_forum_report, make_location_tree, make_user, upload)

from . import emails, services
from .models import WorkOrderStatus


# A transaction test case, so on_commit() really runs.
@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class ClosureEmailTests(APITransactionTestCase):
    def setUp(self):
        InMemoryStorage.objects.clear()
        InMemoryEmailClient.outbox.clear()
        InMemoryEmailClient.fail = False
        self.requester = make_user('req')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        admin = make_user('boss', UserRole.ADMINISTRATOR)
        report = make_forum_report(
            self.requester, make_location_tree()[3], admin,
            technicians=[self.tech], title='Projector')
        self.work_order = report.work_order
        self.client.force_authenticate(self.tech)

    def close(self, resolved='true'):
        return self.client.post(
            f'/api/work-orders/{self.work_order.pk}/close',
            {'reason': 'Replaced the lamp', 'resolved': resolved,
             'files': [upload('proof.png')]}, format='multipart')

    def test_requester_gets_the_evidence(self):
        response = self.close()
        self.assertEqual(response.json()['emailStatus'], 'sent')
        [email] = InMemoryEmailClient.outbox
        self.assertEqual(email.to_email, self.requester.email)
        self.assertTrue(email.subject.endswith('- resolved'))
        for text in ('Projector', 'A.301', 'Tech', 'Replaced the lamp'):
            self.assertIn(text, email.text)
        self.assertEqual(email.attachments, (('proof.png', 'image/png', PNG),))
        self.assertIsNotNone(EmailLog.objects.get().sent_at)

    def test_unresolved_is_marked(self):
        self.close(resolved='false')
        self.assertTrue(
            InMemoryEmailClient.outbox[0].subject.endswith('- not resolved'))

    def test_large_files_are_sent_as_links(self):
        with mock.patch.object(emails, 'MAX_ATTACHMENT_BYTES', 10):
            self.close()
        [email] = InMemoryEmailClient.outbox
        self.assertEqual(email.attachments, ())
        self.assertIn('https://storage.test/evidence/', email.text)
        self.assertIn('expires=604800', email.text)

    def test_a_failed_email_keeps_the_closure_and_files(self):
        InMemoryEmailClient.fail = True
        with self.assertLogs('apps.notifications.services', 'ERROR'):
            response = self.close()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['emailStatus'], 'failed')
        self.work_order.refresh_from_db()
        self.assertEqual(self.work_order.status, WorkOrderStatus.CLOSED)
        self.assertEqual(len(InMemoryStorage.objects), 1)
        self.assertIn('Simulated', EmailLog.objects.get().error_message)

    def test_a_rolled_back_closure_sends_nothing(self):
        def queue_then_fail(**kwargs):
            emails.queue_closure_email(**kwargs)
            raise RuntimeError('boom')

        with mock.patch.object(services, 'queue_closure_email', queue_then_fail):
            with self.assertRaises(RuntimeError):
                services.close_work_order(
                    work_order_id=self.work_order.pk, actor=self.tech,
                    reason='Done', resolved=True, files=[upload('proof.png')])
        self.assertEqual(InMemoryEmailClient.outbox, [])
        self.assertFalse(EmailLog.objects.exists())

    @override_settings(MAILJET_API_KEY='k', MAILJET_SECRET_KEY='s',
                       MAILJET_SENDER_EMAIL='noreply@example.com')
    def test_mailjet_errors_are_reported(self):
        with mock.patch('apps.notifications.email_client.requests.post') as post:
            post.return_value = mock.Mock(ok=False, status_code=401, text='no')
            with self.assertRaises(EmailSendError):
                MailjetClient().send(Email('a@example.com', 'A', 'S', 'T'))
        self.assertEqual(post.call_args.kwargs['timeout'], MailjetClient.TIMEOUT)