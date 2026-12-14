"""NFR-01: query counts must not grow with the number of rows (no N+1)."""
from uuid import uuid4

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.catalog.models import Tag
from apps.chat.models import Conversation, Message
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.reports.factories import (
    MEMORY, make_forum_report, make_location_tree, make_report, make_user)
from apps.reports.models import ModerationRecord, Report, ReportStatus
from apps.workorders.models import (
    CompletionRecord, WorkOrder, WorkOrderAssignment, WorkOrderHistory, WorkOrderStatus)

PAGE = {'pageSize': 100}


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class QueryCountTests(APITestCase):
    SMALL, LARGE = 5, 25

    def setUp(self):
        InMemoryStorage.objects.clear()
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.tech2 = make_user('tech2', UserRole.TECHNICIAN)
        self.room = make_location_tree()[3]
        for name in ('Electrical', 'Mechanical', 'Plumbing'):
            Tag.objects.get_or_create(name=name)
        self.serial = 0

    # ---- row factories ----
    def next_id(self):
        self.serial += 1
        return self.serial

    def attach(self, owner, count):
        rows = []
        for _ in range(count):
            key = f'reports/{uuid4().hex}.png'
            InMemoryStorage.objects[key] = (b'x', 'image/png')
            rows.append(Attachment(
                uploaded_by=self.req, file_name='a.png', file_url=key, file_size=10,
                attachment_type='image', **owner))
        Attachment.objects.bulk_create(rows)

    def forum_report(self, **kwargs):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech, self.tech2],
            tags=['Electrical', 'Plumbing'], title=f'Report {self.next_id()}', **kwargs)
        self.attach({'report': report}, 2)
        return report

    def add_forum(self, count):
        for _ in range(count):
            self.forum_report()

    def add_pending(self, count):
        for _ in range(count):
            report = make_report(
                self.req, self.room, tags=['Electrical'], title=f'Pending {self.next_id()}')
            self.attach({'report': report}, 2)

    def add_closed(self, count):
        for _ in range(count):
            report = make_forum_report(
                self.req, self.room, self.admin, technicians=[self.tech],
                tags=['Electrical'], wo_status=WorkOrderStatus.CLOSED,
                title=f'Closed {self.next_id()}')
            Report.objects.filter(pk=report.pk).update(status=ReportStatus.CLOSED)
            work_order = report.work_order
            WorkOrder.objects.filter(pk=work_order.pk).update(closed_at=timezone.now())
            CompletionRecord.objects.create(
                work_order=work_order, closed_by=self.tech, reason='Fixed', is_resolved=True)

    def add_notifications(self, count):
        for _ in range(count):
            notify(self.req, type=NotificationType.PRIORITY_UPDATED,
                   title=f'Note {self.next_id()}')

    def add_conversations(self, count):
        for _ in range(count):
            report = self.forum_report()
            chat = Conversation.objects.create(
                report=report, requester=self.req, technician=self.tech)
            Message.objects.bulk_create([
                Message(conversation=chat, sender=self.req, content='hello'),
                Message(conversation=chat, sender=self.tech, content='on my way')])

    # ---- measuring ----
    def queries(self, url, user, params=None):
        self.client.force_authenticate(user)
        with CaptureQueriesContext(connection) as context:
            response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200, response.content)
        return response, len(context)

    def check_constant(self, url, user, grow, count_of, params=None, warm=True):
        grow(self.SMALL)
        if warm:
            self.queries(url, user, params)
        first, small = self.queries(url, user, params)
        self.assertEqual(count_of(first.json()), self.SMALL, 'the endpoint did not return the rows')
        grow(self.LARGE - self.SMALL)
        second, large = self.queries(url, user, params)
        self.assertEqual(count_of(second.json()), self.LARGE)
        self.assertEqual(
            small, large,
            f'{url}: {small} queries for {self.SMALL} rows but {large} for {self.LARGE} (N+1)')

    # ---- lists ----
    def test_forum_list(self):
        self.check_constant('/api/forum/reports', self.req, self.add_forum,
                            lambda b: b['total'], PAGE)

    def test_forum_counts(self):
        self.check_constant('/api/forum/counts', self.req, self.add_forum,
                            lambda b: b['total'])

    def test_forum_locations(self):
        self.check_constant('/api/forum/locations', self.req, self.add_forum,
                            lambda b: sum(i['count'] for i in b))

    def test_moderation_queue(self):
        self.check_constant('/api/moderation/reports', self.admin, self.add_pending,
                            lambda b: b['total'], PAGE)

    def test_checklist_as_technician(self):
        self.check_constant('/api/work-orders', self.tech, self.add_forum,
                            lambda b: b['total'], PAGE)

    def test_checklist_as_administrator(self):
        self.check_constant('/api/work-orders', self.admin, self.add_forum,
                            lambda b: b['total'], PAGE)

    def test_history(self):
        self.check_constant('/api/history', self.req, self.add_closed,
                            lambda b: b['total'], PAGE)

    def test_history_counts(self):
        self.check_constant('/api/history/counts', self.req, self.add_closed,
                            lambda b: b['all'])

    def test_notifications(self):
        self.check_constant('/api/notifications', self.req, self.add_notifications,
                            lambda b: b['total'], PAGE)

    def test_conversations(self):
        self.check_constant('/api/conversations', self.req, self.add_conversations,
                            lambda b: b['total'], PAGE)

    def test_header_counts(self):
        self.check_constant('/api/header-counts', self.admin, self.add_pending,
                            lambda b: b['pendingReviews'])

    def test_messages_in_one_chat(self):
        report = self.forum_report()
        chat = Conversation.objects.create(
            report=report, requester=self.req, technician=self.tech)

        def grow(count):
            Message.objects.bulk_create([
                Message(conversation=chat, sender=self.tech, content=f'm{self.next_id()}')
                for _ in range(count)])

        # no warm-up: reading marks the messages as read, so every call needs unread ones
        self.check_constant(f'/api/conversations/{chat.id}/messages', self.req, grow,
                            lambda b: len(b['items']), {'limit': 100}, warm=False)

    # ---- details: one object with many related rows ----
    def detail_world(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech],
            tags=['Electrical'], title='Detail')
        work_order = report.work_order

        def grow(count):
            self.attach({'report': report}, count)
            WorkOrderHistory.objects.bulk_create([
                WorkOrderHistory(work_order=work_order, updated_by=self.admin,
                                 previous_status='assigned', new_status='in_progress')
                for _ in range(count)])
            ModerationRecord.objects.bulk_create([
                ModerationRecord(report=report, administrator=self.admin, action='approved')
                for _ in range(count)])
            extra = [User.objects.create(
                username=f'extra{self.next_id()}', email=f'extra{self.serial}@example.com',
                full_name='Extra', role=UserRole.TECHNICIAN) for _ in range(count)]
            WorkOrderAssignment.objects.bulk_create([
                WorkOrderAssignment(work_order=work_order, technician=t, assigned_by=self.admin)
                for t in extra])

        return report, work_order, grow

    def test_report_detail(self):
        report, _, grow = self.detail_world()
        self.check_constant(f'/api/reports/{report.id}', self.admin, grow,
                            lambda b: len(b['attachments']))

    def test_work_order_detail(self):
        _, work_order, grow = self.detail_world()
        self.check_constant(f'/api/work-orders/{work_order.id}', self.admin, grow,
                            lambda b: len(b['attachments']))