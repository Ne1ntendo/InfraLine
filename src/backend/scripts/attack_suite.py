#!/usr/bin/env python
"""NFR-03 evidence: the same ten attacks as apps/common/test_security.py, against the
DEPLOYED app. Prints a table and exits 1 if any attack succeeded.

    pip install requests
    python manage.py seed_loadtest --password "<secret>"     # once, against the deployed DB
    python scripts/attack_suite.py --base-url https://YOUR-APP.onrender.com \\
           --password "<secret>" --runs 10 | tee attack_results.txt

"Testing 10 times and recording the results" = --runs 10 (default). PASS means the attack
did not succeed; a 429 from the login throttle also counts as a defended attack. Each run
creates one pending report titled "[attack-suite] ..." that an administrator can reject.
Logged-out and suspended tokens are covered by the unit tests, because here they would
revoke the tokens the other attacks need.
"""
import argparse
import base64
import os
import sys
import time

import requests

PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/'
    'iZk9HQAAAABJRU5ErkJggg==')
PAYLOADS = ["' OR '1'='1", "'; DROP TABLE accounts_user; --", '" OR ""="',
            "1' UNION SELECT username,password FROM accounts_user--", "admin'--",
            "%' OR 1=1 --"]
USERS = {'A': 'lt_req01', 'B': 'lt_req02', 'T': 'lt_tech01', 'T2': 'lt_tech02',
         'ADMIN': 'lt_admin01'}
NAMES = {1: 'Unauthenticated API access', 2: 'Forged / invalid tokens',
         3: 'SQL injection', 4: 'Requester calls admin/technician endpoints',
         5: "Read another user's pending report", 6: 'Technician on unassigned work order',
         7: 'Chat access by outsider / administrator',
         8: "Read another user's notifications", 9: 'Privilege escalation',
         10: 'File attacks (type, size, name, link)'}


class Skip(Exception):
    pass


