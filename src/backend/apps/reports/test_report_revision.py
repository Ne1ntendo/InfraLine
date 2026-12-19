from apps.common.test_base import PA4TestBase
from apps.notifications.models import Notification, NotificationType
from apps.reports.factories import make_forum_report
from apps.reports.models import ReportRevision, ReportStatus, RevisionStatus
from apps.reports.services import submit_revision
from apps.workorders.models import WorkOrder, WorkOrderStatus


class ReportRevisionsPA4Tests(PA4TestBase):
    # TC-28 [FR-05 / UC-02]
    def test_tc28_editing_approved_report_archives_post_halts_wo_and_notifies_techs(self):
        report = make_forum_report(
            self.req,
            self.room,
            self.admin,
            title='Original Post Title',
            technicians=[self.tech1],
        )
        wo = report.work_order

        self._auth(self.req)
        res = self._dispatch(
            ('reports',),
            pk=report.id,
            prefer_terms=('edit', 'revision'),
            exclude_terms=('approve', 'reject', 'priority', 'tags'),
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={
                'title': 'Edited Post Title',
                'description': 'Updated fault description.',
                'locationId': self.room.id,
                'tagIds': [self.tag_elec.id],
            },
        )
        self.assertIn(res.status_code, (200, 201), res.content)

        report.refresh_from_db()
        wo.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertEqual(report.title, 'Original Post Title')
        self.assertEqual(wo.status, WorkOrderStatus.HALTED)
        self.assertTrue(
            ReportRevision.objects.filter(
                report=report, status=RevisionStatus.PENDING
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.tech1,
                work_order=wo,
                type=NotificationType.WORK_ORDER_HALTED,
            ).exists()
        )

    # TC-29 [FR-05 / UC-02]
    def test_tc29_report_edit_blocked_when_invalid_not_author_or_closed(self):
        report = make_forum_report(
            self.req,
            self.room,
            self.admin,
            title='Approved Report',
            technicians=[self.tech1],
        )

        # 1. Another user (not the author) -> 403
        self._auth(self.req_other)
        not_author = self._dispatch(
            ('reports',),
            pk=report.id,
            prefer_terms=('edit', 'revision'),
            exclude_terms=('approve', 'reject', 'priority', 'tags'),
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={
                'title': 'Hijacked Edit',
                'description': 'Should be forbidden.',
                'locationId': self.room.id,
            },
        )
        self.assertEqual(not_author.status_code, 403)

        # 2. Invalid field (blank title) -> 400
        self._auth(self.req)
        invalid_field = self._dispatch(
            ('reports',),
            pk=report.id,
            prefer_terms=('edit', 'revision'),
            exclude_terms=('approve', 'reject', 'priority', 'tags'),
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={
                'title': '',
                'description': 'Valid description',
                'locationId': self.room.id,
            },
        )
        self.assertEqual(invalid_field.status_code, 400)

        # 3. Closed report -> 409
        report.status = ReportStatus.CLOSED
        report.save()
        closed_edit = self._dispatch(
            ('reports',),
            pk=report.id,
            prefer_terms=('edit', 'revision'),
            exclude_terms=('approve', 'reject', 'priority', 'tags'),
            preferred_methods=('PATCH', 'PUT', 'POST'),
            data={
                'title': 'Edit After Close',
                'description': 'Should fail with 409.',
                'locationId': self.room.id,
            },
        )
        self.assertEqual(closed_edit.status_code, 409)

    # TC-31 [FR-07 / UC-02, UC-03]
    def test_tc31_approving_edited_report_sets_updated_and_keeps_old_revision(self):
        report = make_forum_report(
            self.req,
            self.room,
            self.admin,
            title='Old Version Title',
            technicians=[self.tech1],
        )
        rev = submit_revision(
            report_id=report.id,
            actor=self.req,
            title='New Version Title',
            description='Updated details.',
            location=self.room,
            tags=[self.tag_it],
        )

        self._auth(self.admin)
        res = self.client.post(f'/api/reports/{report.id}/approve', {}, format='json')
        self.assertEqual(res.status_code, 200, res.content)

        report.refresh_from_db()
        rev.refresh_from_db()
        wo = WorkOrder.objects.get(report=report)
        self.assertEqual(report.title, 'New Version Title')
        self.assertEqual(report.status, ReportStatus.APPROVED)
        self.assertTrue(report.is_updated)  # displays "[Updated]" badge
        self.assertEqual(rev.status, RevisionStatus.APPROVED)
        self.assertEqual(wo.status, WorkOrderStatus.ASSIGNED)

    # TC-32 [FR-07 / UC-02, UC-03]
    def test_tc32_rejecting_edited_report_restores_old_version_wo_and_notifies_techs(self):
        report = make_forum_report(
            self.req,
            self.room,
            self.admin,
            title='Original Version Title',
            wo_status=WorkOrderStatus.IN_PROGRESS,
            technicians=[self.tech1],
        )
        rev = submit_revision(
            report_id=report.id,
            actor=self.req,
            title='Rejected Edit Title',
            description='Should be discarded.',
            location=self.room,
            tags=[self.tag_plumb],
        )

        self._auth(self.admin)
        res = self._dispatch(
            ('reports', 'reject'),
            pk=report.id,
            preferred_methods=('POST',),
            data={'reason': 'Edit is inaccurate.'},
        )
        self.assertEqual(res.status_code, 200, res.content)

        report.refresh_from_db()
        rev.refresh_from_db()
        wo = WorkOrder.objects.get(report=report)
        self.assertEqual(report.title, 'Original Version Title')
        self.assertEqual(report.status, ReportStatus.APPROVED)
        self.assertFalse(report.is_updated)
        self.assertEqual(rev.status, RevisionStatus.REJECTED)
        self.assertEqual(wo.status, WorkOrderStatus.IN_PROGRESS)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.tech1,
                work_order=wo,
                type=NotificationType.WORK_ORDER_RESTORED,
            ).exists()
        )