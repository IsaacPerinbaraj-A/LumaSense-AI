"""Shared response shapes.

These mirror ``apps/web/src/lib/api/types.ts`` field for field. The web client
was written against that contract in P8; a mismatch here is a runtime failure
there, so the parity is checked by a test rather than by attention.
"""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

ItemT = TypeVar("ItemT")


class ApiModel(BaseModel):
    """Base for every response model."""

    model_config = ConfigDict(
        from_attributes=True,
        # A field the contract does not define is a bug, not something to
        # quietly accept — especially on request bodies, where an ignored
        # field means a clinician's input silently did nothing.
        extra="forbid",
        frozen=True,
    )


class ApiErrorBody(ApiModel):
    """The error envelope every endpoint uses.

    ``detail`` is a stable machine code, not a sentence: the web app renders it
    through the translation catalogue so the message reaches a Tamil-speaking
    clinician in Tamil.
    """

    detail: str
    code: str | None = None


class Paginated(ApiModel, Generic[ItemT]):
    """One page of results."""

    items: list[ItemT]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)


class PageParams(BaseModel):
    """Query parameters for a paginated endpoint."""

    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1)
    #: Capped so a caller cannot ask for the entire cohort in one request and
    #: turn a hosted database's connection budget into a denial of service.
    page_size: int = Field(default=25, ge=1, le=100)

    @property
    def offset(self) -> int:
        """Rows to skip.

        Returns:
            The SQL offset for this page.
        """
        return (self.page - 1) * self.page_size
