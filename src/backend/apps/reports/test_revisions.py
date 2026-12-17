"""Phase 6: editing an approved report and re-approval (UC-02, UC-03, BR-03)."""
from threading import Barrier, Thread
from unittest import mock

from django.db import connection
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.catalog.models import Location, Tag
from apps.files import services as file_services
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage
from apps.notifications.models import Notification, NotificationType
from apps.workorders.models import WorkOrder, WorkOrderHistory, WorkOrderStatus

from .exceptions import ReportNotPending
from .factories import (
    MEMORY, make_forum_report, make_location_tree, make_report, make_user, upload)
from .models import (
    ModerationAction, ModerationRecord, Report, ReportRevision, ReportStatus,
    RevisionStatus)
from .services import approve_edit, approve_report


def add_attachment(report, name='old.png'):
    InMemoryStorage.objects[f'reports/test/{name}'] = (b'x', 'image/png')
    return Attachment.objects.create(
        report=report, uploaded_by=report.requester, file_name=name,
        file_url=f'reports/test/{name}', file_size=10, attachment_type='image')


@override_settings(FILE_STORAGE_BACKEND=MEMORY)
class RevisionTestCase(APITestCase):
    def setUp(self):
        InMemoryStorage.objects.clear()
        self.addCleanup(InMemoryStorage.objects.clear)
        file_services.register_usage_provider(file_services.database_usage)
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.other = make_user('other')
        self.t1 = make_user('tech1', UserRole.TECHNICIAN)
        self.t2 = make_user('tech2', UserRole.TECHNICIAN)
        self.campus, self.block, self.floor, self.room = make_location_tree()
        self.room2 = Location.objects.create(name='A.302', parent=self.floor)
        self.electrical = Tag.objects.get(name='Electrical')
        self.mechanical = Tag.objects.get(name='Mechanical')
        self.report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.t1, self.t2],
            title='Projector', description='Does not turn on.', tags=['Electrical'])
        self.wo = self.report.work_order
        self.old_file = add_attachment(self.report)
        self.client.force_authenticate(self.req)

    # ---- helpers ----
    def edit(self, report=None, **overrides):
        data = {'title': 'Projector B', 'description': 'Flickers, then dies.',
                'locationId': self.room2.id,
                'tagIds': [self.mechanical.id]}
        data.update(overrides)
        data = {k: v for k, v in data.items() if v is not None}
        return self.client.post(
            f'/api/reports/{(report or self.report).id}/revisions', data,
            format='multipart')

    def approve(self, **body):
        self.client.force_authenticate(self.admin)
        return self.client.post(f'/api/reports/{self.report.id}/approve', body,
                                format='json')

    def reject(self, **body):
        self.client.force_authenticate(self.admin)
        return self.client.post(f'/api/reports/{self.report.id}/reject', body,
                                format='json')

    def refresh(self):
        self.report.refresh_from_db()
        self.wo.refresh_from_db()

    def forum_ids(self):
        return [i['id'] for i in self.client.get('/api/forum/reports').json()['items']]

    def errors(self, response):
        self.assertEqual(response.status_code, 400)
        return response.json()['error']['fields']

    def move_to_in_progress(self):
        self.wo.status = WorkOrderStatus.IN_PROGRESS
        self.wo.save()
        WorkOrderHistory.objects.create(
            work_order=self.wo, updated_by=self.t1,
            previous_status=WorkOrderStatus.ASSIGNED,
            new_status=WorkOrderStatus.IN_PROGRESS)


