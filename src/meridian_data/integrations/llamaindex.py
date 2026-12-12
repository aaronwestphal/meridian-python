"""LlamaIndex BaseToolSpec adapter for Meridian by Mountain Wave.

Uses a lazy import of ``llama_index.core.tools.tool_spec.BaseToolSpec`` so
``meridian-data`` stays dependency-free beyond ``httpx``.
Install with: ``pip install "meridian-data[llamaindex]"``.
"""

from __future__ import annotations

import json
from typing import Any

from ..client import MeridianClient

try:
    from llama_index.core.tools.tool_spec.base import BaseToolSpec as _LlamaBaseToolSpec

    LLAMAINDEX_AVAILABLE = True
except ImportError:
    LLAMAINDEX_AVAILABLE = False

    class _LlamaBaseToolSpec:  # type: ignore[no-redef]
        """Lightweight fallback base when ``llama-index-core`` is not installed."""

        spec_functions: list[str] = []

        def to_tool_list(self, *args: Any, **kwargs: Any) -> list[Any]:
            raise ImportError(
                'LlamaIndex integration requires llama-index-core. '
                'Install with: pip install "meridian-data[llamaindex]"'
            )


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


class MeridianToolSpec(_LlamaBaseToolSpec):
    """LlamaIndex ToolSpec exposing Meridian's Tier-A public intelligence verticals."""

    spec_functions: list[str] = [
        "search_hub",
        "search_patents",
        "search_fda_510k",
        "get_predicate_graph",
        "search_fda_pma",
        "search_fda_maude",
        "search_global_regulatory_crosswalk",
        "search_inspections_483",
        "get_recall_risk",
        "search_development_pipeline",
        "search_advisers",
        "search_erisa_form5500",
        "search_govcon_contracts",
        "screen_sanctions",
        "get_company_dossier",
        "get_unified_dossier",
    ]

    def __init__(
        self,
        client: MeridianClient | None = None,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        super().__init__()
        if client is not None:
            self.client = client
        else:
            kw: dict[str, Any] = {}
            if api_key is not None:
                kw["api_key"] = api_key
            if base_url is not None:
                kw["base_url"] = base_url
            self.client = MeridianClient(**kw)

    def search_hub(self, q: str, vertical: str | None = None, limit: int = 10) -> str:
        """Search across Meridian's 17 connected public-domain intelligence verticals."""
        return _dump(self.client.search_hub(q=q, vertical=vertical, limit=limit))

    def search_patents(
        self,
        q: str | None = None,
        assignee: str | None = None,
        cpc: str | None = None,
        med_device_only: bool = False,
        limit: int = 10,
    ) -> str:
        """Search 14.5M+ USPTO patents and applications."""
        return _dump(
            self.client.search_patents(
                q=q, assignee=assignee, cpc=cpc, med_device_only=med_device_only, limit=limit
            )
        )

    def search_fda_510k(
        self,
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 10,
    ) -> str:
        """Search FDA 510(k) medical device premarket clearances."""
        return _dump(
            self.client.search_fda_510k(
                q=q, applicant=applicant, product_code=product_code, limit=limit
            )
        )

    def get_predicate_graph(self, k_number: str, hops: int = 2) -> str:
        """Retrieve multi-hop FDA 510(k) predicate lineage for a K-number such as K253370."""
        return _dump(self.client.get_predicate_graph(k_number=k_number, hops=hops))

    def search_fda_pma(
        self,
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 10,
    ) -> str:
        """Search FDA Premarket Approval (PMA) Class III filings."""
        return _dump(
            self.client.search_fda_pma(
                q=q, applicant=applicant, product_code=product_code, limit=limit
            )
        )

    def search_fda_maude(
        self,
        q: str | None = None,
        product_code: str | None = None,
        limit: int = 10,
    ) -> str:
        """Search FDA MAUDE medical device adverse event reports."""
        return _dump(self.client.search_fda_maude(q=q, product_code=product_code, limit=limit))

    def search_global_regulatory_crosswalk(
        self,
        q: str | None = None,
        jurisdiction: str | None = None,
        domain: str | None = None,
        limit: int = 10,
    ) -> str:
        """Query the Commercial Tier-A 8-authority global regulatory crosswalk."""
        return _dump(
            self.client.search_global_regulatory_crosswalk(
                q=q, jurisdiction=jurisdiction, domain=domain, limit=limit
            )
        )

    def search_inspections_483(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 10,
    ) -> str:
        """Search FDA facility inspections and Form 483 citations."""
        return _dump(self.client.search_inspections_483(q=q, state=state, limit=limit))

    def get_recall_risk(
        self,
        q: str | None = None,
        product_code: str | None = None,
        limit: int = 10,
    ) -> str:
        """Retrieve ML-calibrated medical device recall risk predictions."""
        return _dump(self.client.get_recall_risk(q=q, product_code=product_code, limit=limit))

    def search_development_pipeline(
        self,
        q: str | None = None,
        city: str | None = None,
        state: str | None = None,
        min_valuation: float | None = None,
        format: str = "json",
        limit: int = 10,
    ) -> str:
        """Search US metro construction permits and 1.77M+ national development pipeline leads."""
        return _dump(
            self.client.search_development_pipeline(
                q=q,
                city=city,
                state=state,
                min_valuation=min_valuation,
                format=format,
                limit=limit,
            )
        )

    def search_advisers(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 10,
    ) -> str:
        """Screen 46.2K SEC Form ADV Registered Investment Advisers (Tier-A SEC only)."""
        return _dump(self.client.search_advisers(q=q, state=state, limit=limit))

    def search_erisa_form5500(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 10,
    ) -> str:
        """Query 6.85M DOL ERISA Form 5500 corporate retirement plans."""
        return _dump(self.client.search_erisa_form5500(q=q, state=state, limit=limit))

    def search_govcon_contracts(
        self,
        q: str | None = None,
        agency: str | None = None,
        fiscal_year: int | None = None,
        group_by: str = "recipient",
        limit: int = 10,
    ) -> str:
        """Search 238M+ USAspending federal contracts and parent rollups."""
        return _dump(
            self.client.search_govcon_contracts(
                q=q, agency=agency, fiscal_year=fiscal_year, group_by=group_by, limit=limit
            )
        )

    def screen_sanctions(
        self,
        q: str | None = None,
        sdn_type: str | None = None,
        limit: int = 10,
    ) -> str:
        """Screen entities against OFAC SDN and Commerce BIS Consolidated Screening Lists."""
        return _dump(self.client.screen_sanctions(q=q, sdn_type=sdn_type, limit=limit))

    def get_company_dossier(self, company: str) -> str:
        """Retrieve a MedTech & federal company intelligence dossier."""
        return _dump(self.client.get_company_dossier(company=company))

    def get_unified_dossier(self, q: str) -> str:
        """Retrieve a 17-vertical unified cross-agency corporate dossier."""
        return _dump(self.client.get_unified_dossier(q=q))
