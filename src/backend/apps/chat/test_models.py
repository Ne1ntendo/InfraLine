from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from apps.accounts.models import UserRole
from apps.reports.factories import make_forum_report, make_location_tree, make_user

from .models import Conversation, Message


class ChatModelTests(TestCase):
    def setUp(self):
        admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.room = make_location_tree()[3]
        self.report = make_forum_report(
            self.req, self.room, admin, technicians=[self.tech])
        self.chat = Conversation.objects.create(
            report=self.report, requester=self.req, technician=self.tech)

    def test_one_chat_per_report_and_technician(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(
                report=self.report, requester=self.req, technician=self.tech)

    def test_the_two_participants_must_differ(self):
        other = make_forum_report(self.req, self.room, self.req, technicians=[])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(report=other, requester=self.req,
                                        technician=self.req)

    def test_blank_messages_are_refused_by_the_database(self):
        for content in ('', '   '):  # like PA3, trim() removes spaces
            with self.assertRaises(IntegrityError), transaction.atomic():
                Message.objects.create(
                    conversation=self.chat, sender=self.req, content=content)

    def test_nothing_is_hard_deleted(self):
        message = Message.objects.create(
            conversation=self.chat, sender=self.req, content='hi')
        message.delete()
        self.chat.delete()
        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertIsNotNone(Message.objects.get().deleted_at)
        self.assertIsNotNone(Conversation.objects.get().deleted_at)
        Conversation.objects.all().delete()  # queryset delete archives too
        self.assertEqual(Conversation.objects.count(), 1)

    def test_users_with_chats_cannot_be_deleted(self):
        with self.assertRaises(ProtectedError):
            self.tech.delete()
