import hashlib

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class _LoginThrottle(SimpleRateThrottle):
    def get_rate(self):  # read at request time, so tests can override the setting
        return settings.LOGIN_THROTTLE_RATES.get(self.scope)


class LoginIPThrottle(_LoginThrottle):
    """Per client IP. DRF takes the IP from X-Forwarded-For using NUM_PROXIES."""
    scope = 'login_ip'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class LoginIdentifierThrottle(_LoginThrottle):
    """Per email/username that is being tried, whatever the IP."""
    scope = 'login_identifier'

    def get_cache_key(self, request, view):
        data = request.data
        raw = data.get('identifier') if hasattr(data, 'get') else None
        if not isinstance(raw, str) or not raw.strip():
            return None  # the serializer answers 400
        digest = hashlib.sha256(raw.strip().lower().encode()).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': digest}