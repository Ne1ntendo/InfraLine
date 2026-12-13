from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import UserRole
from apps.files.services import attach_files, discard_files, store_files

from .exceptions import ReportNotEditable
from .models import Report, ReportStatus, ReportTag


def create_report(*, requester, title, description, location, tags=(), files=()):
    """UC-01. Files are uploaded first, then everything is saved in ONE transaction.
    If saving fails, the uploads are removed again."""
    stored = store_files(files, 'reports')  # validates, checks the 800 MB quota
    try:
        with transaction.atomic():
            report = Report.objects.create(
                requester=requester, location=location, title=title,
                description=description, status=ReportStatus.PENDING)
            ReportTag.objects.bulk_create(
                [ReportTag(report=report, tag=tag) for tag in tags])
            attach_files(stored, requester, report=report)
    except Exception:
        discard_files(stored)
        raise
    return report


# ---------- tags (FR-05) ----------

AUTHOR_EDITABLE = (ReportStatus.PENDING,)
ADMIN_EDITABLE = (ReportStatus.PENDING, ReportStatus.APPROVED)


def ensure_tag_editor(report, actor):
    if actor.role != UserRole.ADMINISTRATOR and report.requester_id != actor.id:
        raise PermissionDenied('Only the author or an administrator can change tags.')


def set_report_tags(*, report, actor, tags):
    """Replace the tag set. After approval only administrators may do this directly;
    the author's changes go through an edit that needs re-approval (Phase 6)."""
    ensure_tag_editor(report, actor)
    with transaction.atomic():
        locked = Report.objects.select_for_update().get(pk=report.pk)
        is_admin = actor.role == UserRole.ADMINISTRATOR
        if locked.status not in (ADMIN_EDITABLE if is_admin else AUTHOR_EDITABLE):
            if is_admin:
                raise ReportNotEditable()
            raise ReportNotEditable(
                'Tags can only be changed while the report is waiting for review.')
        wanted = {tag.id for tag in tags}
        ReportTag.objects.filter(report=locked).exclude(tag_id__in=wanted).delete()
        have = set(ReportTag.objects.filter(report=locked).values_list('tag_id', flat=True))
        ReportTag.objects.bulk_create(
            [ReportTag(report=locked, tag=tag) for tag in tags if tag.id not in have])
        locked.save(update_fields=['updated_at'])
    return locked