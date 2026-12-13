from threading import Barrier, Thread

from django.db import connection
from django.test import TransactionTestCase, skipUnlessDBFeature

from apps.accounts.models import UserRole
from apps.workorders.models import WorkOrder

from .exceptions import ReportNotPending
from .factories import make_location_tree, make_report, make_user
from .models import ModerationRecord
from .services import approve_report


@skipUnlessDBFeature('has_select_for_update')  # PostgreSQL; SQLite has no row locks
class ConcurrentApprovalTests(TransactionTestCase):
    serialized_rollback = True  # put the seeded tags back after the flush

    def test_two_administrators_at_once_create_one_work_order(self):
        admins = [make_user(f'boss{i}', UserRole.ADMINISTRATOR) for i in range(2)]
        tech = make_user('tech', UserRole.TECHNICIAN)
        report = make_report(make_user('req'), make_location_tree()[3])
        barrier = Barrier(2, timeout=30)
        results = []

        def approve(admin):
            try:
                barrier.wait()
                approve_report(report_id=report.id, admin=admin, priority='High',
                               technicians=[tech])
                results.append('approved')
            except ReportNotPending:
                results.append('refused')
            except Exception as exc:  # surface it in the assertion below
                results.append(repr(exc))
            finally:
                connection.close()  # each thread has its own connection

        threads = [Thread(target=approve, args=(admin,)) for admin in admins]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)

        self.assertEqual(sorted(results), ['approved', 'refused'])
        self.assertEqual(WorkOrder.objects.count(), 1)
        self.assertEqual(ModerationRecord.objects.count(), 1)