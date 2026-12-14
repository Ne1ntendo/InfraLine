"""NFR-06: every delete attempt archives, nothing is lost (ISO 55001)."""
from django.contrib import admin
from django.db import models, transaction
from django.db.models import ProtectedError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.chat.models import Conversation, Message
from apps.common.models import SoftDeleteModel
from apps.files.models import Attachment
from apps.reports.factories import MEMORY, make_report, upload
from apps.reports.models import Report
from apps.workorders.models import CompletionRecord, WorkOrder

from .testing import World, app_models, row_counts


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class DeleteRouteTests(World, APITestCase):
    def setUp(self):
        self.build_world()

    def test_no_route_deletes_anything(self):
        self.attempt_all_deletes()

    def test_forty_posts_cannot_be_deleted(self):  # NFR-06: "under 40 recorded posts"
        for i in range(40):
            make_report(self.req, self.room, title=f'Post {i}')
        before = row_counts()
        ids = list(Report.objects.values_list('pk', flat=True))
        for user in (self.admin, self.req, self.other, None):
            self.client.force_authenticate(user)
            for pk in ids:
                response = self.client.delete(f'/api/reports/{pk}')
                self.assertIn(response.status_code, self.ALLOWED_DELETE_STATUSES)
        self.assertEqual(row_counts(), before)
        self.assertEqual(Report.objects.alive().count(), len(ids))


class AdminDeleteTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            'root', 'root@example.com', 'Passw0rd!', full_name='Root')
        self.client.force_login(self.superuser)

    def registered(self):
        return [(model, model_admin) for model, model_admin in admin.site._registry.items()
                if model.__module__.startswith('apps.')]

    def test_delete_pages_are_refused_for_every_model(self):
        self.assertGreaterEqual(len(self.registered()), 10)
        for model, _ in self.registered():
            url = reverse(
                f'admin:{model._meta.app_label}_{model._meta.model_name}_delete', args=[1])
            with self.subTest(model=model._meta.label):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, {'post': 'yes'}).status_code, 403)

    def test_bulk_delete_action_is_absent(self):
        request = RequestFactory().get('/')
        request.user = self.superuser
        for model, model_admin in self.registered():
            with self.subTest(model=model._meta.label):
                self.assertFalse(model_admin.has_delete_permission(request))
                self.assertNotIn('delete_selected', model_admin.get_actions(request))

    def test_posting_the_bulk_action_deletes_nothing(self):
        user = User.objects.create_user('x', 'x@example.com', 'Passw0rd!', full_name='X')
        from apps.catalog.models import Location
        report = make_report(user, Location.objects.create(name='Campus'))
        response = self.client.post(reverse('admin:reports_report_changelist'), {
            'action': 'delete_selected', '_selected_action': [report.pk]})
        self.assertEqual(response.status_code, 200)  # form error, not a redirect
        self.assertTrue(Report._base_manager.filter(pk=report.pk).exists())
        self.assertIsNone(Report._base_manager.get(pk=report.pk).deleted_at)


class SoftDeleteTests(World, TestCase):
    def setUp(self):
        self.build_world()
        attachment = Attachment.objects.create(
            report=self.forum, uploaded_by=self.req, file_name='a.png',
            file_url='reports/a.png', file_size=10, attachment_type='image')
        conversation = Conversation.objects.create(
            report=self.forum, requester=self.req, technician=self.tech)
        message = Message.objects.create(
            conversation=conversation, sender=self.req, content='hi')
        self.instances = {
            Report: self.forum, WorkOrder: self.wo, Attachment: attachment,
            Conversation: conversation, Message: message}

    def test_every_soft_delete_model_has_an_instance_here(self):
        soft = {m for m in app_models() if issubclass(m, SoftDeleteModel)}
        self.assertEqual(soft, set(self.instances), 'Add the new model to setUp().')

    def test_instance_delete_archives(self):
        for model, instance in self.instances.items():
            with self.subTest(model=model.__name__):
                before = model._base_manager.count()
                instance.delete()
                self.assertEqual(model._base_manager.count(), before)
                self.assertIsNotNone(model._base_manager.get(pk=instance.pk).deleted_at)

    def test_queryset_delete_archives(self):
        for model, instance in self.instances.items():
            with self.subTest(model=model.__name__):
                before = model._base_manager.count()
                model.objects.filter(pk=instance.pk).delete()
                self.assertEqual(model._base_manager.count(), before)
                self.assertIsNotNone(model._base_manager.get(pk=instance.pk).deleted_at)
                self.assertFalse(model.objects.alive().filter(pk=instance.pk).exists())

    def test_hard_delete_is_blocked_for_records_with_history(self):
        for obj in (self.req, self.room, self.forum, self.wo):
            with self.subTest(obj=repr(obj)):
                with self.assertRaises(ProtectedError), transaction.atomic():
                    models.Model.delete(obj)  # skips the soft-delete override
        with self.assertRaises(ProtectedError), transaction.atomic():
            models.QuerySet.delete(Report.objects.filter(pk=self.forum.pk))


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class ClosedWorkOrderSurvivesTests(World, APITestCase):
    def setUp(self):
        self.build_world()

    def test_closed_work_order_survives_every_delete_attempt(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f'/api/reports/{self.pending.id}/approve',
            {'priority': 'High', 'technicianIds': [self.tech.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        work_order = WorkOrder.objects.get(report=self.pending)

        self.client.force_authenticate(self.tech)
        response = self.client.post(
            f'/api/work-orders/{work_order.id}/close',
            {'reason': 'Replaced the lamp', 'resolved': 'true',
             'files': [upload('proof.png')]}, format='multipart')
        self.assertEqual(response.status_code, 200, response.content)

        self.attempt_all_deletes()

        work_order.refresh_from_db()
        self.pending.refresh_from_db()
        self.assertEqual(work_order.status, 'closed')
        self.assertIsNone(work_order.deleted_at)
        self.assertIsNone(self.pending.deleted_at)
        self.assertEqual(self.pending.status, 'closed')
        self.assertTrue(CompletionRecord.objects.filter(work_order=work_order).exists())

        self.client.force_authenticate(self.req)
        items = self.client.get('/api/history', {'pageSize': 100}).json()['items']
        item = next(i for i in items if i['id'] == work_order.id)
        self.assertEqual(item['closedBy']['id'], self.tech.id)
        self.assertIsNotNone(item['closedAt'])
        self.assertTrue(item['resolved'])

        self.client.force_authenticate(self.admin)
        closure = self.client.get(f'/api/work-orders/{work_order.id}').json()['closure']
        self.assertEqual(closure['reason'], 'Replaced the lamp')
        self.assertEqual(closure['closedBy']['id'], self.tech.id)
        self.assertEqual(len(closure['attachments']), 1)