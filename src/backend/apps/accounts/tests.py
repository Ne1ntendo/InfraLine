from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework.test import APITestCase

from .models import AccountStatus, User, UserRole

PASSWORD = 'Passw0rd!'


class AuthTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            'an', 'an@example.com', PASSWORD, full_name='An')

    def login(self, identifier='an', password=PASSWORD):
        return self.client.post(
            '/api/auth/login', {'identifier': identifier, 'password': password})

    def use_token(self):
        token = self.login().json()['token']
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')

    def test_wrong_password_uses_the_documented_field_name(self):
        response = self.login(password='wrong')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['fields'], {
            'nonFieldErrors': ['Incorrect email/username or password.']})

    def test_login_with_username_or_email(self):
        self.assertEqual(self.login('an').status_code, 200)
        self.assertEqual(self.login('AN@example.com').status_code, 200)

    def test_wrong_password_or_suspended_is_rejected(self):
        self.assertEqual(self.login(password='nope').status_code, 400)
        self.user.status = AccountStatus.SUSPENDED
        self.user.save()
        self.assertEqual(self.login().status_code, 400)

    def test_me_cannot_change_role(self):
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)
        self.use_token()
        response = self.client.patch(
            '/api/auth/me', {'fullName': 'New', 'role': UserRole.ADMINISTRATOR})
        self.assertEqual(response.json()['fullName'], 'New')
        self.assertEqual(response.json()['role'], UserRole.REQUESTER)

    def test_logout_and_password_change_revoke_token(self):
        self.use_token()
        self.assertEqual(self.client.post('/api/auth/logout').status_code, 204)
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)

        self.client.credentials()
        self.use_token()
        self.user.set_password('An0ther!pass')
        self.user.save()
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)

    def test_user_list_is_for_administrators(self):
        self.use_token()
        self.assertEqual(self.client.get('/api/users').status_code, 403)
        self.user.role = UserRole.ADMINISTRATOR
        self.user.save()
        self.assertEqual(self.client.get('/api/users').status_code, 200)

    def test_weak_password_is_rejected(self):
        with self.assertRaises(ValidationError):
            validate_password('lowercaseonly')