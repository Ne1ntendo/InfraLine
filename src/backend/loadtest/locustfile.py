"""NFR-01 (forum P95 <= 2 s) and NFR-05 (>= 99% non-5xx) with 10 concurrent users.

    pip install -r loadtest/requirements.txt
    python manage.py seed_loadtest --password "<secret>"      # against the DEPLOYED database
    set LOADTEST_PASSWORD=<secret>                             # PowerShell: $env:LOADTEST_PASSWORD="<secret>"
    locust -f loadtest/locustfile.py --headless -u 10 -r 10 -t 2m --reset-stats \\
           --host https://YOUR-APP.onrender.com --csv loadtest/result

The test first waits for /api/health (Render's free tier sleeps and the first request can
take about a minute) and --reset-stats drops the ramp-up, so cold-start time is not
counted. The run exits with code 1 if either requirement is missed.
"""
import itertools
import os
import random
import time

import requests
from locust import HttpUser, between, events, task
from locust.exception import StopUser

PASSWORD = os.environ.get('LOADTEST_PASSWORD')
REQUESTERS = 22
FORUM = '/api/forum/reports'
P95_LIMIT_MS = 2000
MAX_FAILURE_RATIO = 0.01
_counter = itertools.count()


@events.test_start.add_listener
def warm_up(environment, **kwargs):
    if not PASSWORD:
        raise SystemExit('Set LOADTEST_PASSWORD first.')
    host = environment.host.rstrip('/')
    deadline = time.time() + 180
    while time.time() < deadline:
        try:
            if requests.get(f'{host}/api/health', timeout=60).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(5)
    raise SystemExit(f'{host}/api/health did not answer within 3 minutes.')


class Requester(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        username = f'lt_req{next(_counter) % REQUESTERS + 1:02d}'
        with self.client.post(
                '/api/auth/login', json={'identifier': username, 'password': PASSWORD},
                name='/api/auth/login', catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f'login failed: {response.status_code}')
                raise StopUser()
            self.client.headers['Authorization'] = f'Token {response.json()["token"]}'
        self.report_ids = []

    @task(10)
    def forum(self):  # the forum page: every post in one request
        with self.client.get(FORUM, params={'pageSize': 100}, name=FORUM,
                             catch_response=True) as response:
            if response.status_code == 200:
                self.report_ids = [item['id'] for item in response.json()['items']]
                response.success()
            else:
                response.failure(str(response.status_code))

    @task(4)
    def forum_sidebar(self):
        self.client.get('/api/forum/counts', name='/api/forum/counts')
        self.client.get('/api/forum/locations', name='/api/forum/locations')

    @task(3)
    def header(self):
        self.client.get('/api/header-counts', name='/api/header-counts')

    @task(2)
    def notifications(self):
        self.client.get('/api/notifications', name='/api/notifications')

    @task(3)
    def report_detail(self):
        if self.report_ids:
            self.client.get(f'/api/reports/{random.choice(self.report_ids)}',
                            name='/api/reports/{id}')

    @task(1)
    def history(self):
        self.client.get('/api/history', name='/api/history')


@events.quitting.add_listener
def verdict(environment, **kwargs):
    stats = environment.stats
    forum = stats.get(FORUM, 'GET')
    p95 = forum.get_response_time_percentile(0.95) if forum.num_requests else None
    ratio = stats.total.fail_ratio
    ok = p95 is not None and p95 <= P95_LIMIT_MS and ratio <= MAX_FAILURE_RATIO
    print(f'\nNFR-01 forum P95: {p95} ms (limit {P95_LIMIT_MS})  ->  '
          f'{"PASS" if p95 is not None and p95 <= P95_LIMIT_MS else "FAIL"}')
    print(f'NFR-05 failures: {ratio:.2%} of {stats.total.num_requests} requests '
          f'(limit {MAX_FAILURE_RATIO:.0%})  ->  {"PASS" if ratio <= MAX_FAILURE_RATIO else "FAIL"}')
    if not ok:
        environment.process_exit_code = 1