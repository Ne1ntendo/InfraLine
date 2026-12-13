"""In-app notifications (PA3: Notification & Email Service).

These functions only write rows. They are meant to be called INSIDE the caller's
``transaction.atomic()`` block, so a rolled-back approval leaves no notification behind.
Email is a different matter and is sent only after the commit (Phase 7).
"""
from .models import Notification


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