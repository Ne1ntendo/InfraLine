from rest_framework.exceptions import ValidationError
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(exc, ValidationError):
        error = {
            'code': 'validation_error',
            'message': 'Please check the submitted fields.',
            'fields': data if isinstance(data, dict) else {'nonFieldErrors': data},
        }
    else:
        detail = data.get('detail', 'Request failed.')
        error = {'code': getattr(detail, 'code', 'error'), 'message': str(detail)}

    response.data = {'error': error}
    return response