from datetime import datetime

from pydantic import BaseModel, Field, field_validator


def _clean(value: str | None) -> str | None:
    return " ".join(value.split()) if value is not None else None


class FacultyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    program_ids: list[int] = Field(default_factory=list)

    _clean_name = field_validator("name")(_clean)


class FacultyUpdateRequest(BaseModel):
    """Campos en ``None`` quedan como están."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    program_ids: list[int] | None = None

    _clean_name = field_validator("name")(_clean)


class FacultyProgramItem(BaseModel):
    id: int
    name: str


class FacultyResponse(BaseModel):
    id: int
    name: str
    is_active: bool
    deactivated_at: datetime | None
    programs: list[FacultyProgramItem]
    account_count: int
    """Decanos vinculados. Con decanos no se elimina permanentemente."""
