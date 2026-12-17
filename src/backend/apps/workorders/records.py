"""Payload parts shared by the report detail and the work order detail.

Kept apart from payloads.py, which imports reports.serializers, to avoid a cycle.
"""
from apps.files.services import signed_download_urls


def attachments_payload(attachments):
    attachments = list(attachments)
    urls = signed_download_urls(a.file_url for a in attachments)
    return [{
        'id': a.id,
        'fileName': a.file_name,
        'fileSize': a.file_size,
        'type': a.attachment_type,
        'url': urls.get(a.file_url),  # null if signing failed
    } for a in attachments]


def person(user):
    return {'id': user.id, 'fullName': user.full_name}


def closure_payload(work_order):
    record = getattr(work_order, 'completion', None)
    if record is None:
        return None
    return {
        'resolved': record.is_resolved,
        'reason': record.reason,
        'closedBy': person(record.closed_by),
        'closedAt': record.created_at.isoformat(),
        'attachments': attachments_payload(work_order.attachments.all()),
    }


PRIORITY_NOTE = 'Priority: '


def priority_note(previous, new):
    """'Priority: Low -> High', the notes of a history row about a priority change."""
    return f'{PRIORITY_NOTE}{previous or "none"} -> {new}'


def _read_priority_note(notes):
    previous, new = notes.removeprefix(PRIORITY_NOTE).split(' -> ')
    return (None if previous == 'none' else previous), new


def activity_payload(report, work_order):
    """Submission, moderation decisions, status and priority changes, newest first."""
    def entry(kind, at, user, status=(None, None), priority=(None, None)):
        return {'type': kind, 'at': at, 'by': person(user),
                'fromStatus': status[0], 'toStatus': status[1],
                'fromPriority': priority[0], 'toPriority': priority[1]}

    entries = [entry('submitted', report.created_at, report.requester)]
    for record in report.moderation_records.select_related('administrator'):
        # A decision on an edit is told apart from the decision on the original report.
        kind = f'edit_{record.action}' if record.revision_id else record.action
        entries.append(entry(kind, record.created_at, record.administrator))
    for revision in report.revisions.select_related('edited_by'):
        entries.append(entry('edited', revision.created_at, revision.edited_by))
    if work_order is not None:
        # The first history row is the approval itself, already listed above.
        changes = (work_order.history.filter(previous_status__isnull=False)
                   .select_related('updated_by'))
        for change in changes:
            if (change.notes or '').startswith(PRIORITY_NOTE):
                entries.append(entry(
                    'priority', change.created_at, change.updated_by,
                    priority=_read_priority_note(change.notes)))
            else:
                entries.append(entry(
                    'status', change.created_at, change.updated_by,
                    status=(change.previous_status, change.new_status)))
    entries.sort(key=lambda item: item['at'], reverse=True)
    for item in entries:
        item['at'] = item['at'].isoformat()
    return entries