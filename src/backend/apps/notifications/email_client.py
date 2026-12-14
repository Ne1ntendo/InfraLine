"""Email adapters. Business code uses only ``get_email_client()``."""
import base64
from dataclasses import dataclass

import requests
from django.conf import settings
from django.utils.module_loading import import_string


class EmailSendError(Exception):
    pass


@dataclass(frozen=True)
class Email:
    to_email: str
    to_name: str
    subject: str
    text: str
    attachments: tuple = ()  # (file_name, content_type, bytes)


class MailjetClient:
    URL = 'https://api.mailjet.com/v3.1/send'
    TIMEOUT = (5, 15)  # (connect, read) seconds

    def send(self, email):
        key, secret = settings.MAILJET_API_KEY, settings.MAILJET_SECRET_KEY
        sender = settings.MAILJET_SENDER_EMAIL
        if not (key and secret and sender):
            raise EmailSendError('Mailjet is not configured.')
        message = {
            'From': {'Email': sender, 'Name': settings.MAILJET_SENDER_NAME},
            'To': [{'Email': email.to_email, 'Name': email.to_name}],
            'Subject': email.subject,
            'TextPart': email.text,
        }
        if email.attachments:
            message['Attachments'] = [
                {'Filename': name, 'ContentType': content_type,
                 'Base64Content': base64.b64encode(data).decode('ascii')}
                for name, content_type, data in email.attachments]
        response = requests.post(
            self.URL, json={'Messages': [message]}, auth=(key, secret),
            timeout=self.TIMEOUT)
        if not response.ok:
            raise EmailSendError(
                f'Mailjet returned {response.status_code}: {response.text[:300]}')
        if response.json()['Messages'][0]['Status'] != 'success':
            raise EmailSendError(f'Mailjet refused the message: {response.text[:300]}')


class InMemoryEmailClient:
    """For tests."""
    outbox = []
    fail = False

    def send(self, email):
        if self.fail:
            raise EmailSendError('Simulated failure.')
        self.outbox.append(email)


def get_email_client():
    return import_string(settings.EMAIL_CLIENT)()