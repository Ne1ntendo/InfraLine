"""The email sent to the requester when a work order is closed (UC-07 step 9)."""
from django.utils import timezone

from apps.files.storage import get_storage
from apps.notifications.email_client import Email
from apps.notifications.services import queue_email

MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024  # Base64 adds a third; Mailjet's cap is 15 MB
LINK_TTL_SECONDS = 7 * 24 * 60 * 60


def _location_name(location):
    names = []
    while location is not None:
        names.insert(0, location.name)
        location = location.parent
    return ' > '.join(names)


def queue_closure_email(*, work_order, report, reason, resolved, uploads, stored):
    """Call inside the closing transaction. ``stored`` is in the order of ``uploads``."""
    outcome = 'resolved' if resolved else 'not resolved'

    def build(log):
        technicians = [
            a.technician.full_name for a in work_order.assignments
            .filter(unassigned_at__isnull=True).select_related('technician')]
        closed_at = timezone.localtime(work_order.closed_at)
        lines = [
            f'Hello {log.recipient.full_name},',
            '',
            f'Your report has been closed. The issue was {outcome}.',
            '',
            f'Report #{report.pk}: {report.title}',
            f'Location: {_location_name(report.location)}',
            f'Description: {report.description}',
            '',
            f'Technicians: {", ".join(technicians) or "None"}',
            f'Closed on: {closed_at:%d/%m/%Y %H:%M}',
            f'Reason for closure: {reason}',
        ]
        attachments = []
        if stored and sum(item.file_size for item in stored) <= MAX_ATTACHMENT_BYTES:
            for upload, item in zip(uploads, stored):
                upload.seek(0)  # already read once by the storage upload
                attachments.append((item.file_name, item.content_type, upload.read()))
            lines += ['', 'The evidence files are attached.']
        elif stored:
            storage = get_storage()
            lines += ['', 'Evidence files (links expire in 7 days):']
            lines += [f'- {item.file_name}: {storage.signed_url(item.key, LINK_TTL_SECONDS)}'
                      for item in stored]
        return Email(
            to_email=log.recipient_email, to_name=log.recipient.full_name,
            subject=log.subject, text='\n'.join(lines), attachments=tuple(attachments))

    queue_email(
        recipient=report.requester,
        subject=f'InfraLine: "{report.title[:180]}" closed - {outcome}',
        build=build, report=report, work_order=work_order)