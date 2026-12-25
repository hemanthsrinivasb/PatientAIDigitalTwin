"""
Doctors, clinics and hospitals from OpenStreetMap. The services receive a rounded
position (about 100 m) or the typed place, and nothing about who is asking.
"""
import math
import os
import threading
import time

import httpx

OVERPASS = os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
NOMINATIM = os.environ.get("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
HEADERS = {"User-Agent": "Meridian-care-platform/1.0"}
KEEP_SECONDS = 24 * 3600

# Values of healthcare:speciality in OpenStreetMap, British and American spelling.
TAGS = {
    "PHYSICIAN": ("general", "internal", "family_medicine"), "CARDIOLOGIST": ("cardiology",),
    "DERMATOLOGIST": ("dermatology",), "NEUROLOGIST": ("neurology",),
    "ORTHOPEDIC SURGEON": ("orthopaedics", "orthopedics", "trauma"),
    "PEDIATRICIAN": ("paediatrics", "pediatrics"),
    "GYNECOLOGIST": ("gynaecology", "gynecology", "obstetrics"),
    "OPHTHALMOLOGIST": ("ophthalmology",),
    "ENT SPECIALIST": ("otolaryngology", "otorhinolaryngology", "ent"),
    "PSYCHIATRIST": ("psychiatry",)}
# Words in a name that say the same thing.
NAMES = {
    "PHYSICIAN": ("general", "family", "physician"), "CARDIOLOGIST": ("cardi", "heart"),
    "DERMATOLOGIST": ("derma", "skin"), "NEUROLOGIST": ("neuro",),
    "ORTHOPEDIC SURGEON": ("ortho", "bone"), "PEDIATRICIAN": ("pediat", "paediat", "child"),
    "GYNECOLOGIST": ("gyn", "maternity", "women"), "OPHTHALMOLOGIST": ("eye", "ophthal"),
    "ENT SPECIALIST": ("ent ", " ent", "e.n.t"), "PSYCHIATRIST": ("psychiat", "mental")}


class MapUnavailable(Exception):
    pass


_cache, _lock = {}, threading.Lock()


def _cached(key, load):
    with _lock:
        kept = _cache.get(key)
    if kept and kept[0] > time.monotonic():
        return kept[1]
    try:
        value = load()
    except (httpx.HTTPError, ValueError) as error:
        raise MapUnavailable from error
    with _lock:
        if len(_cache) > 500:
            _cache.clear()
        _cache[key] = (time.monotonic() + KEEP_SECONDS, value)
    return value


def _get(url, params, timeout):
    response = httpx.get(url, params=params, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def locate(text):
    """A typed place to coordinates."""
    found = _cached(("locate", text.lower()), lambda: _get(
        NOMINATIM, {"q": text, "format": "jsonv2", "limit": 5}, 15))
    return [{"name": p["display_name"], "lat": float(p["lat"]), "lon": float(p["lon"])}
            for p in found]


def _kilometres(lat, lon, lat2, lon2):
    a, b, c, d = map(math.radians, (lat, lon, lat2, lon2))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def _address(tags):
    street = " ".join(filter(None, (tags.get("addr:housenumber"), tags.get("addr:street"))))
    parts = (street, tags.get("addr:suburb"), tags.get("addr:city"), tags.get("addr:postcode"))
    return tags.get("addr:full") or ", ".join(p for p in parts if p) or None


def _matches(specialty, tags):
    listed = {v.strip().lower() for v in tags.get("healthcare:speciality", "").split(";")}
    if listed & set(TAGS.get(specialty, ())):
        return True
    name = f"{tags.get('name', '')} ".lower()
    return any(word in name for word in NAMES.get(specialty, ()))


def nearby(specialty, lat, lon, radius_km):
    lat, lon = round(lat, 3), round(lon, 3)
    around = f"(around:{radius_km * 1000},{lat},{lon})"
    query = (f'[out:json][timeout:20];(nwr{around}["amenity"~"^(doctors|clinic|hospital)$"]["name"];'
             f'nwr{around}["healthcare"="doctor"]["name"];);out center tags 400;')

    # One search answers every specialty in this area.
    def load():
        response = httpx.post(OVERPASS, data={"data": query}, headers=HEADERS, timeout=30)
        response.raise_for_status()
        return response.json()["elements"]
    result = []
    for e in _cached(("near", lat, lon, radius_km), load):
        tags, at = e.get("tags", {}), e.get("center", e)
        if "lat" not in at or not tags.get("name"):
            continue
        website = tags.get("website") or tags.get("contact:website") or ""
        result.append({
            "id": f"{e['type']}/{e['id']}", "name": tags["name"], "lat": at["lat"], "lon": at["lon"],
            "kind": tags.get("amenity") or "doctors", "address": _address(tags),
            "phone": tags.get("phone") or tags.get("contact:phone"),
            "website": website if website.startswith(("https://", "http://")) else None,
            "opening_hours": tags.get("opening_hours"),
            "matches": _matches(specialty, tags),
            "distance_km": round(_kilometres(lat, lon, at["lat"], at["lon"]), 1)})
    return sorted(result, key=lambda p: (not p["matches"], p["distance_km"]))[:60]
