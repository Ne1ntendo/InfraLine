from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models

class UserRole(models.TextChoices):
    REQUESTER = 'REQUESTER', 'Requester'
    TECHNICIAN = 'TECHNICIAN', 'Technician'
    ADMINISTRATOR = 'ADMINISTRATOR', 'Administrator'


class AccountStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'
    SUSPENDED = 'SUSPENDED', 'Suspended'

class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', UserRole.ADMINISTRATOR)
        extra_fields.setdefault('status', AccountStatus.ACTIVE)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    first_name = None
    last_name = None
    username = models.CharField(
        max_length=100, unique=True, validators=[UnicodeUsernameValidator()])
    full_name = models.CharField(max_length=150)
    email = models.EmailField(max_length=255, unique=True)
    status = models.CharField(
        max_length=20, choices=AccountStatus.choices, default=AccountStatus.ACTIVE)
    role = models.CharField(
        max_length=20, choices=UserRole.choices, default=UserRole.REQUESTER)

    objects = UserManager()
    REQUIRED_FIELDS = ['email', 'full_name']

    def save(self, *args, **kwargs):
        self.is_active = self.status == AccountStatus.ACTIVE
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and 'status' in update_fields:
            kwargs['update_fields'] = {*update_fields, 'is_active'}
        password_changed = self._password is not None  # set by set_password()
        super().save(*args, **kwargs)
        if password_changed:
            from rest_framework.authtoken.models import Token
            Token.objects.filter(user_id=self.pk).delete()

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name

    def __str__(self):
        return f'{self.username}: {self.role}'