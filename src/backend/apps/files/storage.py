"""Storage backends. Business code uses only ``get_storage()``."""
import logging
from urllib.parse import quote

import requests
from django.conf import settings
from django.utils.module_loading import import_string

from .exceptions import StorageUnavailable

logger = logging.getLogger(__name__)


class StorageBackend:
    def upload(self, key, data, content_type):
        raise NotImplementedError

    def signed_url(self, key, expires_in):
        raise NotImplementedError

    def signed_urls(self, keys, expires_in):
        """{key: url} for many files at once. Files that cannot be signed are left out."""
        raise NotImplementedError

    def delete(self, key):
        """Only for cleaning up an upload whose database transaction failed.

        Attachments of saved records are never deleted (NFR-06).
        """
        raise NotImplementedError


class SupabaseStorage(StorageBackend):
    """Supabase Storage REST API, private bucket, service-role key."""
    # (connect, read) seconds. A 10 MB upload on a slow link needs the long read.
    TIMEOUT = (5, 60)
    LIST_TIMEOUT = (3, 5)  # lists can do without photos, so never wait long for them

    def __init__(self, url=None, service_key=None, bucket=None):
        url = url or settings.SUPABASE_URL
        service_key = service_key or settings.SUPABASE_SERVICE_ROLE_KEY
        self.bucket = bucket or settings.SUPABASE_BUCKET
        if not (url and service_key and self.bucket):
            logger.error('Supabase Storage is not configured.')
            raise StorageUnavailable()
        self.base = url.rstrip('/') + '/storage/v1'
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {service_key}',
            'apikey': service_key,
        })

    def _object_path(self, key):
        return f'{quote(self.bucket, safe="")}/{quote(key, safe="/")}'

    def _send(self, method, url, timeout=TIMEOUT, **kwargs):
        try:
            response = self.session.request(method, url, timeout=timeout, **kwargs)
        except requests.RequestException:
            logger.exception('Supabase Storage request failed: %s', method)
            raise StorageUnavailable()
        if not response.ok:
            logger.error('Supabase Storage returned %s: %s',
                         response.status_code, response.text[:300])
            raise StorageUnavailable()
        return response

    def upload(self, key, data, content_type):
        self._send(
            'POST', f'{self.base}/object/{self._object_path(key)}', data=data,
            headers={'Content-Type': content_type, 'x-upsert': 'false'})

    def signed_url(self, key, expires_in):
        response = self._send(
            'POST', f'{self.base}/object/sign/{self._object_path(key)}',
            json={'expiresIn': int(expires_in)})
        signed = response.json().get('signedURL')
        if not signed:
            logger.error('Supabase Storage returned no signedURL.')
            raise StorageUnavailable()
        return self._absolute(signed)

    def signed_urls(self, keys, expires_in):
        response = self._send(
            'POST', f'{self.base}/object/sign/{quote(self.bucket, safe="")}',
            timeout=self.LIST_TIMEOUT,
            json={'expiresIn': int(expires_in), 'paths': list(keys)})
        return {item['path']: self._absolute(item['signedURL'])
                for item in response.json() if item.get('signedURL')}

    def _absolute(self, signed):
        return signed if signed.startswith('http') else f'{self.base}{signed}'

    def delete(self, key):
        self._send('DELETE', f'{self.base}/object/{quote(self.bucket, safe="")}',
                   json={'prefixes': [key]})


class InMemoryStorage(StorageBackend):
    """For tests: keeps files in a dict on the class, so it survives get_storage()."""
    objects = {}

    def upload(self, key, data, content_type):
        if key in self.objects:
            raise StorageUnavailable()
        self.objects[key] = (bytes(data), content_type)

    def signed_url(self, key, expires_in):
        if key not in self.objects:
            raise StorageUnavailable()
        return f'https://storage.test/{key}?expires={int(expires_in)}'

    def signed_urls(self, keys, expires_in):
        return {key: self.signed_url(key, expires_in) for key in keys if key in self.objects}

    def delete(self, key):
        self.objects.pop(key, None)


def get_storage():
    return import_string(settings.FILE_STORAGE_BACKEND)()
