from django.contrib.auth import authenticate
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    fullName = serializers.CharField(source='full_name', max_length=150)

    class Meta:
        model = User
        fields = ('id', 'username', 'fullName', 'email', 'role')
        read_only_fields = ('username', 'role')

    def validate_email(self, value):
        others = User.objects.exclude(pk=self.instance.pk if self.instance else None)
        if others.filter(email__iexact=value).exists():
            raise serializers.ValidationError('This email is already in use.')
        return value


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField()  # email or username
    password = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        identifier = attrs['identifier']
        match = (User.objects.filter(username=identifier).first()
                 or User.objects.filter(email__iexact=identifier).first())
        user = authenticate(
            self.context['request'],
            username=match.username if match else identifier,
            password=attrs['password'],
        )
        if user is None:  # also covers inactive and suspended accounts
            raise serializers.ValidationError('Incorrect email/username or password.')
        attrs['user'] = user
        return attrs