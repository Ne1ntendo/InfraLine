from apps.accounts.models import UserRole
from apps.reports.factories import make_forum_report, make_location_tree, make_user


class ChatFixture:
    """Mixin: a report with an open work order and two assigned technicians."""

    def setUp(self):
        super().setUp()
        self.admin = make_user('boss', UserRole.ADMINISTRATOR)
        self.req = make_user('req')
        self.other_req = make_user('other')
        self.tech = make_user('tech', UserRole.TECHNICIAN)
        self.tech2 = make_user('tech2', UserRole.TECHNICIAN)
        self.outsider = make_user('outsider', UserRole.TECHNICIAN)
        self.room = make_location_tree()[3]
        self.report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech, self.tech2],
            title='Projector')
        self.wo = self.report.work_order

    def start(self, user, report=None, **body):
        self.client.force_authenticate(user)
        body = {'reportId': (report or self.report).id, **body}
        return self.client.post('/api/conversations', body, format='json')

    def chat_id(self, requester=None, technician=None):
        """Start (or fetch) the chat of requester and technician and return its id."""
        requester, technician = requester or self.req, technician or self.tech
        return self.start(requester, technicianId=technician.id).json()['id']

    def say(self, user, chat_id, content='Hello'):
        self.client.force_authenticate(user)
        return self.client.post(
            f'/api/conversations/{chat_id}/messages', {'content': content}, format='json')

    def messages(self, user, chat_id, query=''):
        self.client.force_authenticate(user)
        return self.client.get(f'/api/conversations/{chat_id}/messages{query}')
