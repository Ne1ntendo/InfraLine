from datetime import timedelta
from unittest import mock

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.catalog.models import Location
from apps.files.exceptions import StorageUnavailable
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage
from apps.workorders.models import WorkOrder, WorkOrderAssignment, WorkOrderStatus

from .factories import MEMORY, make_forum_report, make_location_tree, make_report, make_user
from .models import Report, ReportStatus

SUMMARY_KEYS = {
    'id', 'title', 'description', 'requesterId', 'requester', 'tags', 'tagIds',
    'location', 'createdAt', 'isUpdated', 'isEdited', 'pendingTitle', 'status', 'priority',
    'workOrderStatus', 'technicianIds', 'technicians', 'photoCount', 'thumbnailUrl'}


class ForumTestCase(APITestCase):
    def setUp(self):
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.other = make_user('other')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.campus1, self.block1, self.floor1, self.room1 = make_location_tree()
        self.campus2 = Location.objects.create(name='Linh Trung')
        block2 = Location.objects.create(name='Library', parent=self.campus2)
        floor2 = Location.objects.create(name='Floor 3', parent=block2)
        self.room2 = Location.objects.create(name='Reading area', parent=floor2)

        # On the forum. Ages: a is newest, c is oldest.
        self.a = self.forum('Projector in room', self.req, self.room1,
                            ['Electrical'], 'High', WorkOrderStatus.ASSIGNED, 1)
        self.b = self.forum('Leaking pipe', self.other, self.room2,
                            ['Plumbing'], 'Low', WorkOrderStatus.IN_PROGRESS, 2)
        self.c = self.forum('Hallway lights', self.req, self.floor1,
                            ['Electrical', 'Mechanical'], 'Medium', WorkOrderStatus.ASSIGNED, 3)

        # Never on the forum.
        self.pending = make_report(self.req, self.room1, title='Pending one')
        self.rejected = make_report(
            self.req, self.room1, title='Rejected one', status=ReportStatus.REJECTED)
        self.closed = make_report(
            self.req, self.room1, title='Closed one', status=ReportStatus.CLOSED)
        WorkOrder.objects.create(
            report=self.closed, assigned_by=self.admin, status=WorkOrderStatus.CLOSED)
        make_forum_report(self.other, self.room1, self.admin, title='Halted one',
                          wo_status=WorkOrderStatus.HALTED)
        make_report(self.other, self.room1, title='No work order',
                    status=ReportStatus.APPROVED)
        make_forum_report(self.req, self.room1, self.admin, title='Deleted one').delete()

        self.client.force_authenticate(self.other)

    def forum(self, title, requester, location, tags, priority, wo_status, hours_ago):
        report = make_forum_report(
            requester, location, self.admin, title=title, tags=tags,
            priority=priority, wo_status=wo_status)
        Report.objects.filter(pk=report.pk).update(
            created_at=timezone.now() - timedelta(hours=hours_ago))
        return report

    def list(self, query=''):
        response = self.client.get(f'/api/forum/reports?{query}')
        self.assertEqual(response.status_code, 200, response.content)
        return response

    def ids(self, query=''):
        return [item['id'] for item in self.list(query).json()['items']]


