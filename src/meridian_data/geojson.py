"""RFC 7946 GeoJSON conversion helpers for Meridian geospatial and permit records."""

from __future__ import annotations

from typing import Any

TRUST_CENTER_URL = "https://meridian.mountainwave.ai/trust"


def records_to_geojson(
    items: list[dict[str, Any]],
    *,
    metadata: dict[str, Any] | None = None,
    id_field: str = "project_uid",
) -> dict[str, Any]:
    """Convert Meridian development pipeline or permit records to RFC 7946 GeoJSON.

    Items with numeric ``longitude``/``latitude`` (or ``lon``/``lat``) receive a
    ``Point`` geometry. Items without coordinates receive ``geometry: None`` per
    RFC 7946 Section 3.2 so no leads are silently dropped.
    """
    features: list[dict[str, Any]] = []
    geocoded_count = 0

    for idx, item in enumerate(items):
        lat = item.get("latitude") if item.get("latitude") is not None else item.get("lat")
        lon = item.get("longitude") if item.get("longitude") is not None else item.get("lon")

        geometry: dict[str, Any] | None = None
        if lat is not None and lon is not None:
            try:
                lat_f = float(lat)
                lon_f = float(lon)
                if -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0:
                    geometry = {"type": "Point", "coordinates": [lon_f, lat_f]}
                    geocoded_count += 1
            except (TypeError, ValueError):
                geometry = None

        feature: dict[str, Any] = {
            "type": "Feature",
            "id": item.get(id_field) or item.get("record_id") or str(idx),
            "geometry": geometry,
            "properties": dict(item),
        }
        features.append(feature)

    collection: dict[str, Any] = {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            **(metadata or {}),
            "feature_count": len(features),
            "geocoded_count": geocoded_count,
            "provenance": "17 U.S.C. § 105 & US State/Municipal Open Data (Commercial Tier-A)",
            "trust_center": TRUST_CENTER_URL,
        },
    }
    return collection
