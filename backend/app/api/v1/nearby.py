"""Doctors near a place, from OpenStreetMap. POST keeps positions out of the access log."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field

from app.api.common import Input, Text, found
from app.core.deps import CurrentUser, Db
from app.core.ratelimit import check
from app.integrations import places
from models.repository_entities import Specialty

router = APIRouter(prefix="/nearby", tags=["Nearby doctors"])
DOWN = "The map service is not answering. Try again in a minute."


class Place(Input):
    q: Text(120, 2)


class Area(Input):
    specialty_id: int
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]
    radius_km: Literal[2, 5, 10, 25] = 5


@router.post("/locate")
def locate(form: Place, user: CurrentUser):
    check(("nearby", user.user_id), 30, 60)
    try:
        return places.locate(form.q)
    except places.MapUnavailable as error:
        raise HTTPException(503, DOWN) from error


@router.post("/search")
def search(form: Area, user: CurrentUser, db: Db):
    check(("nearby", user.user_id), 30, 60)
    specialty = found(db.get(Specialty, form.specialty_id), "Specialty")
    try:
        return places.nearby(specialty.specialty_name, form.lat, form.lon, form.radius_km)
    except places.MapUnavailable as error:
        raise HTTPException(503, DOWN) from error
