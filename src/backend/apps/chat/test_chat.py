from apps.common.test_base import PA4TestBase
from apps.reports.factories import make_forum_report


class ChatPA4Tests(PA4TestBase):
    # TC-26 [FR-10 / UC-09] (Automated? No in PA4 UI matrix; API chat verified here)
    def test_tc26_private_chat_sends_non_empty_and_blocks_empty_messages(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        self._auth(self.req)
        chat_id = self.client.post(
            '/api/conversations',
            {'reportId': report.id, 'technicianId': self.tech1.id},
            format='json',
        ).json()['id']

        empty_res = self.client.post(
            f'/api/conversations/{chat_id}/messages',
            {'content': '   '},
            format='json',
        )
        self.assertEqual(empty_res.status_code, 400)

        sent_res = self.client.post(
            f'/api/conversations/{chat_id}/messages',
            {'content': 'The door is open for inspection.'},
            format='json',
        )
        self.assertEqual(sent_res.status_code, 201)

        self._auth(self.tech1)
        msgs = self._items(self.client.get(f'/api/conversations/{chat_id}/messages').json())
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]['content'], 'The door is open for inspection.')

    # TC-27 [FR-10 / UC-09]
    def test_tc27_private_chat_access_blocked_for_uninvolved_third_party(self):
        report = make_forum_report(
            self.req, self.room, self.admin, technicians=[self.tech1]
        )
        self._auth(self.req)
        chat_id = self.client.post(
            '/api/conversations',
            {'reportId': report.id, 'technicianId': self.tech1.id},
            format='json',
        ).json()['id']

        # Uninvolved requester & unassigned technician cannot see the conversation (404)
        for outsider in (self.req_other, self.tech2):
            self._auth(outsider)
            self.assertEqual(
                self.client.get(f'/api/conversations/{chat_id}/messages').status_code,
                404,
            )
            self.assertEqual(
                self.client.post(
                    f'/api/conversations/{chat_id}/messages',
                    {'content': 'Intruder message'},
                    format='json',
                ).status_code,
                404,
            )

        # Administrator is blocked from private chat at the role-permission layer (403)
        self._auth(self.admin)
        self.assertEqual(
            self.client.get(f'/api/conversations/{chat_id}/messages').status_code,
            403,
        )