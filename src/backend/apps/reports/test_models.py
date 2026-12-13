from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from apps.accounts.models import UserRole
from apps.catalog.models import Tag
from apps.files.models import Attachment

from .factories import make_forum_report, make_location_tree, make_report, make_user
from .models import Report, ReportRevision, ReportTag


class ModelTestCase(TestCase):
    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.requester = make_user('req')
        *_, self.room = make_location_tree()


class SoftDeleteTests(ModelTestCase):
    def test_instance_delete_archives_instead_of_removing(self):
        report = make_report(self.requester, self.room)
        report.delete()
        report.refresh_from_db()
        self.assertIsNotNone(report.deleted_at)
        self.assertTrue(Report.objects.filter(pk=report.pk).exists())
        self.assertFalse(Report.objects.alive().filter(pk=report.pk).exists())

    def test_queryset_delete_archives(self):
        make_report(self.requester, self.room)
        Report.objects.all().delete()
        self.assertEqual(Report.objects.count(), 1)
        self.assertEqual(Report.objects.alive().count(), 0)

    def test_work_order_delete_archives(self):
        report = make_forum_report(self.requester, self.room, self.admin)
        work_order = report.work_order
        work_order.delete()
        work_order.refresh_from_db()
        self.assertIsNotNone(work_order.deleted_at)


class ConstraintTests(ModelTestCase):
    def attachment(self, **owner):
        return Attachment(
            uploaded_by=self.requester, file_name='a.png', file_url='k',
            file_size=10, attachment_type='image', **owner)

    def test_attachment_needs_exactly_one_owner(self):
        report = make_report(self.requester, self.room)
        revision = ReportRevision.objects.create(
            report=report, edited_by=self.requester, title='t', description='d',
            location=self.room, revision_number=1)
        for owner in ({}, {'report': report, 'revision': revision}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                self.attachment(**owner).save()
        self.attachment(report=report).save()
        self.attachment(revision=revision).save()

    def test_attachment_size_limits(self):
        report = make_report(self.requester, self.room)
        for size in (0, 10 * 1024 * 1024 + 1):
            attachment = self.attachment(report=report)
            attachment.file_size = size
            with self.assertRaises(IntegrityError), transaction.atomic():
                attachment.save()

    def test_invalid_priority_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_report(self.requester, self.room, priority='Urgent')

    def test_tag_cannot_be_added_twice(self):
        report = make_report(self.requester, self.room)
        tag = Tag.objects.get(name='Electrical')
        ReportTag.objects.create(report=report, tag=tag)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReportTag.objects.create(report=report, tag=tag)

    def test_revision_numbers(self):
        report = make_report(self.requester, self.room)
        fields = dict(report=report, edited_by=self.requester, title='t',
                      description='d', location=self.room)
        ReportRevision.objects.create(revision_number=1, **fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReportRevision.objects.create(revision_number=1, **fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReportRevision.objects.create(revision_number=0, **fields)

    def test_parents_are_protected(self):
        make_report(self.requester, self.room)
        with self.assertRaises(ProtectedError):
            self.room.delete()
        with self.assertRaises(ProtectedError):
            self.requester.delete()