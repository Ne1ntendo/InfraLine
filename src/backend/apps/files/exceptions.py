from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError


class FileRejected(ValidationError):
    """The upload itself is not acceptable (type, size, empty). HTTP 400.

    The message list lands under the ``files`` key of the standard error body.
    """

    def __init__(self, messages):
        super().__init__({'files': list(messages)})


class StorageFull(APIException):
    status_code = status.HTTP_507_INSUFFICIENT_STORAGE
    default_detail = 'File storage is full. Please contact an administrator.'
    default_code = 'storage_full'


class StorageUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'File storage is not available right now. Please try again.'
    default_code = 'storage_unavailable'
