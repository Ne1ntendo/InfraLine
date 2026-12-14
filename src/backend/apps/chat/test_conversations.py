from rest_framework.test import APITestCase

from apps.reports.factories import make_forum_report, make_report
from apps.workorders.models import WorkOrder, WorkOrderStatus

from .models import Conversation
from .test_base import ChatFixture


class StartConversationTests(ChatFixture, APITestCase):
    def error(self, response, status):
        self.assertEqual(response.status_code, status)
        return response.json()['error']

    def test_requires_login(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post('/api/conversations', {}).status_code, 401)
        self.assertEqual(self.client.get('/api/conversations').status_code, 401)

    def test_requester_starts_a_chat_with_an_assigned_technician(self):
        response = self.start(self.req, technicianId=self.tech.id)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body['report'], {'id': self.report.id, 'title': 'Projector'})
        self.assertEqual(body['counterpart']['id'], self.tech.id)
        self.assertEqual(body['counterpart']['role'], 'TECHNICIAN')
        self.assertIsNone(body['lastMessage'])
        self.assertEqual(body['unreadCount'], 0)
        self.assertFalse(body['readOnly'])
        chat = Conversation.objects.get()
        self.assertEqual((chat.requester, chat.technician), (self.req, self.tech))

    def test_asking_twice_returns_the_same_chat(self):
        first = self.start(self.req, technicianId=self.tech.id)
        second = self.start(self.req, technicianId=self.tech.id)
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.json()['id'], second.json()['id'])
        self.assertEqual(Conversation.objects.count(), 1)

    def test_technician_and_requester_share_one_chat(self):
        first = self.start(self.tech)  # the technician needs no technicianId
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()['counterpart']['id'], self.req.id)
        second = self.start(self.req, technicianId=self.tech.id)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()['id'], first.json()['id'])

    def test_one_chat_per_report_and_technician(self):
        a = self.start(self.req, technicianId=self.tech.id).json()['id']
        b = self.start(self.req, technicianId=self.tech2.id).json()['id']
        self.assertNotEqual(a, b)
        self.assertEqual(Conversation.objects.count(), 2)

    def test_validation(self):
        fields = self.error(self.start(self.req), 400)['fields']
        self.assertEqual(fields['technicianId'], ['Please select a technician.'])
        fields = self.error(self.start(self.req, technicianId=self.outsider.id), 400)['fields']
        self.assertEqual(
            fields['technicianId'], ['This technician is not assigned to the report.'])
        fields = self.error(self.start(self.req, technicianId=self.admin.id), 400)['fields']
        self.assertEqual(fields['technicianId'], ['Please select a valid technician.'])
        fields = self.error(self.start(self.tech, technicianId=self.tech2.id), 400)['fields']
        self.assertEqual(fields['technicianId'], ['You can only chat as yourself.'])
        self.client.force_authenticate(self.req)
        self.assertEqual(self.client.post('/api/conversations', {}, format='json')
                         .status_code, 400)

    def test_only_participants_can_start(self):
        self.assertEqual(self.start(self.other_req, technicianId=self.tech.id).status_code, 404)
        self.assertEqual(self.start(self.outsider).status_code, 404)  # not assigned
        self.assertEqual(self.start(self.admin).status_code, 403)
        self.assertEqual(self.start(self.req, report=self.report.__class__(id=9999),
                                    technicianId=self.tech.id).status_code, 404)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_report_without_a_work_order_has_no_chat(self):
        pending = make_report(self.req, self.room, title='Pending one')
        error = self.error(self.start(self.req, report=pending, technicianId=self.tech.id), 409)
        self.assertEqual(error['code'], 'chat_not_available')

    def test_no_new_chat_once_the_work_order_is_closed(self):
        WorkOrder.objects.filter(pk=self.wo.pk).update(status=WorkOrderStatus.CLOSED)
        error = self.error(self.start(self.req, technicianId=self.tech.id), 409)
        self.assertEqual(error['code'], 'chat_not_available')

    def test_halted_work_order_still_allows_a_chat(self):
        WorkOrder.objects.filter(pk=self.wo.pk).update(status=WorkOrderStatus.HALTED)
        self.assertEqual(self.start(self.req, technicianId=self.tech.id).status_code, 201)


class ConversationListTests(ChatFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.other_report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech], title='Aircon')

    def listing(self, user, query=''):
        self.client.force_authenticate(user)
        return self.client.get(f'/api/conversations{query}')

    def test_lists_only_your_own_chats(self):
        mine = self.chat_id()
        self.assertEqual(self.start(self.tech2, report=self.report).status_code, 201)
        body = self.listing(self.req).json()
        self.assertEqual(body['total'], 2)
        self.assertEqual(self.listing(self.tech).json()['total'], 1)
        self.assertEqual(self.listing(self.tech).json()['items'][0]['id'], mine)
        self.assertEqual(self.listing(self.other_req).json()['items'], [])
        self.assertEqual(self.listing(self.outsider).json()['items'], [])

    def test_administrators_have_no_chats(self):
        self.assertEqual(self.listing(self.admin).status_code, 403)

    def test_newest_activity_first_with_last_message_and_unread_count(self):
        quiet = self.chat_id()
        busy = self.start(self.req, report=self.other_report,
                          technicianId=self.tech.id).json()['id']
        self.say(self.tech, busy, 'one')
        self.say(self.tech, busy, 'two')
        self.say(self.req, busy, 'reply')
        items = self.listing(self.req).json()['items']
        self.assertEqual([i['id'] for i in items], [busy, quiet])
        self.assertEqual(items[0]['lastMessage']['content'], 'reply')
        self.assertTrue(items[0]['lastMessage']['isMine'])
        self.assertEqual(items[0]['unreadCount'], 2)  # the technician's two
        tech_items = self.listing(self.tech).json()['items']
        self.assertEqual(tech_items[0]['unreadCount'], 1)  # the requester's reply
        self.assertEqual(tech_items[1]['unreadCount'], 0)

    def test_filter_by_report(self):
        self.chat_id()
        self.start(self.req, report=self.other_report, technicianId=self.tech.id)
        items = self.listing(self.req, f'?reportId={self.report.id}').json()['items']
        self.assertEqual([i['report']['id'] for i in items], [self.report.id])
        self.assertEqual(self.listing(self.req, '?reportId=abc').status_code, 400)

    def test_list_query_count_does_not_grow_with_chats(self):
        first = self.chat_id()
        self.say(self.tech, first)
        with self.assertNumQueries(5):  # count, page, last messages, work orders, assignments
            self.listing(self.req)
        second = self.start(self.req, report=self.other_report,
                            technicianId=self.tech.id).json()['id']
        self.say(self.tech, second)
        with self.assertNumQueries(5):
            self.listing(self.req)
