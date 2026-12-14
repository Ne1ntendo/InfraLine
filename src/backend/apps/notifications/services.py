"""In-app notifications (PA3: Notification & Email Service).

These functions only write rows. They are meant to be called INSIDE the caller's
``transaction.atomic()`` block, so a rolled-back approval leaves no notification behind.
Email is a different matter and is sent only after the commit (Phase 7).
"""
import logging

from django.db import transaction
from django.utils import timezone

from .email_client import get_email_client
from .models import EmailLog, EmailStatus, Notification

logger = logging.getLogger(__name__)


def notify_many(recipients, *, type, title, content=None, report=None, work_order=None):
    """One notification per distinct recipient. ``None`` entries are skipped."""
    seen, rows = set(), []
    for user in recipients:
        if user is None or user.pk in seen:
            continue
        seen.add(user.pk)
        rows.append(Notification(
            recipient=user, type=type, title=title, content=content,
            report=report, work_order=work_order))
    return Notification.objects.bulk_create(rows)


def notify(recipient, **kwargs):
    return notify_many([recipient], **kwargs)

def queue_email(*, recipient, subject, build, report=None, work_order=None):
    """Log the email now and send it only after the surrounding transaction commits.
    ``build(log)`` returns the Email to send."""
    log = EmailLog.objects.create(
        recipient=recipient, recipient_email=recipient.email, subject=subject[:255],
        report=report, work_order=work_order)
    transaction.on_commit(lambda: _deliver(log.pk, build), robust=True)
    return log


def _deliver(log_id, build):
    """Must never raise: the business change is already committed."""
    try:
        log = EmailLog.objects.select_related('recipient').get(pk=log_id)
        try:
            get_email_client().send(build(log))
        except Exception as exc:
            logger.exception('Could not send email %s', log_id)
            log.status = EmailStatus.FAILED
            log.error_message = str(exc)[:1000]
        else:
            log.status = EmailStatus.SENT
            log.sent_at = timezone.now()
        log.save(update_fields=['status', 'sent_at', 'error_message'])
    except Exception:
        logger.exception('Could not update email log %s', log_id)