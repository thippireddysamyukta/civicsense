"""Cross-dialect column types keeping real PostGIS/JSONB in PostgreSQL and clean tests in SQLite."""

import re
from typing import Any

from geoalchemy2 import Geography
from geoalchemy2.elements import WKBElement, WKTElement
from geoalchemy2.shape import to_shape
from sqlalchemy import JSON, String, TypeDecorator
from sqlalchemy.dialects.postgresql import JSONB

_WKT_POINT_RE = re.compile(
    r"^\s*(?:SRID=\d+;)?POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)\s*$",
    re.IGNORECASE,
)


def make_point_wkt(lon: float, lat: float) -> str:
    """Build an EPSG:4326 WKT POINT string (PostGIS expects lon BEFORE lat!)."""
    return f"SRID=4326;POINT({lon:.7f} {lat:.7f})"


def parse_point_coords(value: Any) -> tuple[float, float] | None:
    """Return (lat, lon) tuple from PostGIS WKB/WKT element or plain WKT string."""
    if value is None:
        return None
    if isinstance(value, str):
        match = _WKT_POINT_RE.match(value)
        if not match:
            return None
        lon, lat = float(match.group(1)), float(match.group(2))
        return lat, lon
    if isinstance(value, WKTElement):
        match = _WKT_POINT_RE.match(value.data)
        if match:
            lon, lat = float(match.group(1)), float(match.group(2))
            return lat, lon
    if isinstance(value, WKBElement):
        try:
            geom = to_shape(value)
            return float(geom.y), float(geom.x)
        except Exception:
            return None
    return None


class GeoPoint(TypeDecorator):
    """Stores geographic coordinates as PostGIS geography(Point, 4326) in PostgreSQL.

    Why geography instead of geometry?
    ST_DWithin(geometry, geometry, 50) in EPSG:4326 measures 50 DEGREES (~5,500 km),
    whereas geography(Point, 4326) measures 50 METERS accurately on the spheroid.
    Falls back to WKT text on SQLite solely so pure-Python unit tests run without PostGIS.
    """

    impl = String(128)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(
                Geography(geometry_type="POINT", srid=4326, spatial_index=True)
            )
        return dialect.type_descriptor(String(128))

    def process_bind_param(self, value: Any, dialect):
        if value is None:
            return None
        if isinstance(value, tuple) and len(value) == 2:
            lat, lon = value
            return make_point_wkt(lon, lat)
        return str(value)

    def process_result_value(self, value: Any, dialect):
        return parse_point_coords(value)


class FlexibleJSON(TypeDecorator):
    """JSONB on PostgreSQL (indexable & compact), standard JSON on SQLite tests."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(JSON())
