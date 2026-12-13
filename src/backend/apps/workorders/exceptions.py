from rest_framework import status
from rest_framework.exceptions import APIException


class WorkOrderNotReassignable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'The technicians of this work order can no longer be changed.'
    default_code = 'work_order_not_reassignable'