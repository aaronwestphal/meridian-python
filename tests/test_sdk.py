"""Unit tests and live smoke tests for the Meridian Data Python SDK."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from meridian_data import (
    AsyncMeridianClient,
    MeridianAPIError,
    MeridianAuthError,
    MeridianClient,
    MeridianPaymentRequiredError,
    MeridianRateLimitError,
    records_to_geojson,
)
from meridian_data.integrations.agentkit import MeridianActionProvider
from meridian_data.integrations.crewai import (
    MeridianGovConTool,
    MeridianPermitsTool,
    MeridianRegulatoryTool,
    MeridianSearchTool,
)
from meridian_data.integrations.langchain import (
    MERIDIAN_LANGCHAIN_TOOL_NAMES,
    get_meridian_langchain_tools,
)
from meridian_data.integrations.llamaindex import MeridianToolSpec
from meridian_data.integrations.openai_agents import (
    dispatch_openai_tool,
    get_meridian_openai_tools,
)


# ---------------------------------------------------------------------------
# Unit tests (mocked HTTP transport — deterministic, offline)
# ---------------------------------------------------------------------------


def _mock_client(handler) -> MeridianClient:
    return MeridianClient(
        api_key="mrd_test_key",
        max_retries=1,
        transport=httpx.MockTransport(handler),
    )


def test_create_sandbox_key_and_auth_header():
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path
        seen["api_key"] = request.headers.get("X-API-Key")
        seen["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"api_key": "mrd_sandbox_123", "quota_monthly": 500})

    with _mock_client(handler) as client:
        res = client.create_sandbox_key(
            label="SDK Unit Test",
            email="dev@example.com",
            organization="Example Bio",
        )
    assert res["quota_monthly"] == 500
    assert seen["method"] == "POST"
    assert seen["path"] == "/api/v1/keys/sandbox"
    assert seen["api_key"] == "mrd_test_key"
    assert seen["body"]["organization"] == "Example Bio"


def test_tier_a_safeguards_enforced_on_crosswalk_and_advisers():
    calls: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        if request.url.path == "/api/v1/hub/regulatory/global-crosswalk":
            return httpx.Response(
                200,
                json={
                    "commercial_tier": "commercial_resellable",
                    "resale_permitted": True,
                    "authorities_summary": [
                        {
                            "authority_id": "uk_mhra",
                            "commercial_tier": "commercial_resellable",
                            "resale_permitted": 1,
                        },
                        {
                            "authority_id": "restricted_public_tier",
                            "commercial_tier": "free_public_only",
                            "resale_permitted": 0,
                        },
                    ],
                },
            )
        if request.url.path == "/api/v1/hub/advisers/screen":
            return httpx.Response(200, json={"commercial_tier": "commercial_resellable", "items": []})
        return httpx.Response(404)

    with _mock_client(handler) as client:
        cw = client.search_global_regulatory_crosswalk(q="Edwards Lifesciences", limit=5)
        adv = client.search_advisers(state="NY", limit=5)

    assert len(cw["authorities_summary"]) == 1
    assert cw["authorities_summary"][0]["authority_id"] == "uk_mhra"
    assert "include_free_who=false" in str(calls[0]).lower()
    assert "include_free_bench=false" in str(calls[1]).lower()
    assert adv["commercial_tier"] == "commercial_resellable"


def test_error_mapping_and_retry():
    attempts = {"429": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth":
            return httpx.Response(401, json={"detail": "Invalid API key"})
        if request.url.path == "/pay":
            return httpx.Response(402, json={"detail": "x402 required", "amount": "5000"})
        if request.url.path == "/rate":
            attempts["429"] += 1
            return httpx.Response(429, headers={"Retry-After": "0.01"}, json={"detail": "Slow down"})
        return httpx.Response(500, json={"detail": "Server error"})

    with _mock_client(handler) as client:
        with pytest.raises(MeridianAuthError):
            client._request_json("GET", "/auth")
        with pytest.raises(MeridianPaymentRequiredError) as exc_info:
            client._request_json("GET", "/pay")
        assert exc_info.value.x402_requirements["amount"] == "5000"
        with pytest.raises(MeridianRateLimitError):
            client._request_json("GET", "/rate")
        assert attempts["429"] == 2
        with pytest.raises(MeridianAPIError):
            client._request_json("GET", "/boom")


def test_records_to_geojson_conversion():
    fc = records_to_geojson(
        [
            {"project_uid": "p1", "city": "Austin", "latitude": 30.2672, "longitude": -97.7431},
            {"project_uid": "p2", "city": "Austin", "latitude": None, "longitude": None},
        ],
        metadata={"total_matching": 2},
    )
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 2
    assert fc["features"][0]["geometry"] == {"type": "Point", "coordinates": [-97.7431, 30.2672]}
    assert fc["features"][1]["geometry"] is None
    assert fc["metadata"]["geocoded_count"] == 1
    assert "meridian.mountainwave.ai/trust" in fc["metadata"]["trust_center"]


def test_enterprise_sample_fallback_and_download(tmp_path: Path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/api/v1/enterprise/samples"):
            return httpx.Response(404, json={"detail": "Not found"})
        if request.url.path == "/api/v1/hub/export/development_pipeline":
            return httpx.Response(
                200,
                content=b"project_uid,city,state\ndev_1,Austin,TX\n",
                headers={"content-type": "text/csv; charset=utf-8"},
            )
        return httpx.Response(404)

    with _mock_client(handler) as client:
        catalog = client.list_enterprise_samples()
        assert catalog["commercial_tier"] == "commercial_resellable"
        assert catalog["count"] >= 5

        out_file = tmp_path / "permits.csv"
        dl = client.download_enterprise_sample("construction-permits", out_file, limit=10)
        assert dl["dataset"] == "development_pipeline"
        assert dl["bytes_written"] > 0
        assert out_file.exists()
        assert "Austin" in out_file.read_text()


def test_integrations_with_mocked_client():
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/v1/hub/search":
            return httpx.Response(200, json={"total_matching": 1, "items": [{"title": "Dexcom"}]})
        if path == "/api/v1/fda/510k/search":
            return httpx.Response(200, json={"returned": 1, "items": [{"k_number_display": "K253370"}]})
        if path == "/api/v1/hub/development-pipeline":
            return httpx.Response(200, json={"total_matching": 1, "items": [{"project_uid": "dev_1", "city": "Austin"}]})
        if path == "/api/v1/hub/govcon/contractors":
            return httpx.Response(200, json={"total_matching": 1, "items": [{"recipient_name": "Lockheed Martin"}]})
        if path == "/.well-known/x402.json":
            return httpx.Response(200, json={"x402Version": 2, "status": "active", "tariffs": []})
        return httpx.Response(200, json={"ok": True})

    with _mock_client(handler) as client:
        # CrewAI tools
        assert "Dexcom" in MeridianSearchTool(client=client)._run(q="Dexcom")
        assert "K253370" in MeridianRegulatoryTool(client=client)._run(action="510k", product_code="QBJ")
        assert "FeatureCollection" in MeridianPermitsTool(client=client)._run(city="Austin", format="geojson")
        assert "Lockheed Martin" in MeridianGovConTool(client=client)._run(q="Lockheed Martin")

        # LlamaIndex ToolSpec
        spec = MeridianToolSpec(client=client)
        assert "search_fda_510k" in spec.spec_functions
        assert "K253370" in spec.search_fda_510k(product_code="QBJ")

        # OpenAI Agents / Function Calling
        toolkit = get_meridian_openai_tools(client=client)
        assert len(toolkit.schemas) >= 12
        out = dispatch_openai_tool(client, "meridian_search_fda_510k", '{"product_code": "QBJ"}')
        assert "K253370" in out

        # Coinbase AgentKit ActionProvider
        provider = MeridianActionProvider(client=client)
        assert provider.supports_network("eip155:8453")
        assert len(provider.get_actions()) >= 6
        x402_out = json.loads(provider.execute_action("meridian_x402_tariffs"))
        assert x402_out["status"] == "active"

        # LangChain tool definitions & lazy import behavior
        assert "meridian_search_fda_510k" in MERIDIAN_LANGCHAIN_TOOL_NAMES
        try:
            lc_tools = get_meridian_langchain_tools(client=client)
            assert len(lc_tools) == len(MERIDIAN_LANGCHAIN_TOOL_NAMES)
        except ImportError as exc:
            assert "meridian-data[langchain]" in str(exc)


# ---------------------------------------------------------------------------
# Live smoke tests against https://meridian.mountainwave.ai
# ---------------------------------------------------------------------------


def test_live_core_verticals_sync(tmp_path: Path):
    with MeridianClient(timeout=30.0) as client:
        hub = client.search_hub("Edwards Lifesciences", limit=2)
        assert hub["returned"] >= 1

        patents = client.search_patents(assignee="Intuitive Surgical", med_device_only=True, limit=2)
        assert len(patents["items"]) >= 1

        k510 = client.search_fda_510k(product_code="QBJ", limit=2)
        assert len(k510["items"]) >= 1

        graph = client.get_predicate_graph("K253370", hops=2)
        assert graph["node_count"] >= 1

        pma = client.search_fda_pma(applicant="Edwards Lifesciences", limit=2)
        assert len(pma["items"]) >= 1

        maude = client.search_fda_maude(product_code="QBJ", limit=2)
        assert len(maude["items"]) >= 1

        cw = client.search_global_regulatory_crosswalk(q="Edwards Lifesciences", limit=3)
        assert cw["commercial_tier"] == "commercial_resellable"
        assert all(a["resale_permitted"] for a in cw.get("authorities_summary", []))

        insp = client.search_inspections_483(q="California", state="CA", limit=3)
        assert insp["commercial_tier"] == "commercial_resellable"
        assert all(i.get("state") == "CA" for i in insp.get("inspections", []))

        risk = client.get_recall_risk(product_code="QBJ", limit=3)
        assert risk["commercial_tier"] == "commercial_resellable"

        dev_geo = client.search_development_pipeline(city="Austin", state="TX", format="geojson", limit=3)
        assert dev_geo["type"] == "FeatureCollection"
        assert len(dev_geo["features"]) >= 1

        adv = client.search_advisers(state="NY", limit=2)
        assert adv["commercial_tier"] == "commercial_resellable"
        assert len(adv["items"]) >= 1

        erisa = client.search_erisa_form5500(q="401k", state="TX", limit=3)
        assert erisa["commercial_tier"] == "commercial_resellable"
        assert all(r.get("state") == "TX" for r in erisa.get("items", []))

        govcon = client.search_govcon_contracts(q="Lockheed Martin", group_by="parent", limit=2)
        assert len(govcon["items"]) >= 1

        ofac = client.screen_sanctions(q="bank", limit=2)
        assert ofac["commercial_tier"] == "commercial_resellable"
        assert "entities" in ofac

        comp = client.get_company_dossier("Dexcom")
        assert comp["query"] == "Dexcom"

        unified = client.get_unified_dossier(q="Honeywell")
        assert unified["domains_matched_count"] >= 1

        samples = client.list_enterprise_samples()
        skus = samples.get("skus") or samples.get("samples") or []
        assert len(skus) >= 5
        first_sku = skus[0]["sku"]
        sample_file = tmp_path / f"{first_sku}.parquet"
        dl = client.download_enterprise_sample(first_sku, sample_file)
        assert dl["bytes_written"] > 1000
        assert sample_file.read_bytes()[:4] == b"PAR1"

        mcp_core = client.mcp_list_tools(profile="core")
        assert len(mcp_core) >= 10
        mcp_call = client.mcp_call_tool("search_fda_510k", {"product_code": "QBJ", "limit": 2})
        assert "parsed" in mcp_call

        tariffs = client.x402_tariffs()
        assert tariffs["status"] == "active"
        assert len(tariffs.get("tariffs", [])) >= 1


def test_live_async_client():
    async def _run() -> None:
        async with AsyncMeridianClient(timeout=30.0) as client:
            k510, tariffs, mcp_tools = await asyncio.gather(
                client.search_fda_510k(product_code="QBJ", limit=2),
                client.x402_tariffs(),
                client.mcp_list_tools(profile="core"),
            )
            assert len(k510["items"]) >= 1
            assert tariffs["status"] == "active"
            assert len(mcp_tools) >= 10

    asyncio.run(_run())
