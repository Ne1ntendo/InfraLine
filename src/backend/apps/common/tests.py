from django.test import TestCase


class HealthTests(TestCase):
    def test_health_is_public(self):
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})