from django.core.exceptions import ValidationError


class ComplexityValidator:
    message = ('Password must contain at least one number, one capital letter '
               'and one special character.')

    def validate(self, password, user=None):
        if not (any(c.isdigit() for c in password)
                and any(c.isupper() for c in password)
                and any(not c.isalnum() and not c.isspace() for c in password)):
            raise ValidationError(self.message, code='password_too_simple')

    def get_help_text(self):
        return self.message