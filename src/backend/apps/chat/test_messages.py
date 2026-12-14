from rest_framework.test import APITestCase

from .models import Message
from .services import MESSAGE_MAX
from .test_base import ChatFixture


class SendMessageTests(ChatFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.chat = self.chat_id()

    def fields(self, response):
        self.assertEqual(response.status_code, 400)
        return response.json()['error']['fields']

    def test_both_participants_can_send(self):
        first = self.say(self.req, self.chat, '  The projector is dead  ')
        self.assertEqual(first.status_code, 201)
        body = first.json()
        self.assertEqual(body['content'], 'The projector is dead')  # trimmed
        self.assertEqual(body['senderId'], self.req.id)
        self.assertTrue(body['isMine'])
        self.assertIsNone(body['readAt'])
        second = self.say(self.tech, self.chat, 'On my way')
        self.assertEqual(second.status_code, 201)
        self.assertEqual(second.json()['senderId'], self.tech.id)
        self.assertEqual(Message.objects.count(), 2)

    def test_validation_messages(self):
        for content in ('', '   \n '):
            self.assertEqual(self.fields(self.say(self.req, self.chat, content))['content'],
                             ['Please enter a message.'])
        self.client.force_authenticate(self.req)
        response = self.client.post(
            f'/api/conversations/{self.chat}/messages', {}, format='json')
        self.assertEqual(self.fields(response)['content'], ['Please enter a message.'])
        too_long = self.say(self.req, self.chat, 'x' * (MESSAGE_MAX + 1))
        self.assertEqual(self.fields(too_long)['content'],
                         ['The message is too long (max 2000 characters).'])
        self.assertEqual(self.say(self.req, self.chat, 'x' * MESSAGE_MAX).status_code, 201)
        self.assertEqual(Message.objects.count(), 1)

    def test_only_the_two_participants_have_access(self):
        self.say(self.req, self.chat, 'private')
        for user in (self.other_req, self.tech2, self.outsider):
            self.assertEqual(self.say(user, self.chat).status_code, 404)
            self.assertEqual(self.messages(user, self.chat).status_code, 404)
        # administrators are not participants
        self.assertEqual(self.say(self.admin, self.chat).status_code, 403)
        self.assertEqual(self.messages(self.admin, self.chat).status_code, 403)
        self.assertEqual(Message.objects.count(), 1)

    def test_unknown_chat_and_anonymous(self):
        self.assertEqual(self.say(self.req, 9999).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(
            f'/api/conversations/{self.chat}/messages').status_code, 401)
        self.assertEqual(self.client.post(
            f'/api/conversations/{self.chat}/messages', {'content': 'x'}).status_code, 401)


class ReadMessagesTests(ChatFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.chat = self.chat_id()
        self.ids = [self.say(self.req if n % 2 == 0 else self.tech, self.chat, f'm{n}')
                    .json()['id'] for n in range(6)]

    def contents(self, response):
        return [m['content'] for m in response.json()['items']]

    def test_oldest_first_and_default_is_the_latest_page(self):
        response = self.messages(self.req, self.chat)
        self.assertEqual(self.contents(response), [f'm{n}' for n in range(6)])
        self.assertFalse(response.json()['hasMore'])
        self.assertFalse(response.json()['readOnly'])
        self.assertIsNone(response.json()['readOnlyReason'])

    def test_limit_and_before_page_backwards(self):
        latest = self.messages(self.req, self.chat, '?limit=2')
        self.assertEqual(self.contents(latest), ['m4', 'm5'])
        self.assertTrue(latest.json()['hasMore'])
        older = self.messages(self.req, self.chat, f'?limit=2&before={self.ids[4]}')
        self.assertEqual(self.contents(older), ['m2', 'm3'])
        oldest = self.messages(self.req, self.chat, f'?limit=5&before={self.ids[2]}')
        self.assertEqual(self.contents(oldest), ['m0', 'm1'])
        self.assertFalse(oldest.json()['hasMore'])

    def test_after_returns_only_new_messages_for_polling(self):
        polled = self.messages(self.req, self.chat, f'?after={self.ids[3]}')
        self.assertEqual(self.contents(polled), ['m4', 'm5'])
        nothing = self.messages(self.req, self.chat, f'?after={self.ids[5]}')
        self.assertEqual(nothing.json()['items'], [])
        self.say(self.tech, self.chat, 'new')
        again = self.messages(self.req, self.chat, f'?after={self.ids[5]}')
        self.assertEqual(self.contents(again), ['new'])

    def test_bad_query_parameters(self):
        for query in ('?after=x', '?before=-1', '?limit=0', '?limit=101',
                      f'?after=1&before={self.ids[5]}'):
            self.assertEqual(self.messages(self.req, self.chat, query).status_code, 400,
                             query)

    def test_opening_a_chat_marks_the_other_persons_messages_read(self):
        self.assertEqual(Message.objects.filter(read_at__isnull=False).count(), 0)
        response = self.messages(self.req, self.chat)
        by_sender = {m['content']: m for m in response.json()['items']}
        self.assertIsNone(by_sender['m0']['readAt'])  # the requester's own message
        self.assertIsNotNone(by_sender['m1']['readAt'])  # the technician's, now read
        self.assertEqual(Message.objects.filter(
            read_at__isnull=False, sender=self.tech).count(), 3)
        self.assertEqual(Message.objects.filter(
            read_at__isnull=False, sender=self.req).count(), 0)

    def test_the_first_read_time_is_kept(self):
        self.messages(self.req, self.chat)
        first = Message.objects.get(pk=self.ids[1]).read_at
        self.messages(self.req, self.chat)
        self.assertEqual(Message.objects.get(pk=self.ids[1]).read_at, first)

    def test_the_sender_sees_when_the_other_person_read_it(self):
        self.messages(self.tech, self.chat)  # the technician opens the chat
        mine = [m for m in self.messages(self.req, self.chat).json()['items']
                if m['isMine']]
        self.assertTrue(all(m['readAt'] for m in mine))

    def test_unread_counts_in_the_header(self):
        self.client.force_authenticate(self.req)
        self.assertEqual(self.client.get('/api/header-counts').json()['unreadMessages'], 3)
        self.messages(self.req, self.chat)
        self.assertEqual(self.client.get('/api/header-counts').json()['unreadMessages'], 0)
        self.client.force_authenticate(self.tech)
        self.assertEqual(self.client.get('/api/header-counts').json()['unreadMessages'], 3)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/header-counts').json()['unreadMessages'], 0)
