"""End-to-end MedTech regulatory due diligence audit using Meridian Tier-A sources.

Combines FDA 510(k) predicate lineage, PMA filings, MAUDE adverse events,
Form 483 inspections, Class I/II recall risk ML, and the 8-authority global crosswalk.

Run:
    PYTHONPATH=src python examples/medtech_regulatory_audit.py
"""

from meridian_data import MeridianClient


def main() -> None:
    with MeridianClient() as client:
        # 1. Trace 510(k) predicate graph for K253370
        graph = client.get_predicate_graph("K253370", hops=2)
        print(
            f"Predicate Graph K253370: {graph.get('node_count')} nodes, "
            f"{graph.get('edge_count')} edges"
        )

        # 2. Check Class I/II recall risk ML for product code QBJ
        risk = client.get_recall_risk(product_code="QBJ", limit=5)
        print(
            f"Recall Risk (QBJ): {len(risk.get('device_cohorts', []))} cohorts, "
            f"{len(risk.get('product_code_risk', []))} product-code risk rows"
        )

        # 3. Inspect 8-Authority Commercial Tier-A Global Crosswalk
        crosswalk = client.search_global_regulatory_crosswalk(q="Edwards Lifesciences", limit=5)
        authorities = [a["authority_id"] for a in crosswalk.get("authorities_summary", [])]
        print(f"Commercial Tier-A Global Authorities ({len(authorities)}): {', '.join(authorities)}")

        # 4. FDA Facility Inspections & Form 483 citations in California
        insp = client.search_inspections_483(q="Dexcom", state="CA", limit=5)
        print(f"FDA Inspections in CA matching Dexcom: {len(insp.get('inspections', []))}")

        # 5. MedTech Patent portfolio search
        patents = client.search_patents(assignee="Intuitive Surgical", med_device_only=True, limit=3)
        print(f"USPTO MedTech Patents (Intuitive Surgical): {len(patents.get('items', []))} returned")


if __name__ == "__main__":
    main()
