from unittest import mock
from django.core.files.uploadedfile import InMemoryUploadedFile
from apps.common.test_base import JPG, PA4TestBase
from apps.notifications.email_client import InMemoryEmailClient
from apps.notifications.models import EmailLog, EmailStatus, Notification, NotificationType
from apps.reports.factories import PDF, PNG, make_forum_report, make_report, upload
from apps.reports.models import ReportStatus
from apps.workorders.models import (
    CompletionRecord,
    WorkOrder,
    WorkOrderAssignment,
    WorkOrderStatus,
)


class WorkOrdersPA4Tests(PA4TestBase):
    # TC-10 [FR-03 / UC-05]
    def test_tc10_report_status_changes_when_tech_or_admin_updates_work_order_status(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        wo = report.work_order

        self._auth(self.tech1)
        res = self._dispatch(
            ('work-orders',),
            pk=wo.id,
            prefer_terms=('status',),
            exclude_terms=('close', 'assign', 'technician'),
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={'status': 'in_progress'},
        )
        self.assertEqual(res.status_code, 200, res.content)
        wo.refresh_from_db()
        self.assertEqual(wo.status, WorkOrderStatus.IN_PROGRESS)

        detail = self.client.get(f'/api/reports/{report.id}').json()
        self.assertEqual(detail['workOrderStatus'], WorkOrderStatus.IN_PROGRESS)

    # TC-16 [FR-04 / UC-04]
    def test_tc16_work_order_assignment_succeeds_with_valid_technician(self):
        report = make_report(self.req, self.room, title='Broken door hinge')
        self._auth(self.admin)

        res = self.client.post(
            f'/api/reports/{report.id}/approve',
            {'priority': 'Medium', 'technicianIds': [self.tech1.id]},
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.content)
        wo = WorkOrder.objects.get(report=report)
        self.assertTrue(
            WorkOrderAssignment.objects.filter(
                work_order=wo, technician=self.tech1, unassigned_at__isnull=True
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.tech1,
                work_order=wo,
                type=NotificationType.TECHNICIAN_ASSIGNED,
            ).exists()
        )

    # TC-18 [FR-04 / UC-04]
    def test_tc18_work_order_assignment_fails_when_notes_exceed_500_chars(self):
        report = make_report(self.req, self.room)
        self._auth(self.admin)

        res = self.client.post(
            f'/api/reports/{report.id}/approve',
            {
                'priority': 'High',
                'technicianIds': [self.tech1.id],
                'notes': 'N' * 501,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('notes', res.json()['error']['fields'])
        self.assertFalse(WorkOrder.objects.filter(report=report).exists())

    # TC-19 [FR-04 / UC-05] (Automated? No in PA4 UI matrix; API checklist verified here)
    def test_tc19_maintenance_checklist_shows_only_assigned_tasks_to_technician(self):
        r1 = make_forum_report(
            self.req, self.room, self.admin, title='Assigned to Tech 1', technicians=[self.tech1]
        )
        make_forum_report(
            self.req, self.room, self.admin, title='Assigned to Tech 2', technicians=[self.tech2]
        )

        self._auth(self.tech1)
        items = self._dispatch(('work-orders',), preferred_methods=('GET',)).json()['items']
        self.assertEqual([i['reportId'] for i in items], [r1.id])

    # TC-20 [FR-04 / UC-05]
    def test_tc20_work_order_update_and_close_blocked_for_unassigned_technician(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        wo = report.work_order

        self._auth(self.tech2)
        upd = self._dispatch(
            ('work-orders',),
            pk=wo.id,
            prefer_terms=('status',),
            exclude_terms=('close', 'assign', 'technician'),
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={'status': 'in_progress'},
        )
        self.assertEqual(upd.status_code, 404)

        cls = self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {'reason': 'Unauthorized attempt', 'resolved': 'false'},
            format='multipart',
        )
        self.assertEqual(cls.status_code, 404)

    # TC-21 [FR-08 / UC-08] (Automated? No in PA4 UI matrix; API history verified here)
    def test_tc21_fixed_infrastructure_history_displays_complete_repair_details(self):
        report = make_forum_report(
            self.req, self.room, self.admin, title='Repaired Projector', technicians=[self.tech1]
        )
        wo = report.work_order
        self._auth(self.tech1)
        self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {
                'reason': 'Replaced HDMI board.',
                'resolved': 'true',
                'files': [upload('fixed.png', PNG)],
            },
            format='multipart',
        )

        # Requester views history item via Report detail endpoint
        self._auth(self.req)
        req_hist = self.client.get('/api/history').json()['items']
        self.assertEqual(req_hist[0]['id'], wo.id)
        req_detail = self.client.get(f'/api/reports/{report.id}').json()
        self.assertTrue(req_detail['closure']['resolved'])
        self.assertEqual(req_detail['closure']['reason'], 'Replaced HDMI board.')
        self.assertEqual(req_detail['closure']['closedBy']['id'], self.tech1.id)
        self.assertEqual(len(req_detail['closure']['attachments']), 1)

        # Administrator views history item via WorkOrder detail endpoint
        self._auth(self.admin)
        admin_hist = self.client.get('/api/history').json()['items']
        self.assertEqual(admin_hist[0]['id'], wo.id)
        admin_detail = self.client.get(f'/api/work-orders/{wo.id}').json()
        self.assertTrue(admin_detail['closure']['resolved'])
        self.assertEqual(admin_detail['closure']['reason'], 'Replaced HDMI board.')
        self.assertEqual(admin_detail['closure']['closedBy']['id'], self.tech1.id)
        self.assertEqual(len(admin_detail['closure']['attachments']), 1)

    # TC-22 [FR-09 / UC-07]
    def test_tc22_work_order_closure_fixed_moves_to_history_locks_chat_and_emails(self):
        report = make_forum_report(
            self.req, self.room, self.admin, title='AC Fault', technicians=[self.tech1]
        )
        wo = report.work_order

        # Start a private chat before closure
        self._auth(self.req)
        chat_id = self.client.post(
            '/api/conversations',
            {'reportId': report.id, 'technicianId': self.tech1.id},
            format='json',
        ).json()['id']

        self._auth(self.tech1)
        with (
            mock.patch.object(InMemoryUploadedFile, 'close', lambda self: None),
            self.captureOnCommitCallbacks(execute=True),
        ):
            close_res = self.client.post(
                f'/api/work-orders/{wo.id}/close',
                {
                    'reason': 'Replaced capacitor and tested cooling.',
                    'resolved': 'true',
                    'files': [upload('evidence.jpg', JPG)],
                },
                format='multipart',
            )
        self.assertEqual(close_res.status_code, 200, close_res.content)

        # 1. Moved to history
        self._auth(self.req)
        hist_ids = [i['id'] for i in self.client.get('/api/history').json()['items']]
        self.assertIn(wo.id, hist_ids)

        # 2. Chat is read-only
        chat_msg = self.client.post(
            f'/api/conversations/{chat_id}/messages',
            {'content': 'Thank you!'},
            format='json',
        )
        self.assertEqual(chat_msg.status_code, 409)
        self.assertEqual(chat_msg.json()['error']['code'], 'conversation_read_only')

        # 3. Closure email sent to requester
        self.assertEqual(len(InMemoryEmailClient.outbox), 1)
        self.assertEqual(InMemoryEmailClient.outbox[0].to_email, self.req.email)
        self.assertTrue(
            EmailLog.objects.filter(work_order=wo, status=EmailStatus.SENT).exists()
        )

    # TC-23 [FR-09 / UC-07]
    def test_tc23_work_order_closure_fails_when_resolved_true_without_evidence(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        wo = report.work_order
        self._auth(self.tech1)

        res = self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {'reason': 'Fixed without attaching photo', 'resolved': 'true'},
            format='multipart',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('files', res.json()['error']['fields'])
        wo.refresh_from_db()
        self.assertEqual(wo.status, WorkOrderStatus.ASSIGNED)

    # TC-24 [FR-09 / UC-07]
    def test_tc24_work_order_closure_fails_when_reason_empty_or_over_500_chars(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        wo = report.work_order
        self._auth(self.tech1)

        empty_reason = self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {'reason': '   ', 'resolved': 'false'},
            format='multipart',
        )
        self.assertEqual(empty_reason.status_code, 400)
        self.assertIn('reason', empty_reason.json()['error']['fields'])

        long_reason = self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {'reason': 'X' * 501, 'resolved': 'false'},
            format='multipart',
        )
        self.assertEqual(long_reason.status_code, 400)
        self.assertIn('reason', long_reason.json()['error']['fields'])

    # TC-25 [FR-09 / UC-07]
    def test_tc25_work_order_closure_fails_when_file_over_10mb_or_invalid_format(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        wo = report.work_order
        self._auth(self.tech1)

        too_large = upload('big.pdf', PDF + b'0' * (10 * 1024 * 1024 - len(PDF) + 1))
        res_size = self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {'reason': 'Valid reason', 'resolved': 'true', 'files': [too_large]},
            format='multipart',
        )
        self.assertEqual(res_size.status_code, 400)
        self.assertIn('files', res_size.json()['error']['fields'])

        bad_type = upload('script.sh', b'#!/bin/sh\necho hi\n')
        res_type = self.client.post(
            f'/api/work-orders/{wo.id}/close',
            {'reason': 'Valid reason', 'resolved': 'true', 'files': [bad_type]},
            format='multipart',
        )
        self.assertEqual(res_type.status_code, 400)
        self.assertIn('files', res_type.json()['error']['fields'])

    # TC-33 [FR-04 / UC-04]
    def test_tc33_reassigning_technicians_updates_checklists_and_notifies_both(self):
        report = make_forum_report(
            self.req, self.room, self.admin, title='Reassign Test', technicians=[self.tech1]
        )
        wo = report.work_order

        self._auth(self.admin)
        res = self._dispatch(
            ('work-orders',),
            pk=wo.id,
            prefer_terms=('assign', 'technician'),
            exclude_terms=('close', 'status'),
            preferred_methods=('PUT', 'PATCH', 'POST'),
            data={'technicianIds': [self.tech2.id]},
        )
        self.assertEqual(res.status_code, 200, res.content)

        # Checklist updated: removed from tech1, added to tech2
        self._auth(self.tech1)
        self.assertEqual(
            self._dispatch(('work-orders',), preferred_methods=('GET',)).json()['items'], []
        )
        self._auth(self.tech2)
        t2_items = self._dispatch(('work-orders',), preferred_methods=('GET',)).json()['items']
        self.assertEqual([i['id'] for i in t2_items], [wo.id])

        # Notifications sent to both removed and added technicians
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.tech1,
                work_order=wo,
                type=NotificationType.TECHNICIAN_UNASSIGNED,
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.tech2,
                work_order=wo,
                type=NotificationType.TECHNICIAN_ASSIGNED,
            ).exists()
        )

    # TC-34 [FR-09 / UC-07]
    def test_tc34_work_order_closure_succeeds_with_or_without_files_when_not_resolved(self):
        # Case A: resolved=false WITHOUT files
        rep_a = make_forum_report(
            self.req, self.room, self.admin, title='Unresolved No File', technicians=[self.tech1]
        )
        wo_a = rep_a.work_order
        self._auth(self.tech1)
        res_a = self.client.post(
            f'/api/work-orders/{wo_a.id}/close',
            {'reason': 'Device slated for full replacement.', 'resolved': 'false'},
            format='multipart',
        )
        self.assertEqual(res_a.status_code, 200, res_a.content)
        self.assertTrue(
            CompletionRecord.objects.filter(work_order=wo_a, is_resolved=False).exists()
        )

        # Case B: resolved=false WITH attached file
        rep_b = make_forum_report(
            self.req, self.room, self.admin, title='Unresolved With File', technicians=[self.tech1]
        )
        wo_b = rep_b.work_order
        res_b = self.client.post(
            f'/api/work-orders/{wo_b.id}/close',
            {
                'reason': 'Attached vendor quote.',
                'resolved': 'false',
                'files': [upload('quote.pdf', PDF)],
            },
            format='multipart',
        )
        self.assertEqual(res_b.status_code, 200, res_b.content)
        rep_b.refresh_from_db()
        self.assertEqual(rep_b.status, ReportStatus.CLOSED)
        self.assertTrue(
            CompletionRecord.objects.filter(work_order=wo_b, is_resolved=False).exists()
        )