import base64

import requests
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError

from apps.files.services import discard_files, signed_download_url, store_files

# A valid 1x1 PNG.
PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/'
    'iZk9HQAAAABJRU5ErkJggg==')


class Command(BaseCommand):
    help = ('Upload a tiny PNG to the configured storage, open it through a signed '
            'URL, then remove it. Use it after setting the Supabase variables.')

    def handle(self, *args, **options):
        upload = SimpleUploadedFile('smoke.png', PNG, content_type='image/png')
        stored = store_files([upload], 'evidence')
        try:
            item = stored[0]
            self.stdout.write(f'Uploaded: {item.key} ({item.file_size} bytes)')
            url = signed_download_url(item.key)
            response = requests.get(url, timeout=15)
            if response.status_code != 200 or response.content != PNG:
                raise CommandError(
                    f'Signed URL did not return the file (HTTP {response.status_code}).')
            self.stdout.write('Downloaded through signed URL: content matches.')
        finally:
            discard_files(stored)
            self.stdout.write('Removed the test file.')
        self.stdout.write(self.style.SUCCESS('Storage works.'))
