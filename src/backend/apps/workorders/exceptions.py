from rest_framework import status
from rest_framework.exceptions import APIException


class WorkOrderNotReassignable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'The technicians of this work order can no longer be changed.'
    default_code = 'work_order_not_reassignable'

class WorkOrderNotOpen(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This work order is closed or on hold and cannot be changed.'
    default_code = 'work_order_not_open'


class InvalidStatusChange(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'A work order can only move from assigned to in progress.'
    default_code = 'invalid_status_change'