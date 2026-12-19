from unittest import mock

from django.db import DatabaseError

from apps.common.test_base import JPG, PA4TestBase
from apps.files.models import Attachment
from apps.files.storage import InMemoryStorage
from apps.notifications.models import Notification, NotificationType
from apps.reports.factories import (
    PDF,
    PNG,
    make_forum_report,
    make_report,
    upload,
)
from apps.reports.models import (
    ModerationAction,
    ModerationRecord,
    Priority,
    Report,
    ReportStatus,
)
from apps.workorders.models import WorkOrder, WorkOrderStatus


class ReportsPA4Tests(PA4TestBase):
    # TC-01 [FR-01 / UC-01]
    def test_tc01_submit_report_with_required_fields_and_valid_images(self):
        self._auth(self.req)
        res = self.client.post(
            '/api/reports',
            {
                'title': 'Broken ceiling projector',
                'description': 'No HDMI signal in room A.301.',
                'locationId': self.room.id,
                'files': [upload('cam1.jpg', JPG), upload('cam2.png', PNG)],
            },
            format='multipart',
        )
        self.assertEqual(res.status_code, 201, res.content)
        report = Report.objects.get(pk=res.json()['id'])
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertEqual(Attachment.objects.filter(report=report).count(), 2)
        self.assertEqual(len(InMemoryStorage.objects), 2)

    # TC-02 [FR-01 / UC-01]
    def test_tc02_submit_report_fails_with_unsupported_file_format(self):
        self._auth(self.req)
        res = self.client.post(
            '/api/reports',
            {
                'title': 'Valid title',
                'description': 'Valid description',
                'locationId': self.room.id,
                'files': [upload('payload.exe', b'MZ\x90\x00binary')],
            },
            format='multipart',
        )
        self.assertEqual(res.status_code, 400)
        err = res.json()['error']
        self.assertEqual(err['code'], 'validation_error')
        self.assertIn('files', err['fields'])
        self.assertEqual(Report.objects.count(), 0)
        self.assertEqual(InMemoryStorage.objects, {})

    # TC-03 [FR-01 / UC-01]
    def test_tc03_submit_report_succeeds_with_only_required_fields(self):
        self._auth(self.req)
        res = self.client.post(
            '/api/reports',
            {
                'title': 'Flickering corridor light',
                'description': 'Light near stairwell blinks continuously.',
                'locationId': self.room.id,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 201, res.content)
        report = Report.objects.get(pk=res.json()['id'])
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertEqual(Attachment.objects.filter(report=report).count(), 0)

    # TC-04 [FR-01 / UC-01]
    def test_tc04_submit_report_fails_when_attachment_exceeds_10mb(self):
        self._auth(self.req)
        oversized = upload('huge.pdf', PDF + b'0' * (10 * 1024 * 1024 - len(PDF) + 1))
        res = self.client.post(
            '/api/reports',
            {
                'title': 'Oversized attachment report',
                'description': 'Testing 10 MB boundary.',
                'locationId': self.room.id,
                'files': [oversized],
            },
            format='multipart',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('files', res.json()['error']['fields'])
        self.assertEqual(Report.objects.count(), 0)

    # TC-05 [FR-01 / UC-01]
    def test_tc05_submit_report_fails_when_title_or_description_is_empty(self):
        self._auth(self.req)
        empty_title = self.client.post(
            '/api/reports',
            {
                'title': '   ',
                'description': 'Valid description',
                'locationId': self.room.id,
            },
            format='json',
        )
        self.assertEqual(empty_title.status_code, 400)
        self.assertIn('title', empty_title.json()['error']['fields'])

        empty_desc = self.client.post(
            '/api/reports',
            {
                'title': 'Valid title',
                'description': '',
                'locationId': self.room.id,
            },
            format='json',
        )
        self.assertEqual(empty_desc.status_code, 400)
        self.assertIn('description', empty_desc.json()['error']['fields'])

    # TC-06 [FR-01 / UC-01]
    def test_tc06_submit_report_fails_when_title_or_description_exceeds_limit(self):
        self._auth(self.req)
        long_title = self.client.post(
            '/api/reports',
            {
                'title': 'T' * 256,
                'description': 'Valid description',
                'locationId': self.room.id,
            },
            format='json',
        )
        self.assertEqual(long_title.status_code, 400)
        self.assertIn('title', long_title.json()['error']['fields'])

        long_desc = self.client.post(
            '/api/reports',
            {
                'title': 'Valid title',
                'description': 'D' * 2001,
                'locationId': self.room.id,
            },
            format='json',
        )
        self.assertEqual(long_desc.status_code, 400)
        self.assertIn('description', long_desc.json()['error']['fields'])

    # TC-07 [FR-02 / UC-01]
    def test_tc07_submit_report_fails_when_no_location_selected(self):
        self._auth(self.req)
        res = self.client.post(
            '/api/reports',
            {
                'title': 'Missing location report',
                'description': 'No locationId supplied.',
            },
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('locationId', res.json()['error']['fields'])

    # TC-08 [FR-02 / UC-01]
    def test_tc08_location_cascading_and_valid_location_ping_succeeds(self):
        self._auth(self.req)
        campuses = self.client.get('/api/locations').json()
        self.assertEqual(campuses[0]['id'], self.campus.id)
        blocks = self.client.get(f'/api/locations?parent={self.campus.id}').json()
        self.assertEqual(blocks[0]['id'], self.block.id)
        floors = self.client.get(f'/api/locations?parent={self.block.id}').json()
        self.assertEqual(floors[0]['id'], self.floor.id)
        rooms = self.client.get(f'/api/locations?parent={self.floor.id}').json()
        self.assertEqual(rooms[0]['id'], self.room.id)

        res = self.client.post(
            '/api/reports',
            {
                'title': 'Location ping check',
                'description': 'Selecting valid room from cascading dropdown.',
                'locationId': self.room.id,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 201)
        loc = res.json()['location']
        self.assertEqual(loc['id'], self.room.id)
        self.assertEqual(loc['campus'], self.campus.name)
        self.assertEqual(loc['room'], self.room.name)

    # TC-09 [FR-03 / UC-05] (Automated? No in PA4 UI matrix; API state verified here)
    def test_tc09_report_status_displays_accurate_state_for_admin_and_technician(self):
        report = make_forum_report(
            self.req,
            self.room,
            self.admin,
            wo_status=WorkOrderStatus.IN_PROGRESS,
            technicians=[self.tech1],
        )
        for actor in (self.admin, self.tech1):
            self._auth(actor)
            detail = self.client.get(f'/api/reports/{report.id}').json()
            self.assertEqual(detail['status'], ReportStatus.APPROVED)
            self.assertEqual(detail['workOrderStatus'], WorkOrderStatus.IN_PROGRESS)

    # TC-11 [FR-05 / UC-01, UC-02]
    def test_tc11_post_tagging_succeeds_with_valid_tags(self):
        self._auth(self.req)
        create_res = self.client.post(
            '/api/reports',
            {
                'title': 'Tagged report',
                'description': 'Selecting valid tags on creation and update.',
                'locationId': self.room.id,
                'tagIds': [self.tag_elec.id],
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, 201)
        report_id = create_res.json()['id']
        self.assertEqual(create_res.json()['tags'], ['Electrical'])

        upd_res = self._dispatch(
            ('reports', 'tags'),
            pk=report_id,
            preferred_methods=('PUT', 'PATCH', 'POST'),
            data={'tagIds': [self.tag_elec.id, self.tag_it.id]},
        )
        self.assertEqual(upd_res.status_code, 200)
        self.assertEqual(set(upd_res.json()['tags']), {'Electrical', 'IT / Network'})

    # TC-12 [FR-06 / UC-06]
    def test_tc12_priority_update_notifies_author_and_techs_only_on_approved_report(self):
        pending_rep = make_report(self.req, self.room, priority=None)
        self._auth(self.admin)

        # Updating priority while still pending does NOT send notifications
        res_pending = self._dispatch(
            ('reports', 'priority'),
            pk=pending_rep.id,
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={'priority': 'Medium'},
        )
        self.assertEqual(res_pending.status_code, 200)
        self.assertEqual(
            Notification.objects.filter(
                report=pending_rep, type=NotificationType.PRIORITY_UPDATED
            ).count(),
            0,
        )

        # Updating priority on an approved report notifies author + assigned technicians
        approved_rep = make_forum_report(
            self.req,
            self.room,
            self.admin,
            priority='Low',
            technicians=[self.tech1],
        )
        res_approved = self._dispatch(
            ('reports', 'priority'),
            pk=approved_rep.id,
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={'priority': 'High'},
        )
        self.assertEqual(res_approved.status_code, 200)
        recipients = set(
            Notification.objects.filter(
                report=approved_rep, type=NotificationType.PRIORITY_UPDATED
            ).values_list('recipient_id', flat=True)
        )
        self.assertEqual(recipients, {self.req.id, self.tech1.id})

    # TC-13 [FR-07 / UC-03]
    def test_tc13_post_moderation_approves_pending_report_and_sends_notification(self):
        report = make_report(self.req, self.room, title='Leaking valve')
        self._auth(self.admin)

        res = self.client.post(
            f'/api/reports/{report.id}/approve',
            {'priority': 'Medium', 'technicianIds': [self.tech1.id]},
            format='json',
        )
        self.assertEqual(res.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.APPROVED)
        self.assertEqual(report.priority, Priority.MEDIUM)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.req,
                report=report,
                type=NotificationType.REPORT_APPROVED,
            ).count(),
            1,
        )

        # Approving an already approved report is blocked (no duplicate notification)
        dup = self.client.post(
            f'/api/reports/{report.id}/approve',
            {'priority': 'High', 'technicianIds': [self.tech1.id]},
            format='json',
        )
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.req,
                report=report,
                type=NotificationType.REPORT_APPROVED,
            ).count(),
            1,
        )

    # TC-14 [FR-07 / UC-03]
    def test_tc14_post_rejection_fails_without_rejection_reason(self):
        report = make_report(self.req, self.room)
        self._auth(self.admin)

        res = self._dispatch(
            ('reports', 'reject'),
            pk=report.id,
            preferred_methods=('POST',),
            data={'reason': '   '},
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('reason', res.json()['error']['fields'])
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.PENDING)

    # TC-15 [FR-07 / UC-03]
    def test_tc15_post_rejection_fails_when_reason_exceeds_500_chars(self):
        report = make_report(self.req, self.room)
        self._auth(self.admin)

        res = self._dispatch(
            ('reports', 'reject'),
            pk=report.id,
            preferred_methods=('POST',),
            data={'reason': 'R' * 501},
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('reason', res.json()['error']['fields'])
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.PENDING)

    # TC-17 [FR-04, FR-06 / UC-03, UC-04]
    def test_tc17_approval_and_assignment_blocked_when_priority_or_technicians_missing(self):
        report = make_report(self.req, self.room)
        self._auth(self.admin)

        missing_priority = self.client.post(
            f'/api/reports/{report.id}/approve',
            {'technicianIds': [self.tech1.id]},
            format='json',
        )
        self.assertEqual(missing_priority.status_code, 400)

        missing_techs = self.client.post(
            f'/api/reports/{report.id}/approve',
            {'priority': 'High', 'technicianIds': []},
            format='json',
        )
        self.assertEqual(missing_techs.status_code, 400)
        self.assertFalse(WorkOrder.objects.filter(report=report).exists())

    # TC-30 [FR-07 / UC-03]
    def test_tc30_report_rejection_succeeds_and_notifies_requester_with_reason(self):
        report = make_report(self.req, self.room, title='Duplicate ticket')
        self._auth(self.admin)

        reason = 'Duplicate of an existing open ticket.'
        res = self._dispatch(
            ('reports', 'reject'),
            pk=report.id,
            preferred_methods=('POST',),
            data={'reason': reason},
        )
        self.assertEqual(res.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.REJECTED)
        record = ModerationRecord.objects.get(report=report)
        self.assertEqual(record.action, ModerationAction.REJECTED)
        self.assertEqual(record.reason, reason)

        notif = Notification.objects.get(
            recipient=self.req,
            report=report,
            type=NotificationType.REPORT_REJECTED,
        )
        self.assertIn(reason, notif.content)

    # TC-35 [FR-01 / UC-01]
    def test_tc35_report_submission_error_rolls_back_and_cleans_up_on_server_failure(self):
        self._auth(self.req)
        self.client.raise_request_exception = False
        with mock.patch(
            'apps.reports.services.attach_files',
            side_effect=DatabaseError('Simulated database failure'),
        ):
            res = self.client.post(
                '/api/reports',
                {
                    'title': 'Server error rollback test',
                    'description': 'Should fail cleanly and clean orphaned upload.',
                    'locationId': self.room.id,
                    'files': [upload('proof.png', PNG)],
                },
                format='multipart',
            )
        self.assertEqual(res.status_code, 500)
        self.assertEqual(Report.objects.count(), 0)
        self.assertEqual(InMemoryStorage.objects, {})