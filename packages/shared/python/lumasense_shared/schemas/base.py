"""Base model configuration and shared field types.

Every schema in ``lumasense_shared.schemas`` derives from :class:`LumaSenseModel`,
so validation behaves identically in the API, the worker, the pipeline and the ML
layer. Section 9 of the build spec requires validation to be mirrored across
Pydantic, zod and Dart; these are the Pydantic side.
"""

from __future__ import annotations

import re
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from ..generated.constants import PARTICIPANT_CODE_PATTERN

_PARTICIPANT_CODE_RE = re.compile(PARTICIPANT_CODE_PATTERN)


class LumaSenseModel(BaseModel):
    """Base for every shared schema.

    * ``extra="forbid"`` - an unexpected field is an error, never silently dropped.
      Clinical payloads must not carry undeclared data.
    * ``frozen=True`` - shared value objects are immutable, so a schema handed to
      the pipeline cannot be mutated behind the API's back.
    * ``use_enum_values=False`` - enum members stay enum members, so call sites
      keep their type checking.
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
        validate_default=True,
        use_enum_values=False,
    )


class AiOutputModel(LumaSenseModel):
    """Base for payloads that carry the verbatim clinical wording as computed fields.

    Build spec 2.10 and 2.11 require the disclaimer and the intervention-priorities
    heading to appear on every AI output. Emitting them as computed fields means a
    client renders the exact contractual string instead of restating it - and a
    payload that omits them cannot be produced by accident.

    Computed fields appear in ``model_dump()`` but are not inputs, which would
    collide with ``extra="forbid"`` on the way back in. This base strips them
    before validation, so ``Model.model_validate(instance.model_dump())`` round-trips.
    """

    @model_validator(mode="before")
    @classmethod
    def _drop_computed_fields(cls, data: Any) -> Any:
        """Ignore computed clinical wording echoed back by a client."""
        if isinstance(data, dict):
            computed = set(cls.model_computed_fields)
            if computed & data.keys():
                return {key: value for key, value in data.items() if key not in computed}
        return data


#: A pseudonymized participant code, for example ``MUL-0001`` (build spec 2.12).
#: The code appears everywhere; identity data lives only in the restricted
#: ``identity_vault`` table.
ParticipantCode = Annotated[
    str,
    StringConstraints(pattern=PARTICIPANT_CODE_PATTERN, to_upper=True),
    Field(description="Pseudonymized participant code, e.g. MUL-0001"),
]

#: A calibrated probability or confidence, constrained to [0, 1].
Probability = Annotated[float, Field(ge=0.0, le=1.0)]

#: A non-negative measurement in seconds.
Seconds = Annotated[float, Field(ge=0.0)]

#: A non-negative count of discrete events.
Count = Annotated[int, Field(ge=0)]

#: Age in completed months, bounded by the clinical variable definition.
AgeMonths = Annotated[int, Field(ge=0, le=216)]

#: A model or schema version string recorded on every AI-produced row, so a
#: result can always be traced back to the code that produced it.
VersionString = Annotated[str, StringConstraints(min_length=1, max_length=64)]


def is_valid_participant_code(value: str) -> bool:
    """Whether ``value`` is a well-formed participant code."""
    return bool(_PARTICIPANT_CODE_RE.fullmatch(value))


def format_participant_code(number: int, prefix: str) -> str:
    """Render a participant code from its sequence number.

    Args:
        number: 1-based participant sequence number.
        prefix: institution prefix, ``MUL`` by default (build spec Section 4).

    Returns:
        A zero-padded code such as ``MUL-0001``.

    Raises:
        ValueError: if the result would not be a valid participant code.
    """
    code = f"{prefix.upper()}-{number:04d}"
    if not is_valid_participant_code(code):
        raise ValueError(f"{code!r} is not a valid participant code")
    return code
