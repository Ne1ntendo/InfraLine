from django.contrib import admin
from django.test import SimpleTestCase

from apps.files.models import Attachment
from apps.reports.models import Report, ReportRevision
from apps.workorders.models import WorkOrder


class AdminCannotDeleteTests(SimpleTestCase):
    def test_no_phase_3_model_can_be_deleted_from_admin(self):  # NFR-06
        for model in (Report, ReportRevision, WorkOrder, Attachment):
            model_admin = admin.site._registry[model]
            self.assertFalse(model_admin.has_delete_permission(None), model)
            self.assertIsNone(model_admin.actions, model)