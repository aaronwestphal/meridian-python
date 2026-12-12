"""OpenAI Agents SDK & Chat/Responses function-calling tools for Meridian by Mountain Wave.

Works out of the box with zero extra dependencies for standard OpenAI JSON tool calling
(``get_meridian_openai_tools`` + ``dispatch_openai_tool``), and optionally wraps tools
with ``openai-agents`` (``pip install "meridian-data[openai-agents]"``).
"""

from __future__ import annotations

import json
from typing import Any, Callable

from ..client import MeridianClient

OPENAI_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "meridian_search_hub",
            "description": "Search across Meridian's 17 Tier-A public-domain intelligence verticals.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string", "description": "Search query (e.g., 'Edwards Lifesciences')."},
                    "vertical": {"type": "string", "description": "Optional vertical ID."},
                    "limit": {"type": "integer", "default": 10},
                },
                "required": ["q"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_fda_510k",
            "description": "Search FDA 510(k) medical device premarket clearances.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "applicant": {"type": "string", "description": "Applicant (e.g., 'Dexcom')."},
                    "product_code": {"type": "string", "description": "3-letter FDA product code (e.g., 'QBJ')."},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_get_predicate_graph",
            "description": "Trace FDA 510(k) predicate lineage for a clearance number (e.g., 'K253370').",
            "parameters": {
                "type": "object",
                "properties": {
                    "k_number": {"type": "string", "description": "FDA 510(k) number."},
                    "hops": {"type": "integer", "default": 2},
                },
                "required": ["k_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_fda_pma",
            "description": "Search FDA Premarket Approval (PMA) Class III filings.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "applicant": {"type": "string"},
                    "product_code": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_fda_maude",
            "description": "Search FDA MAUDE medical device adverse event reports.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "product_code": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_global_regulatory_crosswalk",
            "description": "Query Meridian's Tier-A 8-authority global regulatory crosswalk (FDA, EU, UK MHRA, Health Canada, PMDA, TGA, ANVISA, Swissmedic).",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "jurisdiction": {"type": "string"},
                    "domain": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_inspections_483",
            "description": "Search FDA facility inspections and Form 483 citations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "state": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_get_recall_risk",
            "description": "Retrieve ML-calibrated Class I/II medical device recall risk predictions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "product_code": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_patents",
            "description": "Search 14.5M+ USPTO patents and applications.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "assignee": {"type": "string"},
                    "cpc": {"type": "string"},
                    "med_device_only": {"type": "boolean", "default": False},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_development_pipeline",
            "description": "Search US construction permits and 1.77M+ national development pipeline leads (supports format='geojson').",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "city": {"type": "string", "description": "City name (e.g., 'Austin', 'NYC')."},
                    "state": {"type": "string", "description": "Two-letter state code (e.g., 'TX', 'NY')."},
                    "min_valuation": {"type": "number"},
                    "format": {"type": "string", "enum": ["json", "geojson"], "default": "json"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_advisers",
            "description": "Screen 46.2K SEC Form ADV Registered Investment Advisers (Tier-A SEC only).",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "state": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_erisa_form5500",
            "description": "Search 6.85M DOL ERISA Form 5500 corporate retirement plans.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "state": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_search_govcon_contracts",
            "description": "Search 238M+ USAspending federal contracts and corporate parent rollups.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "agency": {"type": "string"},
                    "fiscal_year": {"type": "integer"},
                    "group_by": {"type": "string", "enum": ["recipient", "parent"], "default": "recipient"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_screen_sanctions",
            "description": "Screen entities against OFAC SDN and Commerce BIS Consolidated Screening Lists.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "sdn_type": {"type": "string"},
                    "limit": {"type": "integer", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_get_company_dossier",
            "description": "Retrieve a cross-agency MedTech & federal company intelligence dossier.",
            "parameters": {
                "type": "object",
                "properties": {
                    "company": {"type": "string", "description": "Company name (e.g., 'Dexcom')."},
                },
                "required": ["company"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "meridian_get_unified_dossier",
            "description": "Retrieve a 17-vertical unified cross-agency corporate dossier.",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string", "description": "Entity name (e.g., 'Honeywell')."},
                },
                "required": ["q"],
            },
        },
    },
]


def _build_handlers(client: MeridianClient) -> dict[str, Callable[..., Any]]:
    return {
        "meridian_search_hub": client.search_hub,
        "meridian_search_fda_510k": client.search_fda_510k,
        "meridian_get_predicate_graph": client.get_predicate_graph,
        "meridian_search_fda_pma": client.search_fda_pma,
        "meridian_search_fda_maude": client.search_fda_maude,
        "meridian_global_regulatory_crosswalk": client.search_global_regulatory_crosswalk,
        "meridian_search_inspections_483": client.search_inspections_483,
        "meridian_get_recall_risk": client.get_recall_risk,
        "meridian_search_patents": client.search_patents,
        "meridian_search_development_pipeline": client.search_development_pipeline,
        "meridian_search_advisers": client.search_advisers,
        "meridian_search_erisa_form5500": client.search_erisa_form5500,
        "meridian_search_govcon_contracts": client.search_govcon_contracts,
        "meridian_screen_sanctions": client.screen_sanctions,
        "meridian_get_company_dossier": client.get_company_dossier,
        "meridian_get_unified_dossier": client.get_unified_dossier,
    }


def dispatch_openai_tool(
    client: MeridianClient,
    name: str,
    arguments: str | dict[str, Any] | None = None,
) -> str:
    """Execute a Meridian OpenAI tool call by name and return a JSON string result."""
    handlers = _build_handlers(client)
    if name not in handlers:
        raise KeyError(f"Unknown Meridian OpenAI tool: {name!r}")

    if isinstance(arguments, str):
        parsed_args = json.loads(arguments) if arguments.strip() else {}
    elif isinstance(arguments, dict):
        parsed_args = arguments
    else:
        parsed_args = {}

    result = handlers[name](**parsed_args)
    return json.dumps(result, ensure_ascii=False, default=str)


class MeridianOpenAIToolkit:
    """Bundles OpenAI tool JSON schemas and a bound dispatcher for a ``MeridianClient``."""

    def __init__(self, client: MeridianClient | None = None) -> None:
        self.client = client or MeridianClient()
        self.tools: list[dict[str, Any]] = [dict(s) for s in OPENAI_TOOL_SCHEMAS]

    @property
    def schemas(self) -> list[dict[str, Any]]:
        return self.tools

    def dispatch(self, name: str, arguments: str | dict[str, Any] | None = None) -> str:
        return dispatch_openai_tool(self.client, name, arguments)

    def as_agents_sdk_tools(self) -> list[Any]:
        return get_meridian_agents_sdk_tools(self.client)


def get_meridian_openai_tools(client: MeridianClient | None = None) -> MeridianOpenAIToolkit:
    """Return a ``MeridianOpenAIToolkit`` providing JSON tool schemas and a bound dispatcher.

    Access ``toolkit.tools`` (or ``toolkit.schemas``) for OpenAI Chat/Responses API
    ``tools=...`` arguments, ``toolkit.dispatch(name, arguments)`` to execute calls,
    or ``toolkit.as_agents_sdk_tools()`` for OpenAI Agents SDK ``@function_tool`` wrappers.
    """
    return MeridianOpenAIToolkit(client=client)


def get_meridian_agents_sdk_tools(client: MeridianClient | None = None) -> list[Any]:
    """Build native OpenAI Agents SDK ``FunctionTool`` objects via lazy ``agents`` import."""
    try:
        from agents import function_tool
    except ImportError as exc:
        raise ImportError(
            'OpenAI Agents SDK wrappers require openai-agents. '
            'Install with: pip install "meridian-data[openai-agents]"'
        ) from exc

    meridian = client or MeridianClient()

    @function_tool
    def meridian_search_hub(q: str, vertical: str | None = None, limit: int = 10) -> str:
        """Search across Meridian's 17 Tier-A public-domain intelligence verticals."""
        return json.dumps(meridian.search_hub(q=q, vertical=vertical, limit=limit), default=str)

    @function_tool
    def meridian_search_fda_510k(
        q: str | None = None,
        applicant: str | None = None,
        product_code: str | None = None,
        limit: int = 10,
    ) -> str:
        """Search FDA 510(k) medical device premarket clearances."""
        return json.dumps(
            meridian.search_fda_510k(
                q=q, applicant=applicant, product_code=product_code, limit=limit
            ),
            default=str,
        )

    @function_tool
    def meridian_get_predicate_graph(k_number: str, hops: int = 2) -> str:
        """Retrieve FDA 510(k) predicate device lineage for a K-number such as K253370."""
        return json.dumps(meridian.get_predicate_graph(k_number=k_number, hops=hops), default=str)

    @function_tool
    def meridian_search_development_pipeline(
        q: str | None = None,
        city: str | None = None,
        state: str | None = None,
        min_valuation: float | None = None,
        format: str = "json",
        limit: int = 10,
    ) -> str:
        """Search US construction permits and 1.77M+ national development pipeline leads."""
        return json.dumps(
            meridian.search_development_pipeline(
                q=q,
                city=city,
                state=state,
                min_valuation=min_valuation,
                format=format,
                limit=limit,
            ),
            default=str,
        )

    @function_tool
    def meridian_search_govcon_contracts(
        q: str | None = None,
        agency: str | None = None,
        fiscal_year: int | None = None,
        group_by: str = "recipient",
        limit: int = 10,
    ) -> str:
        """Search USAspending federal contracts and corporate parent rollups."""
        return json.dumps(
            meridian.search_govcon_contracts(
                q=q, agency=agency, fiscal_year=fiscal_year, group_by=group_by, limit=limit
            ),
            default=str,
        )

    @function_tool
    def meridian_screen_sanctions(
        q: str | None = None, sdn_type: str | None = None, limit: int = 10
    ) -> str:
        """Screen entities against OFAC SDN and Commerce BIS Consolidated Screening Lists."""
        return json.dumps(
            meridian.screen_sanctions(q=q, sdn_type=sdn_type, limit=limit), default=str
        )

    @function_tool
    def meridian_get_unified_dossier(q: str) -> str:
        """Retrieve a 17-vertical unified cross-agency corporate dossier."""
        return json.dumps(meridian.get_unified_dossier(q=q), default=str)

    return [
        meridian_search_hub,
        meridian_search_fda_510k,
        meridian_get_predicate_graph,
        meridian_search_development_pipeline,
        meridian_search_govcon_contracts,
        meridian_screen_sanctions,
        meridian_get_unified_dossier,
    ]
