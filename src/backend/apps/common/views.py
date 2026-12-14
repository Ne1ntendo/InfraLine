from django.db import DatabaseError, connection
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.http import JsonResponse
from django.views import defaults

@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        return Response({'status': 'error'}, status=503)
    return Response({'status': 'ok'})

def _json_error(status, code, message):
    return JsonResponse({'error': {'code': code, 'message': message}}, status=status)


def not_found(request, exception=None):
    if request.path.startswith('/api/'):
        return _json_error(404, 'not_found', 'Not found.')
    return defaults.page_not_found(request, exception)


def server_error(request):
    if request.path.startswith('/api/'):
        return _json_error(
            500, 'server_error', 'Something went wrong on the server. Please try again.')
    return defaults.server_error(request)