class SubmitEditTests(RevisionTestCase):
    def test_edit_halts_the_work_order_and_hides_the_report(self):
        response = self.edit(files=[upload('new.png')], removeAttachmentIds=[self.old_file.id])
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body['status'], 'pending')
        self.assertTrue(body['isEdited'])
        self.assertEqual(body['title'], 'Projector')  # the original stays until approval
        self.assertEqual(body['pendingTitle'], 'Projector B')
        pending = body['pendingRevision']
        self.assertEqual(pending['title'], 'Projector B')
        self.assertEqual(pending['revisionNumber'], 1)
        self.assertEqual(pending['removedAttachmentIds'], [self.old_file.id])
        self.assertEqual(len(pending['newAttachments']), 1)
        self.assertCountEqual(
            pending['changedFields'],
            ['title', 'description', 'location', 'tags', 'attachments'])

        self.refresh()
        self.assertEqual(self.report.status, ReportStatus.PENDING)
        self.assertEqual(self.wo.status, WorkOrderStatus.HALTED)
        last = self.wo.history.first()
        self.assertEqual((last.previous_status, last.new_status),
                         ('assigned', 'halted'))
        self.assertEqual(
            Notification.objects.filter(type=NotificationType.WORK_ORDER_HALTED).count(), 2)
        self.assertNotIn(self.report.id, self.forum_ids())

        self.client.force_authenticate(self.t1)
        checklist = self.client.get('/api/work-orders').json()['items']
        self.assertEqual(checklist, [])

        self.client.force_authenticate(self.admin)
        queue = self.client.get('/api/moderation/reports').json()['items']
        self.assertEqual([(i['id'], i['isEdited']) for i in queue],
                         [(self.report.id, True)])

    def test_validation_uses_the_same_messages_as_create(self):
        self.assertIn('title', self.errors(self.edit(title='')))
        self.assertIn('description', self.errors(self.edit(description='x' * 2001)))
        self.assertIn('locationId', self.errors(self.edit(locationId=None)))
        self.assertEqual(ReportRevision.objects.count(), 0)

    def test_nothing_changed_is_refused(self):
        errors = self.errors(self.edit(
            title='Projector', description='Does not turn on.',
            locationId=self.room.id, tagIds=[self.electrical.id]))
        self.assertEqual(errors, {'nonFieldErrors': ['Nothing was changed.']})
        self.refresh()
        self.assertEqual(self.wo.status, WorkOrderStatus.ASSIGNED)

    def test_cannot_remove_a_file_of_another_report(self):
        foreign = add_attachment(make_report(self.other, self.room), 'foreign.png')
        errors = self.errors(self.edit(removeAttachmentIds=[foreign.id]))
        self.assertIn('removeAttachmentIds', errors)

    def test_file_limit_counts_the_files_that_stay(self):
        with self.settings(MAX_FILES_PER_REPORT=2):
            second = add_attachment(self.report, 'second.png')
            before = len(InMemoryStorage.objects)

            def files():
                return [upload('a.png'), upload('b.png')]

            self.assertIn('files', self.errors(self.edit(files=files())))
            one_left = self.edit(
                files=files(), removeAttachmentIds=[self.old_file.id])  # 1 kept + 2 new
            self.assertIn('files', self.errors(one_left))
            ok = self.edit(
                files=files(), removeAttachmentIds=[self.old_file.id, second.id])
            self.assertEqual(ok.status_code, 201, ok.content)
            self.assertEqual(len(InMemoryStorage.objects), before + 2)

    def test_only_the_author_can_edit(self):
        self.client.force_authenticate(self.other)  # sees the forum report, not the author
        self.assertEqual(self.edit().status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.edit().status_code, 403)  # IsRequester
        self.client.force_authenticate(self.t1)
        self.assertEqual(self.edit().status_code, 403)
        self.assertEqual(ReportRevision.objects.count(), 0)

    def test_hidden_report_is_a_404(self):
        hidden = make_report(self.other, self.room)  # pending, someone else's
        self.assertEqual(self.edit(hidden).status_code, 404)

    def test_only_approved_reports_can_be_edited(self):
        mine = make_report(self.req, self.room)  # still pending
        self.assertEqual(self.edit(mine).status_code, 409)

    def test_one_pending_edit_at_a_time(self):
        self.assertEqual(self.edit().status_code, 201)
        second = self.edit(title='Third')
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json()['error']['code'], 'report_has_pending_edit')
        self.assertEqual(ReportRevision.objects.count(), 1)

    def test_while_halted_nobody_can_change_the_work_order_or_tags(self):
        self.edit()
        self.client.force_authenticate(self.t1)
        wo_url = f'/api/work-orders/{self.wo.id}'
        self.assertEqual(self.client.patch(
            f'{wo_url}/status', {'status': 'in_progress'}, format='json').status_code, 409)
        self.assertEqual(self.client.post(
            f'{wo_url}/close', {'reason': 'x', 'resolved': 'false'},
            format='multipart').status_code, 409)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.put(
            f'{wo_url}/assignments', {'technicianIds': [self.t1.id]},
            format='json').status_code, 409)
        self.client.force_authenticate(self.req)
        self.assertEqual(self.client.put(
            f'/api/reports/{self.report.id}/tags', {'tagIds': []},
            format='json').status_code, 409)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.put(
            f'/api/reports/{self.report.id}/tags', {'tagIds': []},
            format='json').status_code, 409)


