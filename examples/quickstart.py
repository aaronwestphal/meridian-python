"""Quickstart example for the Meridian Data Python SDK.

Run:
    PYTHONPATH=src python examples/quickstart.py
"""

from meridian_data import MeridianClient


def main() -> None:
    with MeridianClient() as client:
        # 1. Cross-vertical Universal Hub search
        hub = client.search_hub("Edwards Lifesciences", limit=3)
        print(f"Hub matches for Edwards Lifesciences: {hub.get('total_matching')} total")

        # 2. FDA 510(k) clearance lookup by product code
        clearances = client.search_fda_510k(product_code="QBJ", limit=3)
        for item in clearances.get("items", []):
            print(f"  510(k) {item.get('k_number_display')}: {item.get('applicant')} — {item.get('device_name')}")

        # 3. USAspending federal contracts rollup by corporate parent
        govcon = client.search_govcon_contracts(q="Lockheed Martin", group_by="parent", limit=3)
        for row in govcon.get("items", []):
            print(
                f"  GovCon: {row.get('parent_name') or row.get('recipient_name')} "
                f"(${row.get('total_obligated_usd', 0):,.0f})"
            )

        # 4. Unified 17-vertical corporate dossier
        dossier = client.get_unified_dossier(q="Honeywell")
        print(
            f"Unified Dossier (Honeywell): {dossier.get('domains_matched_count')} verticals matched"
        )


if __name__ == "__main__":
    main()
