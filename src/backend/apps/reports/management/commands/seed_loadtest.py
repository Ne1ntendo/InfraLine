"""LOAD TEST DATA: 30 accounts and 40 reports, matching NFR-03 and NFR-06.

    python manage.py seed_catalog
    python manage.py seed_loadtest --password "<a secret you choose>"
    ... run the load test / attack suite ...
    python manage.py seed_loadtest --deactivate        # switch the accounts off again

The accounts are lt_admin01-02, lt_tech01-06 and lt_req01-22. Safe to repeat. Use a real
secret as the password: on the deployed database these accounts are live until deactivated.
"""
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management.base import BaseCommand, CommandError
from django.test import override_settings

from apps.accounts.models import AccountStatus, User, UserRole
from apps.catalog.models import Location, Tag
from apps.chat.services import send_message, start_conversation
from apps.reports.models import Report
from apps.reports.services import approve_report, create_report
from apps.workorders.models import WorkOrder
from apps.workorders.services import close_work_order, update_status

PREFIX = '[loadtest]'
ADMINS, TECHS, REQUESTERS = 2, 6, 22  # 30 accounts
REPORTS = 40
PRIORITIES = ('High', 'Medium', 'Low')


def kind_of(i):
    if i >= 36:
        return 'closed'
    if i >= 26:
        return 'pending'
    if i >= 16:
        return 'in_progress'
    return 'assigned'


class Command(BaseCommand):
    help = 'Create load-test accounts and reports. Run seed_catalog first.'

    def add_arguments(self, parser):
        parser.add_argument('--password', default=os.environ.get('LOADTEST_PASSWORD'))
        parser.add_argument('--deactivate', action='store_true',
                            help='Set every lt_ account to INACTIVE and stop.')

    def handle(self, *args, password=None, deactivate=False, **options):
        if deactivate:
            count = User.objects.filter(username__startswith='lt_').update(
                status=AccountStatus.INACTIVE, is_active=False)
            self.stdout.write(f'Deactivated {count} accounts.')
            return
        if not password:
            raise CommandError('Pass --password or set LOADTEST_PASSWORD.')
        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise CommandError('; '.join(exc.messages))

        rooms = list(Location.objects.filter(is_active=True, children__isnull=True))
        tags = list(Tag.objects.all())
        if not rooms or not tags:
            raise CommandError('Run `python manage.py seed_catalog` first.')

        admins = [self.account(f'lt_admin{n:02d}', UserRole.ADMINISTRATOR, password)
                  for n in range(1, ADMINS + 1)]
        techs = [self.account(f'lt_tech{n:02d}', UserRole.TECHNICIAN, password)
                 for n in range(1, TECHS + 1)]
        reqs = [self.account(f'lt_req{n:02d}', UserRole.REQUESTER, password)
                for n in range(1, REQUESTERS + 1)]
        self.stdout.write(f'Accounts ready: {len(admins) + len(techs) + len(reqs)}')

        existing = Report.objects.filter(title__startswith=PREFIX).count()
        # The test never emails real people; closing a work order would queue an email.
        with override_settings(
                EMAIL_CLIENT='apps.notifications.email_client.InMemoryEmailClient'):
            for i in range(existing, REPORTS):
                self.make_report(i, reqs, techs, admins, rooms, tags)
        self.stdout.write(f'Reports: {Report.objects.filter(title__startswith=PREFIX).count()}')

        first = Report.objects.filter(title=f'{PREFIX} Report 01').first()
        if first is not None:
            chat, created = start_conversation(
                actor=reqs[0], report_id=first.id, technician_id=techs[0].id)
            if created:
                send_message(actor=reqs[0], conversation_id=chat.id,
                             content='Hello, is the room open?')
                send_message(actor=techs[0], conversation_id=chat.id, content='On my way.')
        self.stdout.write(self.style.SUCCESS('Load-test data is ready.'))

    def account(self, username, role, password):
        user = User.objects.filter(username=username).first()
        if user is None:
            return User.objects.create_user(
                username, f'{username}@loadtest.invalid', password,
                full_name=username.replace('_', ' ').title(), role=role)
        user.role, user.status = role, AccountStatus.ACTIVE
        user.set_password(password)  # also revokes the old token
        user.save()
        return user

    def make_report(self, i, reqs, techs, admins, rooms, tags):
        report = create_report(
            requester=reqs[i % REQUESTERS], title=f'{PREFIX} Report {i + 1:02d}',
            description='Generated for the load test.', location=rooms[i % len(rooms)],
            tags=[tags[i % len(tags)]])
        kind = kind_of(i)
        if kind == 'pending':
            return
        assigned = [techs[i % TECHS], techs[(i + 1) % TECHS]]
        approve_report(report_id=report.id, admin=admins[i % ADMINS],
                       priority=PRIORITIES[i % 3], technicians=assigned)
        work_order = WorkOrder.objects.get(report=report)
        if kind == 'in_progress':
            update_status(work_order_id=work_order.id, actor=assigned[0], status='in_progress')
        elif kind == 'closed':
            close_work_order(work_order_id=work_order.id, actor=assigned[0],
                             reason='Load test closure.', resolved=False)