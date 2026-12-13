from rest_framework import serializers
from rest_framework.fields import empty

from apps.accounts.models import User

from .models import OPEN_STATUSES

MISSING = 'Please select at least one technician.'
NO_ANSWER = 'Please say whether the issue has been resolved.'


def resolve_technicians(ids):
    """Turn ids into users. Whether they may be assigned (role, status) is decided by
    ``workorders.services.clean_technicians``, so that rule exists in one place."""
    ids = list(dict.fromkeys(ids))  # drop duplicates, keep order
    users = {user.pk: user for user in User.objects.filter(pk__in=ids)}
    if len(users) != len(ids):
        raise serializers.ValidationError('One or more technicians do not exist.')
    return [users[pk] for pk in ids]


class AssignmentSerializer(serializers.Serializer):
    """S07 pop-up. ``notes`` is optional: leaving the key out keeps the current notes."""
    technicianIds = serializers.ListField(
        child=serializers.IntegerField(min_value=1), source='technicians',
        allow_empty=True,
        error_messages={'required': MISSING, 'null': MISSING, 'not_a_list': MISSING})
    notes = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate_technicianIds(self, value):
        return resolve_technicians(value)


class StatusSerializer(serializers.Serializer):
    """S09 "Save changes". Closing has its own endpoint."""
    status = serializers.ChoiceField(
        choices=[s.value for s in OPEN_STATUSES],
        error_messages={
            'required': 'Please choose a status.',
            'null': 'Please choose a status.',
            'invalid_choice': 'Status must be assigned or in_progress.',
        })


class RequiredBooleanField(serializers.BooleanField):
    # DRF reads a boolean that is missing from form data as False. That would
    # silently skip the evidence rule, so here missing really means missing.
    default_empty_html = empty


class CloseSerializer(serializers.Serializer):
    """S10 pop-up. Files are read from request.FILES by the view."""
    reason = serializers.CharField(
        max_length=500,
        error_messages={
            'required': 'Please enter a reason.',
            'blank': 'Please enter a reason.',
            'null': 'Please enter a reason.',
            'max_length': 'The reason is too long (max 500 characters).',
        })
    resolved = RequiredBooleanField(
        error_messages={'required': NO_ANSWER, 'null': NO_ANSWER, 'invalid': NO_ANSWER})