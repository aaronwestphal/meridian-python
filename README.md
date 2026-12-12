# meridian-data — Official Python SDK & AI Agent Connectors

[![PyPI](https://img.shields.io/badge/pypi-meridian--data-0f766e)](https://pypi.org/project/meridian-data/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-2563eb)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-16a34a)](LICENSE)
[![MCP Server](https://img.shields.io/badge/MCP-120%20Tools-7c3aed)](https://meridian.mountainwave.ai/mcp)
[![Trust Center](https://img.shields.io/badge/provenance-Tier--A%20Public%20Domain-0284c7)](https://meridian.mountainwave.ai/trust)

Official lightweight Python SDK (`httpx`-only core) and AI agent framework connectors for **[Meridian by Mountain Wave](https://meridian.mountainwave.ai)** — the Universal Public Intelligence API unifying **574.8M+ Tier-A public-domain & open-government records** across 17 connected verticals.

## Installation

```bash
pip install meridian-data
```

Install optional AI agent framework connectors only when needed:

```bash
pip install "meridian-data[langchain]"       # LangChain StructuredTool adapters
pip install "meridian-data[crewai]"          # CrewAI BaseTool adapters
pip install "meridian-data[llamaindex]"      # LlamaIndex BaseToolSpec
pip install "meridian-data[openai-agents]"   # OpenAI Agents SDK + JSON schemas
pip install "meridian-data[agentkit]"        # Coinbase AgentKit + x402 Base USDC
```

## Quickstart

```python
from meridian_data import MeridianClient

with MeridianClient() as client:
    # Provision an instant Free Sandbox API Key (500 calls/mo, no credit card)
    # key_info = client.create_sandbox_key(label="My App", organization="Acme Labs")

    # Search FDA 510(k) clearances & trace predicate lineage
    clearances = client.search_fda_510k(product_code="QBJ", limit=5)
    graph = client.get_predicate_graph("K253370", hops=2)

    # Fetch US construction permits & development pipeline as RFC 7946 GeoJSON
    geojson = client.search_development_pipeline(
        city="Austin",
        state="TX",
        min_valuation=1_000_000,
        format="geojson",
        limit=25,
    )

    # Screen USAspending federal contracts & OFAC/BIS sanctions
    contracts = client.search_govcon_contracts(q="Lockheed Martin", group_by="parent", limit=5)
    kyb = client.screen_sanctions(q="Honeywell", limit=5)

    # Retrieve a 17-vertical unified corporate dossier
    dossier = client.get_unified_dossier(q="Edwards Lifesciences")
```

Async support is built in via `AsyncMeridianClient`:

```python
import asyncio
from meridian_data import AsyncMeridianClient

async def main():
    async with AsyncMeridianClient() as client:
        patents = await client.search_patents(assignee="Intuitive Surgical", med_device_only=True, limit=5)
        print(len(patents["items"]))

asyncio.run(main())
```

## Supported Commercial Tier-A Verticals & Methods

| Domain | Client Method(s) | Live Endpoint |
| --- | --- | --- |
| **Universal Hub** | `search_hub(q, vertical, limit)` | `GET /api/v1/hub/search` |
| **USPTO Patents (14.5M+)** | `search_patents(q, assignee, cpc, med_device_only, limit)` | `GET /api/v1/patents/search` |
| **FDA 510(k) & Predicate Graph** | `search_fda_510k(...)`, `get_predicate_graph(k_number)` | `GET /api/v1/fda/510k/*` |
| **FDA PMA & MAUDE** | `search_fda_pma(...)`, `search_fda_maude(...)` | `GET /api/v1/fda/pma/search`, `/maude/search` |
| **8-Authority Global Crosswalk** | `search_global_regulatory_crosswalk(q, jurisdiction, domain, limit)` | `GET /api/v1/hub/regulatory/global-crosswalk` |
| **FDA Inspections & Form 483s** | `search_inspections_483(q, state, limit)` | `GET /api/v1/hub/regulatory/inspections-483` |
| **ML Recall Risk Predictions** | `get_recall_risk(q, product_code, limit)` | `GET /api/v1/hub/regulatory/recall-predictions` |
| **Construction Permits & Dev Pipeline** | `search_development_pipeline(..., format="json" \| "geojson")` | `GET /api/v1/hub/development-pipeline` |
| **SEC Form ADV RIAs & Form D** | `search_advisers(q, state, limit)`, `search_form_d(...)` | `GET /api/v1/hub/advisers/screen` |
| **DOL ERISA Form 5500 (6.85M)** | `search_erisa_form5500(q, state, limit)` | `GET /api/v1/hub/open-sources/dol_form_5500_plans/query` |
| **USAspending GovCon (238M+)** | `search_govcon_contracts(q, agency, fiscal_year, group_by, limit)` | `GET /api/v1/hub/govcon/contractors` |
| **OFAC SDN & BIS Sanctions KYB** | `screen_sanctions(q, sdn_type, limit)` | `GET /api/v1/hub/sanctions/ofac-summary` |
| **CMS Open Payments (Sunshine)** | `search_sunshine(manufacturer, product, state, year, limit)` | `GET /api/v1/sunshine/search` |
| **Entity & Company Dossiers** | `get_company_dossier(company)`, `get_unified_dossier(q)` | `GET /api/v1/companies/dossier`, `/entities/unified-dossier` |
| **Enterprise Tier-A Samples** | `list_enterprise_samples()`, `download_enterprise_sample(sku, dest_path)` | `GET /api/v1/enterprise/samples` (Parquet ZSTD) |
| **Streamable HTTP MCP (120 Tools)** | `mcp_list_tools(profile)`, `mcp_call_tool(name, arguments)` | `POST /mcp` |
| **x402 Base Mainnet USDC** | `x402_tariffs()` | `GET /.well-known/x402.json` |

## Streamable HTTP MCP Server

Connect Claude Desktop, Cursor, Windsurf, or any MCP-compatible agent directly to Meridian's hosted Streamable HTTP MCP endpoint:

```text
https://meridian.mountainwave.ai/mcp
```

Or invoke tools programmatically from Python:

```python
from meridian_data import MeridianClient

with MeridianClient() as client:
    tools = client.mcp_list_tools(profile="core")
    res = client.mcp_call_tool("search_fda_510k", {"product_code": "QBJ", "limit": 3})
```

## AI Agent Framework Integrations

### LangChain
```python
from meridian_data import MeridianClient
from meridian_data.integrations.langchain import get_meridian_langchain_tools

tools = get_meridian_langchain_tools(MeridianClient())
```

### CrewAI
```python
from meridian_data.integrations.crewai import (
    MeridianSearchTool,
    MeridianRegulatoryTool,
    MeridianPermitsTool,
    MeridianGovConTool,
)
```

### LlamaIndex
```python
from meridian_data.integrations.llamaindex import MeridianToolSpec

spec = MeridianToolSpec()
tools = spec.to_tool_list()
```

### OpenAI Agents SDK & Function Calling
```python
from meridian_data import MeridianClient
from meridian_data.integrations.openai_agents import get_meridian_openai_tools

toolkit = get_meridian_openai_tools(MeridianClient())
schemas = toolkit.schemas  # Pass to OpenAI chat.completions / responses tools=...
result_json = toolkit.dispatch("meridian_search_fda_510k", {"product_code": "QBJ", "limit": 3})
```

### Coinbase AgentKit & x402 Base USDC
```python
from meridian_data.integrations.agentkit import MeridianActionProvider

provider = MeridianActionProvider()
tariffs_json = provider.execute_action("meridian_x402_tariffs")
```

## Pricing

| Tier | Rate / Quota | Price |
| --- | --- | --- |
| **Sandbox** | 500 calls/month, instant key via `POST /api/v1/keys/sandbox` | **Free ($0)** |
| **Pro** | High-volume commercial API & MCP access | **$249/mo** |
| **Team** | Multi-seat organization access & bulk exports | **$899/mo** |
| **x402 Pay-Per-Call** | Autonomous agent micropayments on Base Mainnet (`eip155:8453`) | **Base USDC** (`/.well-known/x402.json`) |

## Legal Provenance & Tier-A Compliance

All SDK methods exclusively access **Commercial Tier-A** public-domain and open-government sources, including U.S. Federal Works (`17 U.S.C. § 105`), CC0 1.0, CC BY 4.0, UK Open Government Licence v3.0 (MHRA), Health Canada Open Government Licence (MDALL), Japan PMDA Public Data License 1.0 (PDL 1.0), and U.S. State/Municipal Open Data Portals.

Full source provenance, license matrices, and compliance documentation: **[https://meridian.mountainwave.ai/trust](https://meridian.mountainwave.ai/trust)**

## License

MIT License — see [LICENSE](LICENSE).
