from rest_framework import status
from rest_framework.exceptions import APIException


class ReportNotEditable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This report can no longer be edited.'
    default_code = 'report_not_editable'

class ReportNotPending(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This report has already been reviewed.'
    default_code = 'report_not_pending'

class ReportHasPendingEdit(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This report already has an edit waiting for review.'
    default_code = 'report_has_pending_edit'