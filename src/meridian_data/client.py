"""Sync and async HTTP clients for the Meridian by Mountain Wave Public Intelligence API.

All endpoints exposed by this SDK query strictly Commercial Tier-A public-domain and
open-government datasets (17 U.S.C. § 105, CC0 1.0, CC BY 4.0, UK OGL v3.0, Health
Canada OGL, PMDA PDL 1.0). See https://meridian.mountainwave.ai/trust for full
provenance and license clearances.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .exceptions import (
    MeridianAPIError,
    MeridianAuthError,
    MeridianPaymentRequiredError,
    MeridianRateLimitError,
)
from .geojson import records_to_geojson

__version__ = "0.1.0"

DEFAULT_BASE_URL = "https://meridian.mountainwave.ai"
TRUST_CENTER_URL = "https://meridian.mountainwave.ai/trust"
MCP_ENDPOINT_URL = f"{DEFAULT_BASE_URL}/mcp"

# Curated Commercial Tier-A sample SKUs backed by live /api/v1/hub/export/{dataset}
# Used when a dedicated /api/v1/enterprise/samples manifest route is not exposed.
_TIER_A_SAMPLE_CATALOG: list[dict[str, Any]] = [
    {
        "sku": "development_pipeline",
        "aliases": ["construction-permits", "dev-pipeline"],
        "dataset": "development_pipeline",
        "title": "US National Development Pipeline & Construction Leads (1.77M+ projects)",
        "vertical": "municipal_civic",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 & US State/Municipal Civic Open Data",
        "formats": ["csv", "json"],
    },
    {
        "sku": "municipal_permits",
        "aliases": ["permits"],
        "dataset": "municipal_permits",
        "title": "US Metro Building Permits (6.94M+ permits across 50+ metros)",
        "vertical": "municipal_civic",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "US Municipal Open Data Portals (Commercial Tier-A)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "global_5jurisdiction_crosswalk",
        "aliases": ["fda-regulatory", "global-crosswalk"],
        "dataset": "global_5jurisdiction_crosswalk",
        "title": "8-Authority Global MedTech & Pharma Regulatory Crosswalk",
        "vertical": "medtech_regulatory",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (FDA), UK OGL v3.0 (MHRA), Health Canada OGL, PMDA PDL 1.0, EU Open Data",
        "formats": ["csv", "json"],
    },
    {
        "sku": "fda_inspections_oai_facilities",
        "aliases": ["fda-inspections", "inspections-483"],
        "dataset": "fda_inspections_oai_facilities",
        "title": "FDA Facility Inspections & Form 483 Compliance Rollup",
        "vertical": "medtech_regulatory",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. FDA Inspection Classification & FOIA Reading Room)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "fda_recall_predictions_cohorts",
        "aliases": ["recall-risk", "fda-recall-risk"],
        "dataset": "fda_recall_predictions_cohorts",
        "title": "FDA Class I/II Medical Device Recall Risk ML Cohorts",
        "vertical": "medtech_regulatory",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. FDA MAUDE, Recalls & 510(k) Derived ML Features)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "fda_510k_predicate_edges",
        "aliases": ["predicate-graph", "fda-510k"],
        "dataset": "fda_510k_predicate_edges",
        "title": "FDA 510(k) Substantial Equivalence Predicate Graph Edges",
        "vertical": "medtech_regulatory",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. FDA CDRH 510(k) Summaries)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "advisers",
        "aliases": ["sec-advisers", "sec-adv", "rias"],
        "dataset": "advisers",
        "title": "SEC Form ADV Registered Investment Advisers (46.2K RIAs)",
        "vertical": "capital_markets_advisers",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. SEC Form ADV Public Filings — Tier-A Only)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "private_funds",
        "aliases": ["sec-form-d", "sec-private-funds"],
        "dataset": "private_funds",
        "title": "SEC Form ADV Schedule D Private Funds & Capital Filings",
        "vertical": "capital_markets_advisers",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. SEC Form ADV & Form D Filings)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "erisa_service_providers",
        "aliases": ["erisa-5500", "dol-form-5500"],
        "dataset": "erisa_service_providers",
        "title": "DOL ERISA Form 5500 Retirement Plans & Schedule C Providers",
        "vertical": "workforce_benefits_lending",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. Department of Labor EBSA Form 5500)",
        "formats": ["csv", "json"],
    },
    {
        "sku": "govcon_contractors",
        "aliases": ["govcon", "usaspending"],
        "dataset": "govcon_contractors",
        "title": "USAspending Federal Contractors & Parent Rollups (238M+ awards)",
        "vertical": "federal_procurement",
        "commercial_tier": "commercial_resellable",
        "resale_permitted": True,
        "provenance": "17 U.S.C. § 105 (U.S. Treasury USAspending.gov & SAM.gov)",
        "formats": ["csv", "json"],
    },
]

_SKU_ALIAS_MAP: dict[str, str] = {}
for _entry in _TIER_A_SAMPLE_CATALOG:
    _SKU_ALIAS_MAP[_entry["sku"]] = _entry["dataset"]
    for _alias in _entry["aliases"]:
        _SKU_ALIAS_MAP[_alias] = _entry["dataset"]


def _clean_params(params: dict[str, Any]) -> dict[str, Any]:
    """Drop None values while preserving False and 0."""
    return {k: v for k, v in params.items() if v is not None}


def _build_headers(
    api_key: str | None,
    x402_payment: str | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, str]:
    headers: dict[str, str] = {
        "Accept": "application/json",
        "User-Agent": f"meridian-data-python/{__version__}",
    }
    if api_key:
        headers["X-API-Key"] = api_key
    if x402_payment:
        headers["PAYMENT-SIGNATURE"] = x402_payment
    if extra_headers:
        headers.update(extra_headers)
    return headers


def _parse_retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _raise_for_status(response: httpx.Response) -> None:
    if response.status_code < 400:
        return

    body: Any
    try:
        body = response.json()
    except Exception:
        body = response.text

    detail = (
        body.get("detail")
        if isinstance(body, dict) and "detail" in body
        else (str(body)[:300] if body else response.reason_phrase)
    )
    url = str(response.request.url)

    if response.status_code in (401, 403):
        raise MeridianAuthError(
            f"Meridian auth/tier error ({response.status_code}): {detail}",
            status_code=response.status_code,
            response_body=body,
            url=url,
        )
    if response.status_code == 402:
        reqs = body if isinstance(body, dict) else {}
        raise MeridianPaymentRequiredError(
            f"Meridian x402 payment required (402): {detail}",
            x402_requirements=reqs,
            status_code=402,
            response_body=body,
            url=url,
        )
    if response.status_code == 429:
        raise MeridianRateLimitError(
            f"Meridian rate limit exceeded (429): {detail}",
            retry_after=_parse_retry_after(response),
            status_code=429,
            response_body=body,
            url=url,
        )
    raise MeridianAPIError(
        f"Meridian API error ({response.status_code}): {detail}",
        status_code=response.status_code,
        response_body=body,
        url=url,
    )


def _strip_non_commercial_authorities(payload: dict[str, Any]) -> dict[str, Any]:
    """Ensure strictly Tier-A commercial-resellable authorities in global crosswalk responses."""
    if not isinstance(payload, dict):
        return payload
    authorities = payload.get("authorities_summary")
    if isinstance(authorities, list):
        payload = dict(payload)
        payload["authorities_summary"] = [
            row
            for row in authorities
            if isinstance(row, dict)
            and row.get("commercial_tier") == "commercial_resellable"
            and bool(row.get("resale_permitted"))
        ]
    return payload


def _filter_inspections_by_state(
    payload: dict[str, Any],
    state: str | None,
    limit: int,
) -> dict[str, Any]:
    if not state or not isinstance(payload, dict):
        return payload
    target = state.strip().upper()
    out = dict(payload)
    rows = out.get("inspections")
    if isinstance(rows, list):
        filtered = [r for r in rows if str(r.get("state") or "").strip().upper() == target]
        out["inspections"] = filtered[:limit]
    if isinstance(out.get("filters"), dict):
        out["filters"] = {**out["filters"], "state": target}
    return out


def _filter_erisa_by_state(
    payload: dict[str, Any],
    state: str | None,
    limit: int,
) -> dict[str, Any]:
    if not state or not isinstance(payload, dict):
        return payload
    target = state.strip().upper()
    out = dict(payload)
    items = out.get("items")
    if isinstance(items, list):
        filtered = [r for r in items if str(r.get("state") or "").strip().upper() == target]
        out["items"] = filtered[:limit]
        out["returned"] = len(out["items"])
        out["state_filter"] = target
    return out


def _maybe_convert_pipeline_geojson(
    payload: dict[str, Any],
    output_format: str,
) -> dict[str, Any]:
    if output_format.lower() != "geojson":
        return payload
    if isinstance(payload, dict) and payload.get("type") == "FeatureCollection":
        return payload
    items = payload.get("items", []) if isinstance(payload, dict) else []
    meta = {
        "total_matching": payload.get("total_matching") if isinstance(payload, dict) else len(items),
        "returned": len(items),
        "filters": payload.get("filters") if isinstance(payload, dict) else {},
        "latency_ms": payload.get("latency_ms") if isinstance(payload, dict) else None,
    }
    return records_to_geojson(items, metadata=meta, id_field="project_uid")


def _fallback_sample_catalog(base_url: str) -> dict[str, Any]:
    samples = []
    base = base_url.rstrip("/")
    for item in _TIER_A_SAMPLE_CATALOG:
        samples.append(
            {
                "sku": item["sku"],
                "aliases": list(item["aliases"]),
                "dataset": item["dataset"],
                "title": item["title"],
                "vertical": item["vertical"],
                "commercial_tier": item["commercial_tier"],
                "resale_permitted": item["resale_permitted"],
                "provenance": item["provenance"],
                "formats": list(item["formats"]),
                "download_url": f"{base}/api/v1/hub/export/{item['dataset']}?format=csv&limit=100",
                "trust_center_url": TRUST_CENTER_URL,
            }
        )
    return {
        "source": "meridian_tier_a_export_catalog",
        "commercial_tier": "commercial_resellable",
        "trust_center_url": TRUST_CENTER_URL,
        "count": len(samples),
        "samples": samples,
    }


def _unwrap_mcp_response(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise MeridianAPIError("Invalid MCP JSON-RPC response payload", response_body=payload)
    if "error" in payload and payload["error"] is not None:
        err = payload["error"]
        msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
        raise MeridianAPIError(f"MCP error: {msg}", response_body=payload)
    result = payload.get("result")
    return result if isinstance(result, dict) else {"result": result}


def _parse_mcp_tool_result(result: dict[str, Any]) -> dict[str, Any]:
    """Decode structured JSON embedded inside MCP TextContent blocks when present."""
    out = dict(result)
    content = out.get("content")
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, dict) and first.get("type") == "text" and isinstance(first.get("text"), str):
            try:
                out["parsed"] = json.loads(first["text"])
            except json.JSONDecodeError:
                pass
    return out


class MeridianClient:
    """Synchronous client for the Meridian by Mountain Wave Universal Public Intelligence API.

    Example:
        >>> from meridian_data import MeridianClient
        >>> with MeridianClient() as client:
        ...     res = client.search_fda_510k(product_code="QBJ", limit=5)
        ...     print(len(res["items"]))
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 2,
        x402_payment: str | None = None,
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key if api_key is not None else os.environ.get("MERIDIAN_API_KEY")
        self.x402_payment = x402_payment
        self.max_retries = max(0, int(max_retries))
        self._owns_client = http_client is None
        self._rpc_id = 0
        self._client = http_client or httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers=_build_headers(self.api_key, self.x402_payment),
            transport=transport,
            follow_redirects=True,
        )

    def __enter__(self) -> MeridianClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _next_rpc_id(self) -> int:
        self._rpc_id += 1
        return self._rpc_id

    def _request_raw(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        cleaned = _clean_params(params) if params else None
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.request(
                    method,
                    path,
                    params=cleaned,
                    json=json_body,
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(0.4 * (2**attempt))
                    continue
                raise MeridianAPIError(f"HTTP transport error calling {path}: {exc}") from exc

            if response.status_code in (429, 502, 503, 504) and attempt < self.max_retries:
                delay = _parse_retry_after(response)
                if delay is None:
                    delay = 0.5 * (2**attempt)
                time.sleep(min(delay, 5.0))
                continue

            _raise_for_status(response)
            return response

        raise MeridianAPIError(f"Request to {path} failed after retries: {last_exc}")

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        response = self._request_raw(
            method, path, params=params, json_body=json_body, headers=headers
        )
        return response.json()

    # ------------------------------------------------------------------
    # Onboarding & Discovery
    # ------------------------------------------------------------------

    def create_sandbox_key(
        self,
        label: str = "Developer Sandbox Key",
        email: str | None = None,
        organization: str | None = None,
    ) -> dict[str, Any]:
        """Provision a free 500 calls/month sandbox API key via ``POST /api/v1/keys/sandbox``."""
        payload = _clean_params({"label": label, "email": email, "organization": organization})
        return self._request_json("POST", "/api/v1/keys/sandbox", json_body=payload)

    def x402_tariffs(self) -> dict[str, Any]:
        """Fetch live x402 Base Mainnet USDC pay-per-call tariffs from ``/.well-known/x402.json``."""
        return self._request_json("GET", "/.well-known/x402.json")

    # ------------------------------------------------------------------
    # Universal Hub & Patents
    # ------------------------------------------------------------------

    def search_hub(
        self,
        q: str,
        vertical: str | None = None,
        limit: int = 25,
        *,
        state: str | None = None,
        entity: str | None = None,
    ) -> dict[str, Any]:
        """Search across Meridian's 17 connected public-domain verticals."""
        return self._request_json(
            "GET",
            "/api/v1/hub/search",
            params={"q": q, "domain": vertical, "state": state, "entity": entity, "limit": limit},
        )

    def search_patents(
        self,
        q: str | None = None,
        assignee: str | None = None,
        cpc: str | None = None,
        med_device_only: bool = False,
        limit: int = 25,
        *,
        date_from: str | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Search 14.5M+ USPTO patents and applications (17 U.S.C. § 105)."""
        return self._request_json(
            "GET",
            "/api/v1/patents/search",
            params={
                "q": q,
                "assignee": assignee,
                "cpc": cpc,
                "med_device_only": med_device_only,
                "date_from": date_from,
                "limit": limit,
                "offset": offset,
            },
        )

    # ------------------------------------------------------------------
    # FDA & Global Regulatory Intelligence (Strict Tier-A)
    # ------------------------------------------------------------------

    def search_fda_510k(
        self,
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        k_number: str | None = None,
        year_from: int | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Search FDA 510(k) premarket notifications (17 U.S.C. § 105)."""
        return self._request_json(
            "GET",
            "/api/v1/fda/510k/search",
            params={
                "q": q,
                "k_number": k_number,
                "applicant": applicant,
                "product_code": product_code,
                "year_from": year_from,
                "limit": limit,
                "offset": offset,
            },
        )

    def get_predicate_graph(self, k_number: str, *, hops: int = 2) -> dict[str, Any]:
        """Fetch the multi-hop FDA 510(k) predicate lineage graph for a clearance number."""
        safe_k = quote(k_number.strip().upper(), safe="")
        return self._request_json(
            "GET",
            f"/api/v1/fda/510k/{safe_k}/predicate-graph",
            params={"hops": hops},
        )

    def search_fda_pma(
        self,
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        year_from: int | None = None,
        originals_only: bool = False,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Search FDA Premarket Approvals (PMA) and supplements."""
        return self._request_json(
            "GET",
            "/api/v1/fda/pma/search",
            params={
                "q": q,
                "applicant": applicant,
                "product_code": product_code,
                "year_from": year_from,
                "originals_only": originals_only,
                "limit": limit,
                "offset": offset,
            },
        )

    def search_fda_maude(
        self,
        q: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        manufacturer: str | None = None,
        brand: str | None = None,
        event_type: str | None = None,
        year_from: int | None = None,
    ) -> dict[str, Any]:
        """Search FDA MAUDE medical device adverse event reports."""
        return self._request_json(
            "GET",
            "/api/v1/fda/maude/search",
            params={
                "q": q,
                "manufacturer": manufacturer,
                "product_code": product_code,
                "brand": brand,
                "event_type": event_type,
                "year_from": year_from,
                "limit": limit,
            },
        )

    def search_global_regulatory_crosswalk(
        self,
        q: str | None = None,
        jurisdiction: str | None = None,
        domain: str | None = None,
        limit: int = 25,
        *,
        min_jurisdictions: int = 2,
    ) -> dict[str, Any]:
        """Query the Commercial Tier-A 8-Authority Global Regulatory Crosswalk.

        Covers FDA, EU EUDAMED, EU EMA, UK MHRA (UK OGL v3.0), Health Canada MDALL
        (Health Canada OGL), Japan PMDA (PMDA PDL 1.0), Australia TGA, Brazil ANVISA,
        and Switzerland Swissmedic. Always enforces commercial-resellable filtering.
        """
        data = self._request_json(
            "GET",
            "/api/v1/hub/regulatory/global-crosswalk",
            params={
                "q": q,
                "jurisdiction": jurisdiction,
                "domain": domain,
                "min_jurisdictions": min_jurisdictions,
                "include_free_who": False,
                "limit": limit,
            },
        )
        return _strip_non_commercial_authorities(data)

    def search_inspections_483(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
        *,
        product_type: str | None = None,
        classification: str | None = None,
        country: str | None = None,
    ) -> dict[str, Any]:
        """Search FDA facility inspections, OAI/VAI/NAI classifications, and Form 483 citations."""
        upstream_limit = min(max(limit * 4, 50), 200) if state else limit
        data = self._request_json(
            "GET",
            "/api/v1/hub/regulatory/inspections-483",
            params={
                "q": q,
                "state": state,
                "product_type": product_type,
                "classification": classification,
                "country": country,
                "limit": upstream_limit,
            },
        )
        return _filter_inspections_by_state(data, state, limit)

    def get_recall_risk(
        self,
        q: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        specialty: str | None = None,
        risk_tier: str | None = None,
    ) -> dict[str, Any]:
        """Fetch ML-scored medical device Class I/II recall risk predictions and MAUDE velocity signals."""
        return self._request_json(
            "GET",
            "/api/v1/hub/regulatory/recall-predictions",
            params={
                "q": q,
                "product_code": product_code,
                "specialty": specialty,
                "risk_tier": risk_tier,
                "limit": limit,
            },
        )

    # ------------------------------------------------------------------
    # Construction Permits, Advisers, ERISA, GovCon, Sanctions, Sunshine
    # ------------------------------------------------------------------

    def search_development_pipeline(
        self,
        q: str | None = None,
        city: str | None = None,
        state: str | None = None,
        min_valuation: float | None = None,
        format: str = "json",
        limit: int = 25,
        offset: int = 0,
        *,
        asset_class: str | None = None,
        stage: str | None = None,
        max_valuation: float | None = None,
        contractor: str | None = None,
        zip5: str | None = None,
        sort: str | None = None,
    ) -> dict[str, Any]:
        """Search 1.77M+ US development pipeline projects and municipal construction leads.

        Pass ``format="geojson"`` to receive an RFC 7946 ``FeatureCollection``.
        """
        fmt = format.lower()
        if fmt not in ("json", "geojson"):
            raise ValueError("format must be 'json' or 'geojson'")

        data = self._request_json(
            "GET",
            "/api/v1/hub/development-pipeline",
            params={
                "q": q,
                "city": city,
                "state": state,
                "min_valuation": min_valuation,
                "max_valuation": max_valuation,
                "asset_class": asset_class,
                "stage": stage,
                "contractor": contractor,
                "zip5": zip5,
                "sort": sort,
                "format": "geojson" if fmt == "geojson" else None,
                "limit": limit,
                "offset": offset,
            },
        )
        return _maybe_convert_pipeline_geojson(data, fmt)

    def search_advisers(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
        *,
        min_aum_m: float | None = None,
        max_aum_m: float | None = None,
        fee_only: bool | None = None,
        custodian: str | None = None,
        fee_model: str | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Screen 46.2K SEC Form ADV Registered Investment Advisers (strictly Tier-A SEC filings)."""
        return self._request_json(
            "GET",
            "/api/v1/hub/advisers/screen",
            params={
                "q": q,
                "state": state,
                "min_aum_m": min_aum_m,
                "max_aum_m": max_aum_m,
                "fee_only": fee_only,
                "custodian": custodian,
                "fee_model": fee_model,
                "include_free_bench": False,
                "limit": limit,
                "offset": offset,
            },
        )

    def search_form_d(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Search SEC Regulation D private placement filings (strictly Tier-A SEC data)."""
        return self._request_json(
            "GET",
            "/api/v1/hub/domains/capital_markets_advisers/search",
            params={
                "sub_source": "sec_form_d_offerings",
                "q": q,
                "state": state,
                "limit": limit,
                "offset": offset,
            },
        )

    def search_erisa_form5500(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        """Query DOL ERISA Form 5500 retirement plans via ``/api/v1/hub/open-sources/dol_form_5500_plans/query``."""
        upstream_limit = min(max(limit * 4, 50), 200) if state else limit
        data = self._request_json(
            "GET",
            "/api/v1/hub/open-sources/dol_form_5500_plans/query",
            params={
                "q": q if q is not None else "",
                "state": state,
                "limit": upstream_limit,
            },
        )
        return _filter_erisa_by_state(data, state, limit)

    def search_govcon_contracts(
        self,
        q: str | None = None,
        agency: str | None = None,
        fiscal_year: int | None = None,
        group_by: str = "recipient",
        limit: int = 25,
        *,
        state: str | None = None,
        naics: str | None = None,
        sbir_phase3_only: bool = False,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Search USAspending federal contract awards and corporate parent rollups."""
        return self._request_json(
            "GET",
            "/api/v1/hub/govcon/contractors",
            params={
                "q": q,
                "agency": agency,
                "fiscal_year": fiscal_year,
                "group_by": group_by,
                "state": state,
                "naics": naics,
                "sbir_phase3_only": sbir_phase3_only,
                "limit": limit,
                "offset": offset,
            },
        )

    def screen_sanctions(
        self,
        q: str | None = None,
        sdn_type: str | None = None,
        limit: int = 25,
        *,
        program: str | None = None,
        include_programs: bool = True,
        include_bis: bool = True,
    ) -> dict[str, Any]:
        """Screen entities against US Treasury OFAC SDN and Commerce BIS Consolidated Screening Lists."""
        ofac = self._request_json(
            "GET",
            "/api/v1/hub/sanctions/ofac-summary",
            params={
                "q": q,
                "sdn_type": sdn_type,
                "program": program,
                "include_programs": include_programs,
                "limit": limit,
            },
        )
        if include_bis and q:
            try:
                bis = self._request_json(
                    "GET",
                    "/api/v1/hub/open-sources/data-trade-gov/query",
                    params={"q": q, "limit": limit},
                )
                ofac["bis_csl_matches"] = bis.get("items", [])
                ofac["bis_csl_returned"] = bis.get("returned", len(ofac["bis_csl_matches"]))
            except MeridianAPIError:
                ofac["bis_csl_matches"] = []
                ofac["bis_csl_returned"] = 0
        return ofac

    def search_sunshine(
        self,
        manufacturer: str | None = None,
        product: str | None = None,
        state: str | None = None,
        year: int | None = None,
        specialty: str | None = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        """Search 105M+ CMS Open Payments (Physician Payments Sunshine Act) records."""
        return self._request_json(
            "GET",
            "/api/v1/sunshine/search",
            params={
                "manufacturer": manufacturer,
                "product": product,
                "state": state,
                "year": year,
                "specialty": specialty,
                "limit": limit,
            },
        )

    # ------------------------------------------------------------------
    # Entity Dossiers
    # ------------------------------------------------------------------

    def get_company_dossier(self, company: str) -> dict[str, Any]:
        """Retrieve a cross-agency MedTech & federal company intelligence dossier."""
        return self._request_json("GET", "/api/v1/companies/dossier", params={"q": company})

    def get_unified_dossier(
        self,
        q: str | None = None,
        *,
        ticker: str | None = None,
        cik: str | None = None,
        crd: int | None = None,
        uei: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve a 17-vertical unified cross-agency entity dossier."""
        return self._request_json(
            "GET",
            "/api/v1/hub/entities/unified-dossier",
            params={"q": q, "ticker": ticker, "cik": cik, "crd": crd, "uei": uei},
        )

    # ------------------------------------------------------------------
    # Enterprise Tier-A Data Samples
    # ------------------------------------------------------------------

    def list_enterprise_samples(self) -> dict[str, Any]:
        """List downloadable Commercial Tier-A enterprise evaluation sample SKUs."""
        try:
            return self._request_json("GET", "/api/v1/enterprise/samples")
        except MeridianAPIError as exc:
            if exc.status_code == 404:
                return _fallback_sample_catalog(self.base_url)
            raise

    def download_enterprise_sample(
        self,
        sku: str,
        dest_path: str | Path,
        *,
        format: str = "csv",
        limit: int = 100,
    ) -> dict[str, Any]:
        """Download a Commercial Tier-A enterprise sample (Parquet SKU or CSV/JSON export) to ``dest_path``."""
        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        dataset = _SKU_ALIAS_MAP.get(sku.strip().lower(), sku.strip())

        try:
            response = self._request_raw(
                "GET",
                f"/api/v1/enterprise/samples/{quote(sku, safe='')}/download",
                headers={"Accept": "*/*"},
            )
        except MeridianAPIError as exc:
            if exc.status_code != 404:
                raise
            response = self._request_raw(
                "GET",
                f"/api/v1/hub/export/{quote(dataset, safe='')}",
                params={"format": format, "limit": limit},
                headers={"Accept": "*/*"},
            )

        data = response.content
        target.write_bytes(data)
        return {
            "sku": sku,
            "dataset": dataset,
            "path": str(target),
            "bytes_written": len(data),
            "content_type": response.headers.get("content-type", "application/octet-stream"),
            "source_url": str(response.request.url),
            "commercial_tier": "commercial_resellable",
            "trust_center_url": TRUST_CENTER_URL,
        }

    # ------------------------------------------------------------------
    # Streamable HTTP MCP Client (POST /mcp)
    # ------------------------------------------------------------------

    def mcp_list_tools(self, profile: str | None = None) -> list[dict[str, Any]]:
        """List available tools from Meridian's Streamable HTTP MCP server (``POST /mcp``)."""
        payload = self._request_json(
            "POST",
            "/mcp",
            params={"profile": profile} if profile else None,
            json_body={
                "jsonrpc": "2.0",
                "id": self._next_rpc_id(),
                "method": "tools/list",
                "params": {},
            },
        )
        result = _unwrap_mcp_response(payload)
        tools = result.get("tools", [])
        return tools if isinstance(tools, list) else []

    def mcp_call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Invoke a Meridian MCP tool via JSON-RPC 2.0 on ``POST /mcp``."""
        payload = self._request_json(
            "POST",
            "/mcp",
            json_body={
                "jsonrpc": "2.0",
                "id": self._next_rpc_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            },
        )
        result = _unwrap_mcp_response(payload)
        return _parse_mcp_tool_result(result)


class AsyncMeridianClient:
    """Asynchronous client for the Meridian by Mountain Wave Universal Public Intelligence API.

    Example:
        >>> import asyncio
        >>> from meridian_data import AsyncMeridianClient
        >>> async def main():
        ...     async with AsyncMeridianClient() as client:
        ...         return await client.search_fda_510k(product_code="QBJ", limit=5)
        >>> asyncio.run(main())
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 2,
        x402_payment: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key if api_key is not None else os.environ.get("MERIDIAN_API_KEY")
        self.x402_payment = x402_payment
        self.max_retries = max(0, int(max_retries))
        self._owns_client = http_client is None
        self._rpc_id = 0
        self._client = http_client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers=_build_headers(self.api_key, self.x402_payment),
            transport=transport,
            follow_redirects=True,
        )

    async def __aenter__(self) -> AsyncMeridianClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def _next_rpc_id(self) -> int:
        self._rpc_id += 1
        return self._rpc_id

    async def _request_raw(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        cleaned = _clean_params(params) if params else None
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await self._client.request(
                    method,
                    path,
                    params=cleaned,
                    json=json_body,
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    await asyncio.sleep(0.4 * (2**attempt))
                    continue
                raise MeridianAPIError(f"HTTP transport error calling {path}: {exc}") from exc

            if response.status_code in (429, 502, 503, 504) and attempt < self.max_retries:
                delay = _parse_retry_after(response)
                if delay is None:
                    delay = 0.5 * (2**attempt)
                await asyncio.sleep(min(delay, 5.0))
                continue

            _raise_for_status(response)
            return response

        raise MeridianAPIError(f"Request to {path} failed after retries: {last_exc}")

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        response = await self._request_raw(
            method, path, params=params, json_body=json_body, headers=headers
        )
        return response.json()

    async def create_sandbox_key(
        self,
        label: str = "Developer Sandbox Key",
        email: str | None = None,
        organization: str | None = None,
    ) -> dict[str, Any]:
        payload = _clean_params({"label": label, "email": email, "organization": organization})
        return await self._request_json("POST", "/api/v1/keys/sandbox", json_body=payload)

    async def x402_tariffs(self) -> dict[str, Any]:
        return await self._request_json("GET", "/.well-known/x402.json")

    async def search_hub(
        self,
        q: str,
        vertical: str | None = None,
        limit: int = 25,
        *,
        state: str | None = None,
        entity: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/hub/search",
            params={"q": q, "domain": vertical, "state": state, "entity": entity, "limit": limit},
        )

    async def search_patents(
        self,
        q: str | None = None,
        assignee: str | None = None,
        cpc: str | None = None,
        med_device_only: bool = False,
        limit: int = 25,
        *,
        date_from: str | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/patents/search",
            params={
                "q": q,
                "assignee": assignee,
                "cpc": cpc,
                "med_device_only": med_device_only,
                "date_from": date_from,
                "limit": limit,
                "offset": offset,
            },
        )

    async def search_fda_510k(
        self,
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        k_number: str | None = None,
        year_from: int | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/fda/510k/search",
            params={
                "q": q,
                "k_number": k_number,
                "applicant": applicant,
                "product_code": product_code,
                "year_from": year_from,
                "limit": limit,
                "offset": offset,
            },
        )

    async def get_predicate_graph(self, k_number: str, *, hops: int = 2) -> dict[str, Any]:
        safe_k = quote(k_number.strip().upper(), safe="")
        return await self._request_json(
            "GET",
            f"/api/v1/fda/510k/{safe_k}/predicate-graph",
            params={"hops": hops},
        )

    async def search_fda_pma(
        self,
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        year_from: int | None = None,
        originals_only: bool = False,
        offset: int = 0,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/fda/pma/search",
            params={
                "q": q,
                "applicant": applicant,
                "product_code": product_code,
                "year_from": year_from,
                "originals_only": originals_only,
                "limit": limit,
                "offset": offset,
            },
        )

    async def search_fda_maude(
        self,
        q: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        manufacturer: str | None = None,
        brand: str | None = None,
        event_type: str | None = None,
        year_from: int | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/fda/maude/search",
            params={
                "q": q,
                "manufacturer": manufacturer,
                "product_code": product_code,
                "brand": brand,
                "event_type": event_type,
                "year_from": year_from,
                "limit": limit,
            },
        )

    async def search_global_regulatory_crosswalk(
        self,
        q: str | None = None,
        jurisdiction: str | None = None,
        domain: str | None = None,
        limit: int = 25,
        *,
        min_jurisdictions: int = 2,
    ) -> dict[str, Any]:
        data = await self._request_json(
            "GET",
            "/api/v1/hub/regulatory/global-crosswalk",
            params={
                "q": q,
                "jurisdiction": jurisdiction,
                "domain": domain,
                "min_jurisdictions": min_jurisdictions,
                "include_free_who": False,
                "limit": limit,
            },
        )
        return _strip_non_commercial_authorities(data)

    async def search_inspections_483(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
        *,
        product_type: str | None = None,
        classification: str | None = None,
        country: str | None = None,
    ) -> dict[str, Any]:
        upstream_limit = min(max(limit * 4, 50), 200) if state else limit
        data = await self._request_json(
            "GET",
            "/api/v1/hub/regulatory/inspections-483",
            params={
                "q": q,
                "state": state,
                "product_type": product_type,
                "classification": classification,
                "country": country,
                "limit": upstream_limit,
            },
        )
        return _filter_inspections_by_state(data, state, limit)

    async def get_recall_risk(
        self,
        q: str | None = None,
        product_code: str | None = None,
        limit: int = 25,
        *,
        specialty: str | None = None,
        risk_tier: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/hub/regulatory/recall-predictions",
            params={
                "q": q,
                "product_code": product_code,
                "specialty": specialty,
                "risk_tier": risk_tier,
                "limit": limit,
            },
        )

    async def search_development_pipeline(
        self,
        q: str | None = None,
        city: str | None = None,
        state: str | None = None,
        min_valuation: float | None = None,
        format: str = "json",
        limit: int = 25,
        offset: int = 0,
        *,
        asset_class: str | None = None,
        stage: str | None = None,
        max_valuation: float | None = None,
        contractor: str | None = None,
        zip5: str | None = None,
        sort: str | None = None,
    ) -> dict[str, Any]:
        fmt = format.lower()
        if fmt not in ("json", "geojson"):
            raise ValueError("format must be 'json' or 'geojson'")

        data = await self._request_json(
            "GET",
            "/api/v1/hub/development-pipeline",
            params={
                "q": q,
                "city": city,
                "state": state,
                "min_valuation": min_valuation,
                "max_valuation": max_valuation,
                "asset_class": asset_class,
                "stage": stage,
                "contractor": contractor,
                "zip5": zip5,
                "sort": sort,
                "format": "geojson" if fmt == "geojson" else None,
                "limit": limit,
                "offset": offset,
            },
        )
        return _maybe_convert_pipeline_geojson(data, fmt)

    async def search_advisers(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
        *,
        min_aum_m: float | None = None,
        max_aum_m: float | None = None,
        fee_only: bool | None = None,
        custodian: str | None = None,
        fee_model: str | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/hub/advisers/screen",
            params={
                "q": q,
                "state": state,
                "min_aum_m": min_aum_m,
                "max_aum_m": max_aum_m,
                "fee_only": fee_only,
                "custodian": custodian,
                "fee_model": fee_model,
                "include_free_bench": False,
                "limit": limit,
                "offset": offset,
            },
        )

    async def search_form_d(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/hub/domains/capital_markets_advisers/search",
            params={
                "sub_source": "sec_form_d_offerings",
                "q": q,
                "state": state,
                "limit": limit,
                "offset": offset,
            },
        )

    async def search_erisa_form5500(
        self,
        q: str | None = None,
        state: str | None = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        upstream_limit = min(max(limit * 4, 50), 200) if state else limit
        data = await self._request_json(
            "GET",
            "/api/v1/hub/open-sources/dol_form_5500_plans/query",
            params={
                "q": q if q is not None else "",
                "state": state,
                "limit": upstream_limit,
            },
        )
        return _filter_erisa_by_state(data, state, limit)

    async def search_govcon_contracts(
        self,
        q: str | None = None,
        agency: str | None = None,
        fiscal_year: int | None = None,
        group_by: str = "recipient",
        limit: int = 25,
        *,
        state: str | None = None,
        naics: str | None = None,
        sbir_phase3_only: bool = False,
        offset: int = 0,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/hub/govcon/contractors",
            params={
                "q": q,
                "agency": agency,
                "fiscal_year": fiscal_year,
                "group_by": group_by,
                "state": state,
                "naics": naics,
                "sbir_phase3_only": sbir_phase3_only,
                "limit": limit,
                "offset": offset,
            },
        )

    async def screen_sanctions(
        self,
        q: str | None = None,
        sdn_type: str | None = None,
        limit: int = 25,
        *,
        program: str | None = None,
        include_programs: bool = True,
        include_bis: bool = True,
    ) -> dict[str, Any]:
        ofac = await self._request_json(
            "GET",
            "/api/v1/hub/sanctions/ofac-summary",
            params={
                "q": q,
                "sdn_type": sdn_type,
                "program": program,
                "include_programs": include_programs,
                "limit": limit,
            },
        )
        if include_bis and q:
            try:
                bis = await self._request_json(
                    "GET",
                    "/api/v1/hub/open-sources/data-trade-gov/query",
                    params={"q": q, "limit": limit},
                )
                ofac["bis_csl_matches"] = bis.get("items", [])
                ofac["bis_csl_returned"] = bis.get("returned", len(ofac["bis_csl_matches"]))
            except MeridianAPIError:
                ofac["bis_csl_matches"] = []
                ofac["bis_csl_returned"] = 0
        return ofac

    async def search_sunshine(
        self,
        manufacturer: str | None = None,
        product: str | None = None,
        state: str | None = None,
        year: int | None = None,
        specialty: str | None = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/sunshine/search",
            params={
                "manufacturer": manufacturer,
                "product": product,
                "state": state,
                "year": year,
                "specialty": specialty,
                "limit": limit,
            },
        )

    async def get_company_dossier(self, company: str) -> dict[str, Any]:
        return await self._request_json("GET", "/api/v1/companies/dossier", params={"q": company})

    async def get_unified_dossier(
        self,
        q: str | None = None,
        *,
        ticker: str | None = None,
        cik: str | None = None,
        crd: int | None = None,
        uei: str | None = None,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/v1/hub/entities/unified-dossier",
            params={"q": q, "ticker": ticker, "cik": cik, "crd": crd, "uei": uei},
        )

    async def list_enterprise_samples(self) -> dict[str, Any]:
        try:
            return await self._request_json("GET", "/api/v1/enterprise/samples")
        except MeridianAPIError as exc:
            if exc.status_code == 404:
                return _fallback_sample_catalog(self.base_url)
            raise

    async def download_enterprise_sample(
        self,
        sku: str,
        dest_path: str | Path,
        *,
        format: str = "csv",
        limit: int = 100,
    ) -> dict[str, Any]:
        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        dataset = _SKU_ALIAS_MAP.get(sku.strip().lower(), sku.strip())

        try:
            response = await self._request_raw(
                "GET",
                f"/api/v1/enterprise/samples/{quote(sku, safe='')}/download",
                headers={"Accept": "*/*"},
            )
        except MeridianAPIError as exc:
            if exc.status_code != 404:
                raise
            response = await self._request_raw(
                "GET",
                f"/api/v1/hub/export/{quote(dataset, safe='')}",
                params={"format": format, "limit": limit},
                headers={"Accept": "*/*"},
            )

        data = response.content
        target.write_bytes(data)
        return {
            "sku": sku,
            "dataset": dataset,
            "path": str(target),
            "bytes_written": len(data),
            "content_type": response.headers.get("content-type", "application/octet-stream"),
            "source_url": str(response.request.url),
            "commercial_tier": "commercial_resellable",
            "trust_center_url": TRUST_CENTER_URL,
        }

    async def mcp_list_tools(self, profile: str | None = None) -> list[dict[str, Any]]:
        payload = await self._request_json(
            "POST",
            "/mcp",
            params={"profile": profile} if profile else None,
            json_body={
                "jsonrpc": "2.0",
                "id": self._next_rpc_id(),
                "method": "tools/list",
                "params": {},
            },
        )
        result = _unwrap_mcp_response(payload)
        tools = result.get("tools", [])
        return tools if isinstance(tools, list) else []

    async def mcp_call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = await self._request_json(
            "POST",
            "/mcp",
            json_body={
                "jsonrpc": "2.0",
                "id": self._next_rpc_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            },
        )
        result = _unwrap_mcp_response(payload)
        return _parse_mcp_tool_result(result)
