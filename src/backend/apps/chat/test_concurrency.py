from threading import Barrier, Thread

from django.db import connection
from django.test import TransactionTestCase, skipUnlessDBFeature

from apps.accounts.models import UserRole
from apps.reports.factories import make_forum_report, make_location_tree, make_user
from apps.workorders import services as wo_services

from .exceptions import ConversationReadOnly
from .models import Conversation, Message
from .services import send_message, start_conversation


def run_together(*jobs):
    """Run the jobs at the same moment in separate threads; return what each gave."""
    barrier, results = Barrier(len(jobs), timeout=30), []

    def run(job):
        try:
            barrier.wait()
            results.append(job())
        except Exception as exc:  # surfaced in the assertions
            results.append(exc)
        finally:
            connection.close()  # each thread has its own connection

    threads = [Thread(target=run, args=(job,)) for job in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results


@skipUnlessDBFeature('has_select_for_update')  # PostgreSQL; SQLite has no row locks
class ConcurrentChatTests(TransactionTestCase):
    serialized_rollback = True  # put the seeded tags back after the flush

    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.report = make_forum_report(
            self.req, make_location_tree()[3], self.admin, technicians=[self.tech])

    def test_both_participants_starting_at_once_create_one_chat(self):
        results = run_together(
            lambda: start_conversation(
                actor=self.req, report_id=self.report.id, technician_id=self.tech.id),
            lambda: start_conversation(actor=self.tech, report_id=self.report.id))
        self.assertTrue(all(isinstance(r, tuple) for r in results), results)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(sorted(created for _, created in results), [False, True])

    def test_a_message_cannot_slip_in_while_the_work_order_closes(self):
        chat, _ = start_conversation(
            actor=self.req, report_id=self.report.id, technician_id=self.tech.id)
        results = run_together(
            lambda: send_message(actor=self.req, conversation_id=chat.id, content='hi'),
            lambda: wo_services.close_work_order(
                work_order_id=self.report.work_order.id, actor=self.tech,
                reason='Done', resolved=False))
        errors = [r for r in results if isinstance(r, Exception)]
        self.assertTrue(all(isinstance(e, ConversationReadOnly) for e in errors), results)
        closed_at = self.report.work_order.__class__.objects.get(
            pk=self.report.work_order.pk).closed_at
        self.assertIsNotNone(closed_at)
        # Either the message was saved before the close, or it was refused; never after.
        for message in Message.objects.all():
            self.assertLess(message.sent_at, closed_at)
