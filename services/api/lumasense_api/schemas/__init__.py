"""Request and response models.

Mirrors ``apps/web/src/lib/api/types.ts``. Every clinical enum comes from
``lumasense_shared`` rather than being restated, so a rating outside 0-3 or an
unknown status is rejected here exactly as it is in the database.
"""

from lumasense_api.schemas.auth import (
    CurrentUser,
    LoginRequest,
    RefreshRequest,
    TokenPairResponse,
)
from lumasense_api.schemas.common import ApiErrorBody, ApiModel, PageParams, Paginated

__all__ = [
    "ApiErrorBody",
    "ApiModel",
    "CurrentUser",
    "LoginRequest",
    "PageParams",
    "Paginated",
    "RefreshRequest",
    "TokenPairResponse",
]
