from rest_framework.test import APITestCase

from apps.workorders import services as wo_services
from apps.workorders.models import WorkOrder, WorkOrderStatus

from .models import Conversation, Message
from .test_base import ChatFixture


class ReadOnlyTests(ChatFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.chat = self.chat_id()
        self.chat2 = self.chat_id(technician=self.tech2)
        self.say(self.req, self.chat, 'before')

    def assert_read_only(self, chat, reason, tech=None):
        response = self.say(self.req, chat, 'late')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['code'], 'conversation_read_only')
        self.assertEqual(self.say(tech or self.tech, chat, 'late').status_code, 409)
        history = self.messages(self.req, chat)  # reading still works
        self.assertEqual(history.status_code, 200)
        self.assertTrue(history.json()['readOnly'])
        self.assertEqual(history.json()['readOnlyReason'], reason)

    def test_closing_the_work_order_makes_every_chat_read_only(self):
        wo_services.close_work_order(
            work_order_id=self.wo.id, actor=self.tech, reason='Replaced the lamp',
            resolved=False)
        self.assert_read_only(self.chat, 'work_order_closed')
        self.assert_read_only(self.chat2, 'work_order_closed', self.tech2)
        self.assertEqual(Conversation.objects.filter(is_closed=True).count(), 2)
        self.assertEqual(Message.objects.count(), 1)  # nothing slipped in

    def test_closed_chat_stays_in_the_list_as_read_only(self):
        wo_services.close_work_order(
            work_order_id=self.wo.id, actor=self.tech, reason='Done', resolved=False)
        self.client.force_authenticate(self.req)
        items = self.client.get('/api/conversations').json()['items']
        self.assertEqual(len(items), 2)
        self.assertTrue(all(i['readOnly'] for i in items))
        self.assertEqual(items[0]['readOnlyReason'], 'work_order_closed')

    def test_unassigning_the_technician_makes_only_their_chat_read_only(self):
        wo_services.set_assignments(
            work_order=self.wo, admin=self.admin, technicians=[self.tech2])
        self.assert_read_only(self.chat, 'technician_unassigned')
        self.assertEqual(self.say(self.req, self.chat2, 'still here').status_code, 201)
        self.assertEqual(self.say(self.tech2, self.chat2, 'yes').status_code, 201)
        self.assertFalse(Conversation.objects.get(pk=self.chat).is_closed)

    def test_assigning_the_technician_again_reopens_the_chat(self):
        wo_services.set_assignments(
            work_order=self.wo, admin=self.admin, technicians=[self.tech2])
        self.assertEqual(self.say(self.req, self.chat, 'x').status_code, 409)
        wo_services.set_assignments(
            work_order=self.wo, admin=self.admin, technicians=[self.tech, self.tech2])
        self.assertEqual(self.say(self.req, self.chat, 'welcome back').status_code, 201)

    def test_a_halted_work_order_keeps_the_chat_open(self):
        WorkOrder.objects.filter(pk=self.wo.pk).update(status=WorkOrderStatus.HALTED)
        self.assertEqual(self.say(self.req, self.chat, 'while halted').status_code, 201)

    def test_polling_sees_the_chat_become_read_only(self):
        last = self.messages(self.req, self.chat).json()['items'][-1]['id']
        self.assertFalse(self.messages(self.req, self.chat, f'?after={last}')
                         .json()['readOnly'])
        wo_services.close_work_order(
            work_order_id=self.wo.id, actor=self.tech, reason='Done', resolved=False)
        polled = self.messages(self.req, self.chat, f'?after={last}').json()
        self.assertEqual(polled['items'], [])
        self.assertTrue(polled['readOnly'])