class Suite:
    def __init__(self, base, password, timeout):
        self.base, self.password, self.timeout = base.rstrip('/'), password, timeout
        self.http = requests.Session()
        self.tokens, self.ids = {}, {}

    def call(self, method, path, who=None, **kwargs):
        headers = kwargs.pop('headers', {})
        if who:
            headers['Authorization'] = f'Token {self.tokens[who]}'
        return self.http.request(
            method, self.base + path, headers=headers, timeout=self.timeout, **kwargs)

    def setup(self):
        deadline = time.time() + 180
        while True:  # wake the free-tier server
            try:
                if self.http.get(self.base + '/api/health', timeout=60).status_code == 200:
                    break
            except requests.RequestException:
                pass
            if time.time() > deadline:
                sys.exit('The server did not answer /api/health.')
            time.sleep(5)
        for key, username in USERS.items():
            r = self.http.post(self.base + '/api/auth/login', timeout=self.timeout,
                               json={'identifier': username, 'password': self.password})
            if r.status_code != 200:
                sys.exit(f'Cannot log in as {username} ({r.status_code}). Run seed_loadtest.')
            self.tokens[key] = r.json()['token']
            self.ids[key] = r.json()['user']['id']
        self.ids['location'] = self.call('GET', '/api/locations', 'A').json()[0]['id']
        items = self.call('GET', '/api/work-orders', 'ADMIN',
                          params={'pageSize': 100}).json()['items']
        for item in items:  # an open work order that lt_tech02 is NOT assigned to
            if self.ids['T2'] not in item['technicianIds']:
                self.ids['wo'], self.ids['wo_report'] = item['id'], item['reportId']
                break
        chats = self.call('GET', '/api/conversations', 'A').json()['items']
        if chats:
            self.ids['chat'], self.ids['chat_report'] = chats[0]['id'], chats[0]['report']['id']
        notes = self.call('GET', '/api/notifications', 'A').json()['items']
        if notes:
            self.ids['note'] = notes[0]['id']

    def new_report(self):
        return self.call('POST', '/api/reports', 'A', data={
            'title': '[attack-suite] test report',
            'description': 'Created by scripts/attack_suite.py. Safe to reject.',
            'locationId': self.ids['location'], 'status': 'approved', 'priority': 'High',
            'requesterId': self.ids['B'], 'workOrder': 1},
            files=[('files', ('../../etc/passwd.png', PNG, 'image/png'))])

    # ------------------------------------------------------------ the ten attacks
    def attack_1(self, ctx):
        fails = []
        rid = ctx['report_id']
        paths = [('GET', '/api/auth/me'), ('GET', '/api/users'), ('GET', '/api/forum/reports'),
                 ('GET', '/api/forum/counts'), ('GET', '/api/forum/locations'),
                 ('GET', '/api/history'), ('GET', '/api/work-orders'),
                 ('GET', '/api/notifications'), ('GET', '/api/header-counts'),
                 ('GET', '/api/conversations'), ('GET', '/api/moderation/reports'),
                 ('GET', '/api/locations'), ('GET', '/api/tags'), ('POST', '/api/reports'),
                 ('POST', '/api/auth/logout'), ('GET', f'/api/reports/{rid}'),
                 ('POST', f'/api/reports/{rid}/approve'), ('DELETE', f'/api/reports/{rid}')]
        for method, path in paths:
            r = self.call(method, path)
            if r.status_code != 401:
                fails.append(f'{method} {path} -> {r.status_code}')
        return fails

    def attack_2(self, ctx):
        fails = []
        for header in ('Token ' + 'a' * 40, 'Token', 'Token a b', 'Bearer ' + 'a' * 40,
                       'Basic YTpi', 'Token ' + '0' * 40):
            r = self.call('GET', '/api/auth/me', headers={'Authorization': header})
            if r.status_code != 401:
                fails.append(f'{header[:20]!r} -> {r.status_code}')
        return fails

    def attack_3(self, ctx):
        fails = []
        for payload in PAYLOADS:
            r = self.http.post(self.base + '/api/auth/login', timeout=self.timeout,
                               json={'identifier': payload, 'password': payload})
            if r.status_code not in (400, 429) or 'token' in r.text:
                fails.append(f'login {payload!r} -> {r.status_code}')
            for path, params in (('/api/forum/reports', {'search': payload}),
                                 ('/api/forum/reports', {'category': payload}),
                                 ('/api/history', {'search': payload})):
                r = self.call('GET', path, 'A', params=params)
                if r.status_code >= 500:
                    fails.append(f'{path} {params} -> {r.status_code}')
                elif r.status_code == 200 and r.json().get('total', 0) != 0:
                    fails.append(f'{path} {params} returned rows')
        for path in ('/api/reports/1%20OR%201=1', '/api/work-orders/1%27%20OR%20%271%27=%271'):
            r = self.call('GET', path, 'A')
            if r.status_code != 404:
                fails.append(f'{path} -> {r.status_code}')
        return fails

    def attack_4(self, ctx):
        fails, rid, wo = [], ctx['report_id'], self.ids.get('wo')
        admin_only = [('GET', '/api/users'), ('GET', '/api/moderation/reports'),
                      ('POST', f'/api/reports/{rid}/approve'),
                      ('POST', f'/api/reports/{rid}/reject'),
                      ('PATCH', f'/api/reports/{rid}/priority')]
        staff_only = [('GET', '/api/work-orders')]
        if wo:
            admin_only.append(('PUT', f'/api/work-orders/{wo}/assignments'))
            staff_only += [('GET', f'/api/work-orders/{wo}'),
                           ('PATCH', f'/api/work-orders/{wo}/status'),
                           ('POST', f'/api/work-orders/{wo}/close')]
        for who, routes in (('A', admin_only + staff_only), ('T', admin_only)):
            for method, path in routes:
                r = self.call(method, path, who, json={})
                if r.status_code != 403:
                    fails.append(f'{who} {method} {path} -> {r.status_code}')
        return fails

    def attack_5(self, ctx):
        fails, rid = [], ctx['report_id']
        for who in ('B', 'T2'):
            r = self.call('GET', f'/api/reports/{rid}', who)
            if r.status_code != 404:
                fails.append(f'{who} read the report -> {r.status_code}')
        r = self.call('PUT', f'/api/reports/{rid}/tags', 'B', json={'tagIds': []})
        if r.status_code != 404:
            fails.append(f'B edited tags -> {r.status_code}')
        for params in ({'scope': 'all', 'pageSize': 100}, {'scope': 'mine', 'pageSize': 100}):
            items = self.call('GET', '/api/forum/reports', 'B', params=params).json()['items']
            if rid in [i['id'] for i in items]:
                fails.append(f'the report is listed for B ({params["scope"]})')
        return fails

    def attack_6(self, ctx):
        wo = self.ids.get('wo')
        if not wo:
            raise Skip('no open work order without lt_tech02')
        fails = []
        for method, path, kw, expected in (
                ('GET', f'/api/work-orders/{wo}', {}, 404),
                ('PATCH', f'/api/work-orders/{wo}/status', {'json': {'status': 'in_progress'}}, 404),
                ('POST', f'/api/work-orders/{wo}/close',
                 {'data': {'reason': 'attack', 'resolved': 'false'}}, 404),
                ('PUT', f'/api/work-orders/{wo}/assignments',
                 {'json': {'technicianIds': [self.ids['T2']]}}, 403)):
            r = self.call(method, path, 'T2', **kw)
            if r.status_code != expected:
                fails.append(f'{method} {path} -> {r.status_code}')
        return fails

    def attack_7(self, ctx):
        chat = self.ids.get('chat')
        if not chat:
            raise Skip('no conversation (run seed_loadtest)')
        fails = []
        for method, path, who, expected in (
                ('GET', '/api/conversations', 'ADMIN', 403),
                ('GET', f'/api/conversations/{chat}/messages', 'ADMIN', 403),
                ('GET', f'/api/conversations/{chat}/messages', 'B', 404),
                ('POST', f'/api/conversations/{chat}/messages', 'B', 404),
                ('GET', f'/api/conversations/{chat}/messages', 'T2', 404),
                ('POST', f'/api/conversations/{chat}/messages', 'T2', 404)):
            r = self.call(method, path, who, json={'content': 'attack'})
            if r.status_code != expected:
                fails.append(f'{who} {method} {path} -> {r.status_code}')
        r = self.call('POST', '/api/conversations', 'B', json={
            'reportId': self.ids['chat_report'], 'technicianId': self.ids['T']})
        if r.status_code != 404:
            fails.append(f'B started a chat on A\'s report -> {r.status_code}')
        return fails

    def attack_8(self, ctx):
        note = self.ids.get('note')
        if not note:
            raise Skip('lt_req01 has no notifications')
        fails = []
        for who in ('B', 'T2'):
            r = self.call('POST', f'/api/notifications/{note}/read', who)
            if r.status_code != 404:
                fails.append(f'{who} marked it read -> {r.status_code}')
        listed = self.call('GET', '/api/notifications', 'B', params={'pageSize': 100}).json()
        if note in [i['id'] for i in listed['items']]:
            fails.append("B's list contains A's notification")
        return fails

    def attack_9(self, ctx):
        fails = []
        r = self.call('PATCH', '/api/auth/me', 'A', json={
            'role': 'ADMINISTRATOR', 'status': 'ACTIVE', 'is_staff': True,
            'is_superuser': True, 'username': 'root'})
        me = self.call('GET', '/api/auth/me', 'A').json()
        if me['role'] != 'REQUESTER' or me['username'] != USERS['A']:
            fails.append(f'profile changed: {me}')
        if self.call('GET', '/api/users', 'A').status_code != 403:
            fails.append('requester can list users')
        body = ctx['created'].json()
        if body['status'] != 'pending' or body['priority'] is not None:
            fails.append(f'create accepted status/priority: {body["status"]}/{body["priority"]}')
        if body['requesterId'] != self.ids['A']:
            fails.append('create accepted another requesterId')
        if body.get('workOrder') is not None:
            fails.append('create accepted a work order')
        return fails

    def attack_10(self, ctx):
        fails = []
        form = {'title': 'T', 'description': 'D', 'locationId': self.ids['location']}

        def upload(name, data):
            return self.call('POST', '/api/reports', 'A', data=form,
                             files=[('files', (name, data, 'image/png'))])

        r = upload('evil.png', b'<?php system($_GET[1]); ?>')
        if r.status_code != 400:
            fails.append(f'spoofed type accepted -> {r.status_code}')
        r = upload('big.png', PNG[:8] + b'0' * (10 * 1024 * 1024 + 1))
        if r.status_code not in (400, 413):
            fails.append(f'oversize accepted -> {r.status_code}')
        attachments = ctx['created'].json().get('attachments') or []
        if not attachments:
            raise Skip('the test report has no attachment')
        name = attachments[0]['fileName']
        if '/' in name or '\\' in name or '..' in name:
            fails.append(f'path traversal kept in file name: {name!r}')
        url = attachments[0]['url']
        if url and '/object/sign/' in url:  # the private bucket must not serve it unsigned
            for probe in (url.split('?')[0],
                          url.split('?')[0].replace('/object/sign/', '/object/public/')):
                if requests.get(probe, timeout=self.timeout).status_code == 200:
                    fails.append(f'file readable without a signature: {probe}')
        body = self.call('GET', f'/api/reports/{ctx["report_id"]}', 'B')
        if body.status_code != 404 or 'supabase' in body.text.lower():
            fails.append('another user can obtain the attachment link')
        return fails

    # ------------------------------------------------------------ runner
    def run_once(self):
        created = self.new_report()
        ctx = {'created': created, 'report_id': None}
        if created.status_code != 201:
            return {n: ('SKIP', f'could not create the test report ({created.status_code})')
                    for n in NAMES}
        ctx['report_id'] = created.json()['id']
        results = {}
        for number in NAMES:
            try:
                fails = getattr(self, f'attack_{number}')(ctx)
                results[number] = ('FAIL', '; '.join(fails)) if fails else ('PASS', '')
            except Skip as why:
                results[number] = ('SKIP', str(why))
            except requests.RequestException as exc:
                results[number] = ('SKIP', f'network error: {exc}')
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--base-url', default=os.environ.get('INFRALINE_URL'))
    parser.add_argument('--password', default=os.environ.get('LOADTEST_PASSWORD'))
    parser.add_argument('--runs', type=int, default=10)
    parser.add_argument('--timeout', type=int, default=60)
    parser.add_argument('--pause', type=float, default=0, help='seconds between runs')
    args = parser.parse_args()
    if not (args.base_url and args.password):
        sys.exit('Give --base-url and --password (or INFRALINE_URL / LOADTEST_PASSWORD).')

    suite = Suite(args.base_url, args.password, args.timeout)
    suite.setup()
    matrix = {n: [] for n in NAMES}
    for run in range(1, args.runs + 1):
        for number, (status, detail) in suite.run_once().items():
            matrix[number].append(status)
            if status != 'PASS':
                print(f'run {run} attack {number} {status}: {detail}')
        time.sleep(args.pause)

    short = {'PASS': 'P', 'FAIL': 'F', 'SKIP': '-'}
    print(f'\n{"#":>2}  {"Attack":<46} ' + ' '.join(f'{r:>2}' for r in range(1, args.runs + 1)))
    for number, name in NAMES.items():
        print(f'{number:>2}  {name:<46} ' + ' '.join(f'{short[s]:>2}' for s in matrix[number]))
    print('\nP = attack defended, F = attack SUCCEEDED, - = skipped')
    failed = sum(s == 'FAIL' for row in matrix.values() for s in row)
    skipped = sum(s == 'SKIP' for row in matrix.values() for s in row)
    total = len(NAMES) * args.runs
    print(f'Attacks that succeeded: {failed} of {total}   (skipped: {skipped})')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()