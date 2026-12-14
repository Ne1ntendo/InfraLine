from rest_framework.authtoken.models import Token
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes, throttle_classes)
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import AccountStatus, User, UserRole
from .permissions import IsAdministrator
from .serializers import LoginSerializer, UserSerializer
from apps.common.throttling import LoginIdentifierThrottle, LoginIPThrottle


@api_view(['POST'])
@authentication_classes([])  # a stale token must not block logging in
@permission_classes([AllowAny])
@throttle_classes([LoginIPThrottle, LoginIdentifierThrottle])
def login(request):
    serializer = LoginSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    user = serializer.validated_data['user']
    token, _ = Token.objects.get_or_create(user=user)
    return Response({'token': token.key, 'user': UserSerializer(user).data})


@api_view(['POST'])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response(status=204)


@api_view(['GET', 'PATCH'])
def me(request):
    if request.method == 'GET':
        return Response(UserSerializer(request.user).data)
    serializer = UserSerializer(request.user, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


class UserListView(ListAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAdministrator]

    def get_queryset(self):
        users = User.objects.filter(status=AccountStatus.ACTIVE).order_by('full_name', 'id')
        role = self.request.query_params.get('role')
        if role:
            if role not in UserRole.values:
                raise ValidationError({'role': ['Unknown role.']})
            users = users.filter(role=role)
        return users