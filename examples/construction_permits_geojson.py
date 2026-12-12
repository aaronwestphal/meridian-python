"""Fetch US construction permits & development pipeline leads as RFC 7946 GeoJSON.

Run:
    PYTHONPATH=src python examples/construction_permits_geojson.py
"""

import json

from meridian_data import MeridianClient


def main() -> None:
    with MeridianClient() as client:
        fc = client.search_development_pipeline(
            city="Austin",
            state="TX",
            min_valuation=1_000_000,
            format="geojson",
            limit=5,
        )
        print(f"GeoJSON type: {fc['type']}")
        print(f"Features returned: {len(fc['features'])}")
        print(f"Total matching in Austin, TX >= $1M: {fc['metadata'].get('total_matching')}")
        for feat in fc["features"][:3]:
            props = feat["properties"]
            print(
                f"  - {props.get('project_name')} | stage={props.get('stage')} | "
                f"valuation=${props.get('valuation_usd') or 0:,.0f} | geometry={feat['geometry']}"
            )

        # Ready to drop directly into Mapbox, Kepler.gl, QGIS, or GeoPandas
        preview = json.dumps(fc["features"][0], indent=2) if fc["features"] else "{}"
        print("\nFirst GeoJSON Feature preview:\n", preview[:500])


if __name__ == "__main__":
    main()