class ApproveEditTests(RevisionTestCase):
    def setUp(self):
        super().setUp()
        self.edit(files=[upload('new.png')], removeAttachmentIds=[self.old_file.id])
        self.revision = ReportRevision.objects.get()
        Notification.objects.all().delete()

    def test_approval_applies_the_edit(self):
        response = self.approve()  # no body: everything defaults
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body['status'], 'approved')
        self.assertEqual(body['title'], 'Projector B')  # no "[Updated]" in the data
        self.assertTrue(body['isUpdated'])
        self.assertFalse(body['isEdited'])
        self.assertIsNone(body['pendingRevision'])
        self.assertEqual(body['location']['id'], self.room2.id)
        self.assertEqual(body['tags'], ['Mechanical'])
        self.assertEqual(body['priority'], 'Medium')
        self.assertEqual(body['workOrderStatus'], 'assigned')
        self.assertEqual([a['fileName'] for a in body['attachments']], ['new.png'])
        self.assertEqual(body['photoCount'], 1)
        self.assertEqual([t['id'] for t in body['technicians']], [self.t1.id, self.t2.id])

        self.revision.refresh_from_db()
        self.assertEqual(self.revision.status, RevisionStatus.APPROVED)
        record = ModerationRecord.objects.get()
        self.assertEqual((record.revision_id, record.action),
                         (self.revision.id, ModerationAction.APPROVED))
        self.old_file.refresh_from_db()
        self.assertIsNotNone(self.old_file.deleted_at)  # kept, not deleted (NFR-06)
        self.assertEqual(Attachment.objects.count(), 2)
        self.assertEqual(Attachment.objects.filter(revision__isnull=False).count(), 0)
        self.assertEqual(self.report.id, Report.objects.get().id)  # same report, same ID
        self.assertEqual(WorkOrder.objects.count(), 1)  # no second work order

        kinds = {n.type: n.recipient_id for n in Notification.objects.all()}
        self.assertEqual(kinds[NotificationType.REPORT_APPROVED], self.req.id)
        self.assertEqual(
            Notification.objects.filter(
                type=NotificationType.WORK_ORDER_RESTORED).count(), 2)
        self.assertIn(self.report.id, self.forum_ids())
        kinds = [a['type'] for a in body['activity']]
        self.assertIn('edited', kinds)
        self.assertIn('edit_approved', kinds)
        self.assertNotIn('priority', kinds)  # it stayed the same
        self.assertIsNone(body['pendingTitle'])

    def test_new_priority_on_approval_is_added_to_activity(self):
        latest = self.approve(priority='High').json()['activity'][0]
        self.assertEqual((latest['type'], latest['fromPriority'], latest['toPriority']),
                         ('priority', 'Medium', 'High'))

    def test_approval_can_change_priority_technicians_and_notes(self):
        response = self.approve(
            priority='High', technicianIds=[self.t2.id], notes='Take the ladder')
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body['priority'], 'High')
        self.assertEqual([t['id'] for t in body['technicians']], [self.t2.id])
        self.wo.refresh_from_db()
        self.assertEqual(self.wo.notes, 'Take the ladder')
        self.assertTrue(Notification.objects.filter(
            recipient=self.t1, type=NotificationType.TECHNICIAN_UNASSIGNED).exists())

    def test_approving_twice_is_a_409(self):
        self.assertEqual(self.approve().status_code, 200)
        again = self.approve(priority='High', technicianIds=[self.t1.id])
        self.assertEqual(again.status_code, 409)
        self.assertEqual(ModerationRecord.objects.count(), 1)

    def test_a_failure_halfway_changes_nothing(self):
        with mock.patch('apps.reports.services.notify', side_effect=RuntimeError('boom')):
            self.client.force_authenticate(self.admin)
            self.client.raise_request_exception = False
            response = self.client.post(
                f'/api/reports/{self.report.id}/approve', {}, format='json')
        self.assertEqual(response.status_code, 500)
        self.refresh()
        self.revision.refresh_from_db()
        self.assertEqual(self.report.title, 'Projector')
        self.assertEqual(self.report.status, ReportStatus.PENDING)
        self.assertFalse(self.report.is_updated)
        self.assertEqual(self.wo.status, WorkOrderStatus.HALTED)
        self.assertEqual(self.revision.status, RevisionStatus.PENDING)
        self.assertEqual(self.revision.attachments.count(), 1)  # not moved
        self.old_file.refresh_from_db()
        self.assertIsNone(self.old_file.deleted_at)
        self.assertEqual(list(self.report.tags.values_list('name', flat=True)),
                         ['Electrical'])
        self.assertEqual(ModerationRecord.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    def test_the_ordinary_approve_path_cannot_touch_an_edited_report(self):
        # Simulates losing the race: the dispatcher said "no edit", the report has one.
        with mock.patch('apps.reports.services.has_pending_edit', return_value=False):
            with self.assertRaises(ReportNotPending):
                approve_report(report_id=self.report.id, admin=self.admin,
                               priority='High', technicians=[self.t1])
        self.assertEqual(WorkOrder.objects.count(), 1)


class RejectEditTests(RevisionTestCase):
    def submit(self):
        self.edit(files=[upload('new.png')], removeAttachmentIds=[self.old_file.id])
        self.revision = ReportRevision.objects.get()
        Notification.objects.all().delete()

    def test_rejection_restores_the_old_report_and_the_assigned_work_order(self):
        self.submit()
        response = self.reject(reason='Not a new problem.')
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body['status'], 'approved')
        self.assertEqual(body['title'], 'Projector')
        self.assertFalse(body['isUpdated'])
        self.assertEqual(body['workOrderStatus'], 'assigned')
        self.assertEqual(body['tags'], ['Electrical'])
        self.assertEqual([a['id'] for a in body['attachments']], [self.old_file.id])
        self.revision.refresh_from_db()
        self.assertEqual(self.revision.status, RevisionStatus.REJECTED)
        record = ModerationRecord.objects.get()
        self.assertEqual(record.reason, 'Not a new problem.')
        self.assertEqual(record.revision_id, self.revision.id)
        note = Notification.objects.get(type=NotificationType.REPORT_REJECTED)
        self.assertEqual(note.recipient_id, self.req.id)
        self.assertIn('Not a new problem.', note.content)
        self.assertEqual(
            Notification.objects.filter(
                type=NotificationType.WORK_ORDER_RESTORED).count(), 2)
        self.assertIn(self.report.id, self.forum_ids())

    def test_rejection_restores_in_progress_not_assigned(self):
        self.move_to_in_progress()
        self.submit()
        self.assertEqual(self.reject(reason='No.').status_code, 200)
        self.refresh()
        self.assertEqual(self.wo.status, WorkOrderStatus.IN_PROGRESS)

    def test_priority_changes_do_not_confuse_the_restored_status(self):
        self.move_to_in_progress()
        self.client.force_authenticate(self.admin)
        url = f'/api/reports/{self.report.id}/priority'
        self.client.patch(url, {'priority': 'High'}, format='json')  # while open
        self.client.force_authenticate(self.req)
        self.submit()
        self.client.force_authenticate(self.admin)
        self.client.patch(url, {'priority': 'Low'}, format='json')  # while on hold
        self.assertEqual(self.reject(reason='No.').status_code, 200)
        self.refresh()
        self.assertEqual(self.wo.status, WorkOrderStatus.IN_PROGRESS)

    def test_reason_is_required_and_limited(self):
        self.submit()
        self.assertEqual(self.reject().status_code, 400)
        self.assertEqual(self.reject(reason='x' * 501).status_code, 400)
        self.refresh()
        self.assertEqual(self.report.status, ReportStatus.PENDING)  # still waiting

    def test_the_author_can_edit_again_after_a_rejection(self):
        self.submit()
        self.reject(reason='No.')
        self.client.force_authenticate(self.req)
        response = self.edit(title='Third try')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(ReportRevision.objects.get(status='pending').revision_number, 2)

    def test_only_administrators_decide(self):
        self.submit()
        self.client.force_authenticate(self.req)
        for url in ('approve', 'reject'):
            response = self.client.post(
                f'/api/reports/{self.report.id}/{url}', {'reason': 'x'}, format='json')
            self.assertEqual(response.status_code, 403)


