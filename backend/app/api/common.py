"""Pagination, sorting and input types shared by the routers."""
import re
from typing import Annotated

from fastapi import HTTPException, Query
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select

from utils.validators import Validators


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


def Text(limit, minimum=1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum,
                                            max_length=limit)]


def _email(value):
    value = value.strip().lower()
    if not Validators.validate_email(value):
        raise ValueError("Enter a valid email address.")
    return value


def _password(value):
    if len(value) < 10 or not (re.search("[a-z]", value) and re.search("[A-Z]", value)
                               and re.search(r"\d", value)):
        raise ValueError("Use at least 10 characters with upper case, lower case and a number.")
    return value


def _phone(value):
    if value and not re.fullmatch(r"\+?[\d\s()-]{7,20}", value):
        raise ValueError("Enter a valid phone number.")
    return value or None


Email = Annotated[str, AfterValidator(_email)]
Password = Annotated[str, StringConstraints(max_length=200), AfterValidator(_password)]
Phone = Annotated[str | None, AfterValidator(_phone)]


class Page(BaseModel):
    limit: int
    offset: int


def page_params(limit: Annotated[int, Query(ge=1, le=100)] = 20,
                offset: Annotated[int, Query(ge=0)] = 0):
    return Page(limit=limit, offset=offset)


def paged(db, query, page, convert):
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.execute(query.limit(page.limit).offset(page.offset)).all()
    return {"items": [convert(row) for row in rows], "total": total,
            "limit": page.limit, "offset": page.offset}


def order(sort, columns):
    """'name' or '-name', limited to the given columns."""
    column = columns.get(sort.lstrip("-"))
    if column is None:
        raise HTTPException(422, f"Sort by one of: {', '.join(columns)}.")
    return column.desc().nullslast() if sort.startswith("-") else column.asc().nullsfirst()


def like(text):
    escaped = re.sub(r"([\\%_])", r"\\\1", text)
    return f"%{escaped}%"


def utc(value):
    """Timestamps stored in UTC are marked so; local ones are returned as they are."""
    return value.isoformat() + "Z" if value else None


def found(value, name="Record"):
    if value is None:
        raise HTTPException(404, f"{name} not found.")
    return value
