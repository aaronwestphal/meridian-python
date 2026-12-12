"""LangChain StructuredTool connector for Meridian by Mountain Wave.

Requires optional dependency: ``pip install "meridian-data[langchain]"``
"""

from __future__ import annotations

import json
from typing import Any

from ..client import MeridianClient

MERIDIAN_LANGCHAIN_TOOL_NAMES: tuple[str, ...] = (
    "meridian_search_hub",
    "meridian_search_fda_510k",
    "meridian_predicate_graph",
    "meridian_search_fda_pma",
    "meridian_search_fda_maude",
    "meridian_global_regulatory_crosswalk",
    "meridian_inspections_483",
    "meridian_recall_risk",
    "meridian_search_patents",
    "meridian_search_development_pipeline",
    "meridian_search_advisers",
    "meridian_search_erisa_form5500",
    "meridian_search_govcon_contracts",
    "meridian_screen_sanctions",
    "meridian_company_dossier",
    "meridian_unified_dossier",
)


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def get_meridian_langchain_tools(client: MeridianClient | None = None) -> list[Any]:
    """Build a list of LangChain ``StructuredTool`` instances backed by Meridian.

    Imports ``langchain_core`` lazily so ``meridian-data`` has no hard dependency on LangChain.
    """
    try:
        from langchain_core.tools import StructuredTool
        from pydantic import BaseModel, Field
    except ImportError as exc:
        raise ImportError(
            'LangChain integration requires langchain-core and pydantic. '
            'Install with: pip install "meridian-data[langchain]"'
        ) from exc

    meridian = client or MeridianClient()

    class HubSearchArgs(BaseModel):
        q: str = Field(description="Search query (e.g., 'Edwards Lifesciences', 'Austin').")
        vertical: str | None = Field(
            default=None,
            description="Optional vertical ID (e.g., 'federal_procurement', 'municipal_civic').",
        )
        limit: int = Field(default=10, ge=1, le=100)

    class Fda510kArgs(BaseModel):
        q: str | None = Field(default=None, description="Keyword query across 510(k) clearances.")
        applicant: str | None = Field(default=None, description="Applicant name (e.g., 'Dexcom').")
        product_code: str | None = Field(default=None, description="3-letter FDA product code (e.g., 'QBJ').")
        limit: int = Field(default=10, ge=1, le=100)

    class PredicateGraphArgs(BaseModel):
        k_number: str = Field(description="FDA 510(k) number (e.g., 'K253370').")
        hops: int = Field(default=2, ge=1, le=4)

    class FdaPmaArgs(BaseModel):
        q: str | None = Field(default=None)
        applicant: str | None = Field(default=None, description="PMA applicant (e.g., 'Edwards Lifesciences').")
        product_code: str | None = Field(default=None)
        limit: int = Field(default=10, ge=1, le=100)

    class FdaMaudeArgs(BaseModel):
        q: str | None = Field(default=None)
        product_code: str | None = Field(default=None, description="3-letter FDA product code (e.g., 'QBJ').")
        limit: int = Field(default=10, ge=1, le=100)

    class CrosswalkArgs(BaseModel):
        q: str | None = Field(default=None, description="Company or device query (e.g., 'Intuitive Surgical').")
        jurisdiction: str | None = Field(default=None, description="Jurisdiction filter (e.g., 'EU', 'UK', 'CA', 'JP').")
        domain: str | None = Field(default=None, description="Domain filter ('medtech' or 'pharma').")
        limit: int = Field(default=10, ge=1, le=100)

    class InspectionsArgs(BaseModel):
        q: str | None = Field(default=None, description="Facility or firm name.")
        state: str | None = Field(default=None, description="Two-letter US state code (e.g., 'CA').")
        limit: int = Field(default=10, ge=1, le=100)

    class RecallRiskArgs(BaseModel):
        q: str | None = Field(default=None)
        product_code: str | None = Field(default=None, description="3-letter FDA product code (e.g., 'QBJ').")
        limit: int = Field(default=10, ge=1, le=100)

    class PatentsArgs(BaseModel):
        q: str | None = Field(default=None, description="Patent keyword query.")
        assignee: str | None = Field(default=None, description="Assignee name (e.g., 'Intuitive Surgical').")
        cpc: str | None = Field(default=None, description="CPC code prefix (e.g., 'A61B').")
        med_device_only: bool = Field(default=False)
        limit: int = Field(default=10, ge=1, le=100)

    class DevPipelineArgs(BaseModel):
        q: str | None = Field(default=None)
        city: str | None = Field(default=None, description="US city name (e.g., 'Austin', 'NYC').")
        state: str | None = Field(default=None, description="Two-letter US state code (e.g., 'TX', 'NY').")
        min_valuation: float | None = Field(default=None, description="Minimum project valuation in USD.")
        format: str = Field(default="json", description="'json' or 'geojson'.")
        limit: int = Field(default=10, ge=1, le=100)

    class AdvisersArgs(BaseModel):
        q: str | None = Field(default=None)
        state: str | None = Field(default=None, description="Two-letter US state code (e.g., 'NY').")
        limit: int = Field(default=10, ge=1, le=100)

    class ErisaArgs(BaseModel):
        q: str | None = Field(default=None, description="Sponsor or plan keyword (e.g., '401k').")
        state: str | None = Field(default=None, description="Two-letter US state code (e.g., 'TX').")
        limit: int = Field(default=10, ge=1, le=100)

    class GovConArgs(BaseModel):
        q: str | None = Field(default=None, description="Contractor name (e.g., 'Lockheed Martin', 'Honeywell').")
        agency: str | None = Field(default=None)
        fiscal_year: int | None = Field(default=None)
        group_by: str = Field(default="recipient", description="'recipient' or 'parent'.")
        limit: int = Field(default=10, ge=1, le=100)

    class SanctionsArgs(BaseModel):
        q: str | None = Field(default=None, description="Entity or individual name to screen.")
        sdn_type: str | None = Field(default=None)
        limit: int = Field(default=10, ge=1, le=100)

    class CompanyDossierArgs(BaseModel):
        company: str = Field(description="Company name (e.g., 'Dexcom', 'Edwards Lifesciences').")

    class UnifiedDossierArgs(BaseModel):
        q: str = Field(description="Entity name across all 17 verticals (e.g., 'Honeywell').")

    return [
        StructuredTool.from_function(
            func=lambda q, vertical=None, limit=10: _dump(
                meridian.search_hub(q=q, vertical=vertical, limit=limit)
            ),
            name="meridian_search_hub",
            description="Search across Meridian's 17 Tier-A public-domain intelligence verticals.",
            args_schema=HubSearchArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, applicant=None, product_code=None, limit=10: _dump(
                meridian.search_fda_510k(
                    q=q, applicant=applicant, product_code=product_code, limit=limit
                )
            ),
            name="meridian_search_fda_510k",
            description="Search FDA 510(k) medical device premarket clearances.",
            args_schema=Fda510kArgs,
        ),
        StructuredTool.from_function(
            func=lambda k_number, hops=2: _dump(
                meridian.get_predicate_graph(k_number=k_number, hops=hops)
            ),
            name="meridian_predicate_graph",
            description="Trace FDA 510(k) predicate device lineage for a clearance number such as K253370.",
            args_schema=PredicateGraphArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, applicant=None, product_code=None, limit=10: _dump(
                meridian.search_fda_pma(
                    q=q, applicant=applicant, product_code=product_code, limit=limit
                )
            ),
            name="meridian_search_fda_pma",
            description="Search FDA Premarket Approval (PMA) Class III device filings.",
            args_schema=FdaPmaArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, product_code=None, limit=10: _dump(
                meridian.search_fda_maude(q=q, product_code=product_code, limit=limit)
            ),
            name="meridian_search_fda_maude",
            description="Search FDA MAUDE medical device adverse event reports.",
            args_schema=FdaMaudeArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, jurisdiction=None, domain=None, limit=10: _dump(
                meridian.search_global_regulatory_crosswalk(
                    q=q, jurisdiction=jurisdiction, domain=domain, limit=limit
                )
            ),
            name="meridian_global_regulatory_crosswalk",
            description="Search the Tier-A 8-authority global regulatory crosswalk (FDA, EU, UK MHRA, Health Canada, PMDA, TGA, ANVISA, Swissmedic).",
            args_schema=CrosswalkArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, state=None, limit=10: _dump(
                meridian.search_inspections_483(q=q, state=state, limit=limit)
            ),
            name="meridian_inspections_483",
            description="Search FDA facility inspections, OAI classifications, and Form 483 citations.",
            args_schema=InspectionsArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, product_code=None, limit=10: _dump(
                meridian.get_recall_risk(q=q, product_code=product_code, limit=limit)
            ),
            name="meridian_recall_risk",
            description="Retrieve ML-calibrated Class I/II medical device recall risk predictions.",
            args_schema=RecallRiskArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, assignee=None, cpc=None, med_device_only=False, limit=10: _dump(
                meridian.search_patents(
                    q=q,
                    assignee=assignee,
                    cpc=cpc,
                    med_device_only=med_device_only,
                    limit=limit,
                )
            ),
            name="meridian_search_patents",
            description="Search 14.5M+ USPTO patents and applications.",
            args_schema=PatentsArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, city=None, state=None, min_valuation=None, format="json", limit=10: _dump(
                meridian.search_development_pipeline(
                    q=q,
                    city=city,
                    state=state,
                    min_valuation=min_valuation,
                    format=format,
                    limit=limit,
                )
            ),
            name="meridian_search_development_pipeline",
            description="Search US construction permits and 1.77M+ national development pipeline leads (supports format='geojson').",
            args_schema=DevPipelineArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, state=None, limit=10: _dump(
                meridian.search_advisers(q=q, state=state, limit=limit)
            ),
            name="meridian_search_advisers",
            description="Screen 46.2K SEC Form ADV Registered Investment Advisers (Tier-A SEC data only).",
            args_schema=AdvisersArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, state=None, limit=10: _dump(
                meridian.search_erisa_form5500(q=q, state=state, limit=limit)
            ),
            name="meridian_search_erisa_form5500",
            description="Search 6.85M DOL ERISA Form 5500 corporate retirement plans.",
            args_schema=ErisaArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, agency=None, fiscal_year=None, group_by="recipient", limit=10: _dump(
                meridian.search_govcon_contracts(
                    q=q,
                    agency=agency,
                    fiscal_year=fiscal_year,
                    group_by=group_by,
                    limit=limit,
                )
            ),
            name="meridian_search_govcon_contracts",
            description="Search 238M+ USAspending federal contracts and parent rollups.",
            args_schema=GovConArgs,
        ),
        StructuredTool.from_function(
            func=lambda q=None, sdn_type=None, limit=10: _dump(
                meridian.screen_sanctions(q=q, sdn_type=sdn_type, limit=limit)
            ),
            name="meridian_screen_sanctions",
            description="Screen entities against OFAC SDN and Commerce BIS Consolidated Screening Lists.",
            args_schema=SanctionsArgs,
        ),
        StructuredTool.from_function(
            func=lambda company: _dump(meridian.get_company_dossier(company=company)),
            name="meridian_company_dossier",
            description="Retrieve a cross-agency MedTech & federal company intelligence dossier.",
            args_schema=CompanyDossierArgs,
        ),
        StructuredTool.from_function(
            func=lambda q: _dump(meridian.get_unified_dossier(q=q)),
            name="meridian_unified_dossier",
            description="Retrieve a 17-vertical unified cross-agency corporate dossier.",
            args_schema=UnifiedDossierArgs,
        ),
    ]
