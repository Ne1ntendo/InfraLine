from django.conf import settings
from django.http import JsonResponse


class RequestSizeLimitMiddleware:
    """Refuse oversized bodies with 413 before anything is read.

    Uploads (multipart) may be up to MAX_UPLOAD_REQUEST_BYTES; every other body, e.g.
    JSON, is capped at MAX_JSON_REQUEST_BYTES.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            length = int(request.META.get('CONTENT_LENGTH') or 0)
        except ValueError:
            length = 0
        is_upload = (request.META.get('CONTENT_TYPE') or '').startswith('multipart/form-data')
        limit = (settings.MAX_UPLOAD_REQUEST_BYTES if is_upload
                 else settings.MAX_JSON_REQUEST_BYTES)
        if length > limit:
            return JsonResponse({'error': {
                'code': 'payload_too_large',
                'message': 'The request is too large.'}}, status=413)
        return self.get_response(request)