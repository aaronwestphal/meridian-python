"""CrewAI BaseTool adapters for Meridian by Mountain Wave.

Uses a lazy import of ``crewai.tools.BaseTool`` so ``meridian-data`` has zero hard
dependency on CrewAI. When CrewAI is installed, each tool inherits directly from
``crewai.tools.BaseTool``. Install with: ``pip install "meridian-data[crewai]"``.
"""

from __future__ import annotations

import json
from typing import Any

from ..client import MeridianClient

try:
    from crewai.tools import BaseTool as _CrewAIBaseTool

    CREWAI_AVAILABLE = True
except ImportError:
    CREWAI_AVAILABLE = False

    class _CrewAIBaseTool:  # type: ignore[no-redef]
        """Lightweight fallback base when ``crewai`` is not installed."""

        name: str = ""
        description: str = ""

        def __init__(self, **kwargs: Any) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)

        def run(self, *args: Any, **kwargs: Any) -> str:
            return self._run(*args, **kwargs)

        def _run(self, *args: Any, **kwargs: Any) -> str:
            raise NotImplementedError


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


class _MeridianCrewToolBase(_CrewAIBaseTool):
    """Shared client lifecycle mixin for Meridian CrewAI tools."""

    api_key: str | None = None
    base_url: str | None = None

    def __init__(
        self,
        client: MeridianClient | None = None,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._client = client
        self.api_key = api_key
        self.base_url = base_url

    def _get_client(self) -> MeridianClient:
        if self._client is None:
            kw: dict[str, Any] = {}
            if self.api_key is not None:
                kw["api_key"] = self.api_key
            if self.base_url is not None:
                kw["base_url"] = self.base_url
            self._client = MeridianClient(**kw)
        return self._client


class MeridianSearchTool(_MeridianCrewToolBase):
    """CrewAI tool for searching Meridian's 17 connected public-domain intelligence verticals."""

    name: str = "meridian_search"
    description: str = (
        "Search 574.8M+ Tier-A public-domain and open-government records across 17 "
        "verticals (FDA, patents, construction permits, SEC advisers, ERISA, GovCon, OFAC)."
    )

    def _run(self, q: str, vertical: str | None = None, limit: int = 10) -> str:
        return _dump(self._get_client().search_hub(q=q, vertical=vertical, limit=limit))


class MeridianRegulatoryTool(_MeridianCrewToolBase):
    """CrewAI tool for FDA 510(k), PMA, MAUDE, Form 483 inspections, recall risk, and global crosswalk."""

    name: str = "meridian_regulatory"
    description: str = (
        "Query FDA 510(k), predicate graphs, PMA, MAUDE adverse events, Form 483 "
        "inspections, Class I/II recall risk ML, and the 8-authority Tier-A global crosswalk."
    )

    def _run(
        self,
        action: str = "510k",
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        k_number: str | None = None,
        jurisdiction: str | None = None,
        state: str | None = None,
        limit: int = 10,
    ) -> str:
        client = self._get_client()
        act = action.lower().strip()
        if act == "510k":
            data = client.search_fda_510k(
                q=q, applicant=applicant, product_code=product_code, limit=limit
            )
        elif act == "predicate_graph":
            if not k_number:
                raise ValueError("k_number is required when action='predicate_graph'")
            data = client.get_predicate_graph(k_number=k_number)
        elif act == "pma":
            data = client.search_fda_pma(
                q=q, applicant=applicant, product_code=product_code, limit=limit
            )
        elif act == "maude":
            data = client.search_fda_maude(q=q, product_code=product_code, limit=limit)
        elif act == "crosswalk":
            data = client.search_global_regulatory_crosswalk(
                q=q, jurisdiction=jurisdiction, limit=limit
            )
        elif act == "inspections_483":
            data = client.search_inspections_483(q=q, state=state, limit=limit)
        elif act == "recall_risk":
            data = client.get_recall_risk(q=q, product_code=product_code, limit=limit)
        else:
            raise ValueError(
                f"Unsupported regulatory action '{action}'. Expected one of: "
                "510k, predicate_graph, pma, maude, crosswalk, inspections_483, recall_risk."
            )
        return _dump(data)


class MeridianPermitsTool(_MeridianCrewToolBase):
    """CrewAI tool for US metro construction permits and national development pipeline leads."""

    name: str = "meridian_permits"
    description: str = (
        "Search 6.94M US metro construction permits and 1.77M+ development pipeline projects "
        "by city, state, keyword, or minimum valuation (supports JSON and RFC 7946 GeoJSON)."
    )

    def _run(
        self,
        q: str | None = None,
        city: str | None = None,
        state: str | None = None,
        min_valuation: float | None = None,
        format: str = "json",
        limit: int = 10,
    ) -> str:
        data = self._get_client().search_development_pipeline(
            q=q,
            city=city,
            state=state,
            min_valuation=min_valuation,
            format=format,
            limit=limit,
        )
        return _dump(data)


class MeridianGovConTool(_MeridianCrewToolBase):
    """CrewAI tool for USAspending federal contracts, corporate parent rollups, and OFAC/BIS KYB."""

    name: str = "meridian_govcon"
    description: str = (
        "Query 238M+ USAspending federal contracts with corporate parent rollups, or run "
        "OFAC SDN & Commerce BIS Consolidated Screening List sanctions checks."
    )

    def _run(
        self,
        q: str | None = None,
        agency: str | None = None,
        fiscal_year: int | None = None,
        group_by: str = "recipient",
        screen_sanctions: bool = False,
        limit: int = 10,
    ) -> str:
        client = self._get_client()
        if screen_sanctions:
            return _dump(client.screen_sanctions(q=q, limit=limit))
        return _dump(
            client.search_govcon_contracts(
                q=q,
                agency=agency,
                fiscal_year=fiscal_year,
                group_by=group_by,
                limit=limit,
            )
        )