class SubmitFailureTests(RevisionTestCase):
    def test_a_failure_halfway_rolls_everything_back_and_removes_the_upload(self):
        history_before = WorkOrderHistory.objects.count()
        stored_before = len(InMemoryStorage.objects)
        with mock.patch('apps.workorders.services.notify_many',
                        side_effect=RuntimeError('boom')):
            self.client.raise_request_exception = False
            response = self.edit(files=[upload('new.png')])
        self.assertEqual(response.status_code, 500)
        self.refresh()
        self.assertEqual(self.report.status, ReportStatus.APPROVED)
        self.assertEqual(self.wo.status, WorkOrderStatus.ASSIGNED)
        self.assertEqual(ReportRevision.objects.count(), 0)
        self.assertEqual(WorkOrderHistory.objects.count(), history_before)
        self.assertEqual(Notification.objects.count(), 0)
        self.assertEqual(Attachment.objects.count(), 1)
        self.assertEqual(len(InMemoryStorage.objects), stored_before)  # upload discarded


@skipUnlessDBFeature('has_select_for_update')  # PostgreSQL; SQLite has no row locks
class ConcurrentEditDecisionTests(TransactionTestCase):
    serialized_rollback = True

    def test_two_administrators_deciding_at_once_only_one_wins(self):
        admins = [make_user(f'boss{i}', UserRole.ADMINISTRATOR) for i in range(2)]
        tech = make_user('tech', UserRole.TECHNICIAN)
        report = make_forum_report(
            make_user('req'), make_location_tree()[3], admins[0], technicians=[tech])
        ReportRevision.objects.create(
            report=report, edited_by=report.requester, title='New', description='New',
            location=report.location, revision_number=1)
        Report.objects.filter(pk=report.pk).update(status=ReportStatus.PENDING)
        WorkOrder.objects.filter(report=report).update(status=WorkOrderStatus.HALTED)
        barrier, results = Barrier(2, timeout=30), []

        def decide(admin):
            try:
                barrier.wait()
                approve_edit(report_id=report.id, admin=admin)
                results.append('approved')
            except ReportNotPending:
                results.append('refused')
            except Exception as exc:
                results.append(repr(exc))
            finally:
                connection.close()

        threads = [Thread(target=decide, args=(a,)) for a in admins]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        self.assertEqual(sorted(results), ['approved', 'refused'])
        self.assertEqual(ModerationRecord.objects.count(), 1)