class ForumListTests(ForumTestCase):
    def test_login_is_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/forum/reports').status_code, 401)

    def test_only_approved_reports_with_an_open_work_order_are_listed(self):
        self.assertEqual(self.ids(), [self.a.id, self.b.id, self.c.id])

    def test_every_role_sees_the_forum(self):
        for user in (self.req, self.tech, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(self.ids(), [self.a.id, self.b.id, self.c.id])

    def test_item_shape_matches_the_frontend_mock(self):
        body = self.list().json()
        self.assertEqual(
            {k: body[k] for k in ('total', 'page', 'pageCount')},
            {'total': 3, 'page': 1, 'pageCount': 1})
        first, last = body['items'][0], body['items'][2]
        self.assertEqual(set(first), SUMMARY_KEYS)
        self.assertEqual(first['status'], 'approved')
        self.assertEqual(first['workOrderStatus'], 'assigned')
        self.assertEqual(first['location'], {
            'id': self.room1.id, 'campusId': self.campus1.id,
            'campus': 'Nguyen Van Cu', 'block': 'Block A', 'floor': 'Floor 3',
            'room': 'A.301', 'path': 'Nguyen Van Cu › Block A › Floor 3 › A.301'})
        self.assertIsNone(last['location']['room'])  # c stops at the floor
        self.assertEqual(last['tags'], ['Electrical', 'Mechanical'])
        self.assertEqual(first['requester'], {'id': self.req.id, 'fullName': 'Req'})
        self.assertEqual(first['technicianIds'], [])

    def test_filter_by_status(self):
        self.assertEqual(self.ids('status=in_progress'), [self.b.id])
        self.assertEqual(self.ids('status=assigned'), [self.a.id, self.c.id])

    def test_filter_by_category(self):
        self.assertEqual(self.ids('category=Electrical'), [self.a.id, self.c.id])
        self.assertEqual(self.ids('category=Plumbing'), [self.b.id])
        self.assertEqual(self.ids('category=Furniture'), [])

    def test_filter_by_campus_at_any_depth(self):
        self.assertEqual(self.ids(f'campus={self.campus1.id}'), [self.a.id, self.c.id])
        self.assertEqual(self.ids(f'campus={self.campus2.id}'), [self.b.id])

    def test_filters_combine(self):
        self.assertEqual(
            self.ids(f'campus={self.campus1.id}&category=Mechanical&status=assigned'),
            [self.c.id])

    def test_search_title_description_and_location(self):
        self.assertEqual(self.ids('search=pipe'), [self.b.id])
        self.assertEqual(self.ids('search=LIGHTS'), [self.c.id])
        self.assertEqual(self.ids('search=Reading'), [self.b.id])
        self.assertEqual(self.ids('search=a.301'), [self.a.id])
        self.assertEqual(self.ids('search=pipe lights'), [])  # every word must match

    def test_sorting(self):
        self.assertEqual(self.ids('sort=oldest'), [self.c.id, self.b.id, self.a.id])
        self.assertEqual(self.ids('sort=priority'), [self.a.id, self.c.id, self.b.id])

    def test_pagination(self):
        body = self.list('pageSize=2&page=2').json()
        self.assertEqual([i['id'] for i in body['items']], [self.c.id])
        self.assertEqual((body['total'], body['page'], body['pageCount']), (3, 2, 2))

    def test_bad_parameters_are_400(self):
        for query in ('scope=everything', 'sort=random', 'campus=abc', 'status=closed'):
            response = self.client.get(f'/api/forum/reports?{query}')
            self.assertEqual(response.status_code, 400, query)
            self.assertEqual(response.json()['error']['code'], 'validation_error')

    def test_my_reports_include_pending_and_rejected_but_not_closed(self):
        self.client.force_authenticate(self.req)
        self.assertEqual(
            set(self.ids('scope=mine')),
            {self.a.id, self.c.id, self.pending.id, self.rejected.id})
        self.assertEqual(self.ids('scope=mine&status=pending'), [self.pending.id])
        self.assertEqual(self.ids('scope=mine&status=rejected'), [self.rejected.id])

    def test_assigned_scope_lists_only_current_assignments(self):
        for report in (self.a, self.b):
            WorkOrderAssignment.objects.create(
                work_order=report.work_order, technician=self.tech, assigned_by=self.admin)
        WorkOrderAssignment.objects.filter(work_order__report=self.b).update(
            unassigned_at=timezone.now())
        self.assertEqual(self.ids('scope=assigned'), [])  # nothing for other people
        self.client.force_authenticate(self.tech)
        self.assertEqual(self.ids('scope=assigned'), [self.a.id])
        self.assertEqual(self.ids('scope=assigned&search=pipe'), [])
        self.assertEqual(
            self.client.get('/api/forum/counts?scope=assigned').json()['total'], 1)

    def test_my_reports_is_empty_for_people_who_report_nothing(self):
        self.client.force_authenticate(self.tech)
        self.assertEqual(self.ids('scope=mine'), [])

    def test_photo_count_and_no_query_per_report(self):
        Attachment.objects.bulk_create([
            Attachment(report=self.a, uploaded_by=self.req, file_name=f'{i}.png',
                       file_url=f'k{i}', file_size=1, attachment_type='image')
            for i in range(3)])
        counts = {i['id']: i['photoCount'] for i in self.list().json()['items']}
        self.assertEqual(counts, {self.a.id: 3, self.b.id: 0, self.c.id: 0})

        def queries():
            with CaptureQueriesContext(connection) as ctx:
                self.list('pageSize=100')
            return len(ctx.captured_queries)

        before = queries()
        for i in range(10):
            report = make_forum_report(
                self.req, self.room1, self.admin, title=f'More {i}',
                tags=['Electrical', 'Plumbing'])
            Attachment.objects.create(
                report=report, uploaded_by=self.req, file_name='x.png',
                file_url=f'x{i}', file_size=1, attachment_type='image')
        self.assertEqual(queries(), before)  # NFR-01: query count does not grow
        self.assertLessEqual(before, 6)


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class ThumbnailTests(ForumTestCase):
    def setUp(self):
        super().setUp()
        InMemoryStorage.objects.clear()
        self.addCleanup(InMemoryStorage.objects.clear)

    def attach(self, report, name, kind='image', **extra):
        InMemoryStorage.objects[name] = (b'x', 'image/png')
        return Attachment.objects.create(
            report=report, uploaded_by=self.req, file_name=name, file_url=name,
            file_size=1, attachment_type=kind, **extra)

    def thumbnails(self, url, key='id'):
        items = self.client.get(url).json()['items']
        return {i[key]: i['thumbnailUrl'] and i['thumbnailUrl'].split('/')[-1].split('?')[0]
                for i in items}

    def test_first_photo_that_still_exists(self):
        self.attach(self.a, 'removed.png', deleted_at=timezone.now())
        self.attach(self.a, 'plan.pdf', kind='document')
        self.attach(self.a, 'first.png')
        self.attach(self.a, 'second.png')
        self.attach(self.b, 'only.pdf', kind='document')
        self.assertEqual(self.thumbnails('/api/forum/reports'),
                         {self.a.id: 'first.png', self.b.id: None, self.c.id: None})

    def test_checklist_and_review_queue(self):
        self.attach(self.a, 'a.png')
        self.attach(self.pending, 'p.png')
        self.client.force_authenticate(self.admin)
        found = self.thumbnails('/api/work-orders', key='reportId')
        self.assertEqual(found[self.a.id], 'a.png')
        self.assertIsNone(found[self.b.id])
        self.assertEqual(
            self.thumbnails('/api/moderation/reports')[self.pending.id], 'p.png')

    def test_lists_still_work_when_storage_is_down(self):
        self.attach(self.a, 'a.png')
        with mock.patch.object(InMemoryStorage, 'signed_urls', side_effect=StorageUnavailable):
            self.assertIsNone(self.thumbnails('/api/forum/reports')[self.a.id])


class ForumCountsTests(ForumTestCase):
    def test_counts(self):
        body = self.client.get('/api/forum/counts').json()
        self.assertEqual(body['total'], 3)
        self.assertEqual(body['byStatus'], {
            'assigned': 2, 'in_progress': 1, 'pending': 0, 'rejected': 0})
        self.assertEqual(body['byCategory'], {
            'Electrical': 2, 'Mechanical': 1, 'Plumbing': 1,
            'IT / Network': 0, 'Furniture': 0, 'Other': 0})

    def test_counts_follow_campus_and_search_but_not_status_or_category(self):
        body = self.client.get(
            f'/api/forum/counts?campus={self.campus2.id}&status=assigned&category=Other'
        ).json()
        self.assertEqual(body['total'], 1)
        self.assertEqual(body['byStatus']['in_progress'], 1)
        self.assertEqual(body['byCategory']['Plumbing'], 1)

    def test_my_reports_counts_include_pending_and_rejected(self):
        self.client.force_authenticate(self.req)
        body = self.client.get('/api/forum/counts?scope=mine').json()
        self.assertEqual(body['total'], 4)
        self.assertEqual(body['byStatus']['pending'], 1)
        self.assertEqual(body['byStatus']['rejected'], 1)
        self.assertEqual(body['byStatus']['assigned'], 2)

    def test_login_is_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/forum/counts').status_code, 401)


class ForumLocationsTests(ForumTestCase):
    def test_campuses_with_forum_reports(self):
        response = self.client.get('/api/forum/locations')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [
            {'id': self.campus2.id, 'name': 'Linh Trung', 'count': 1},
            {'id': self.campus1.id, 'name': 'Nguyen Van Cu', 'count': 2},
        ])

    def test_campus_filter_does_not_shrink_the_campus_list(self):
        response = self.client.get(f'/api/forum/locations?campus={self.campus1.id}')
        self.assertEqual(len(response.json()), 2)

    def test_login_is_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/forum/locations').status_code, 401)