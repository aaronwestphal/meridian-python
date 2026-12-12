"""Coinbase AgentKit compatible ActionProvider for Meridian x402 & REST public-records queries.

Supports Base Mainnet USDC (eip155:8453) x402 tariff discovery and REST Tier-A
public-records execution with lazy ``coinbase_agentkit`` integration so zero hard
dependency is required. Install with: ``pip install "meridian-data[agentkit]"``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from ..client import DEFAULT_BASE_URL, TRUST_CENTER_URL, MeridianClient


@dataclass(frozen=True)
class MeridianActionSpec:
    """Portable Coinbase AgentKit-compatible action definition."""

    name: str
    description: str
    parameters: dict[str, Any]
    x402_supported: bool = True


class MeridianActionProvider:
    """Coinbase AgentKit-compatible ActionProvider for Meridian x402 & Tier-A REST APIs.

    Works standalone for autonomous wallet agents and adapts cleanly into
    ``coinbase_agentkit.Action`` objects when ``coinbase-agentkit`` is installed.
    """

    name: str = "meridian_public_intelligence"
    supported_networks: tuple[str, ...] = ("base-mainnet", "eip155:8453")
    trust_center_url: str = TRUST_CENTER_URL

    def __init__(
        self,
        client: MeridianClient | None = None,
        *,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        x402_payment: str | None = None,
    ) -> None:
        self.client = client or MeridianClient(
            api_key=api_key,
            base_url=base_url,
            x402_payment=x402_payment,
        )
        self._specs: list[MeridianActionSpec] = [
            MeridianActionSpec(
                name="meridian_x402_tariffs",
                description="Fetch live x402 v2 Base Mainnet USDC pay-per-call pricing tariffs and payee address.",
                parameters={"type": "object", "properties": {}},
                x402_supported=True,
            ),
            MeridianActionSpec(
                name="meridian_search_hub",
                description="Query Meridian's 17 Tier-A public-domain intelligence verticals.",
                parameters={
                    "type": "object",
                    "properties": {
                        "q": {"type": "string"},
                        "vertical": {"type": "string"},
                        "limit": {"type": "integer", "default": 10},
                    },
                    "required": ["q"],
                },
                x402_supported=True,
            ),
            MeridianActionSpec(
                name="meridian_search_fda_510k",
                description="Query FDA 510(k) medical device clearances by keyword, applicant, or product code.",
                parameters={
                    "type": "object",
                    "properties": {
                        "q": {"type": "string"},
                        "applicant": {"type": "string"},
                        "product_code": {"type": "string"},
                        "limit": {"type": "integer", "default": 10},
                    },
                },
                x402_supported=True,
            ),
            MeridianActionSpec(
                name="meridian_search_development_pipeline",
                description="Query US construction permits and 1.77M+ development pipeline projects (JSON or GeoJSON).",
                parameters={
                    "type": "object",
                    "properties": {
                        "q": {"type": "string"},
                        "city": {"type": "string"},
                        "state": {"type": "string"},
                        "min_valuation": {"type": "number"},
                        "format": {"type": "string", "enum": ["json", "geojson"], "default": "json"},
                        "limit": {"type": "integer", "default": 10},
                    },
                },
                x402_supported=True,
            ),
            MeridianActionSpec(
                name="meridian_search_govcon_contracts",
                description="Query USAspending federal contracts and parent rollups.",
                parameters={
                    "type": "object",
                    "properties": {
                        "q": {"type": "string"},
                        "agency": {"type": "string"},
                        "fiscal_year": {"type": "integer"},
                        "group_by": {"type": "string", "default": "recipient"},
                        "limit": {"type": "integer", "default": 10},
                    },
                },
                x402_supported=True,
            ),
            MeridianActionSpec(
                name="meridian_screen_sanctions",
                description="Screen counterparties against OFAC SDN and Commerce BIS Consolidated Screening Lists.",
                parameters={
                    "type": "object",
                    "properties": {
                        "q": {"type": "string"},
                        "sdn_type": {"type": "string"},
                        "limit": {"type": "integer", "default": 10},
                    },
                },
                x402_supported=True,
            ),
            MeridianActionSpec(
                name="meridian_get_unified_dossier",
                description="Retrieve a 17-vertical cross-agency corporate entity dossier.",
                parameters={
                    "type": "object",
                    "properties": {"q": {"type": "string"}},
                    "required": ["q"],
                },
                x402_supported=True,
            ),
        ]

    def supports_network(self, network: Any) -> bool:
        """Return True for Base Mainnet (eip155:8453) or chain-agnostic REST queries."""
        if network is None:
            return True
        network_id = getattr(network, "network_id", None) or str(network)
        return network_id.lower() in {"base-mainnet", "base", "eip155:8453", "8453"}

    def action_specs(self) -> list[MeridianActionSpec]:
        return list(self._specs)

    def _dispatch_map(self) -> dict[str, Callable[..., Any]]:
        return {
            "meridian_x402_tariffs": lambda **_: self.client.x402_tariffs(),
            "meridian_search_hub": self.client.search_hub,
            "meridian_search_fda_510k": self.client.search_fda_510k,
            "meridian_search_development_pipeline": self.client.search_development_pipeline,
            "meridian_search_govcon_contracts": self.client.search_govcon_contracts,
            "meridian_screen_sanctions": self.client.screen_sanctions,
            "meridian_get_unified_dossier": self.client.get_unified_dossier,
        }

    def execute_action(self, action_name: str, args: dict[str, Any] | None = None) -> str:
        """Execute a named Meridian action and return a JSON string response."""
        handlers = self._dispatch_map()
        if action_name not in handlers:
            raise KeyError(f"Unknown Meridian AgentKit action: {action_name!r}")
        result = handlers[action_name](**(args or {}))
        return json.dumps(result, ensure_ascii=False, default=str)

    def get_actions(self, wallet_provider: Any = None) -> list[dict[str, Any]]:
        """Return AgentKit-compatible action descriptors with bound callable handlers.

        When ``coinbase_agentkit`` is installed, ``to_coinbase_actions(wallet_provider)``
        constructs native ``coinbase_agentkit.Action`` instances.
        """
        _ = wallet_provider
        actions: list[dict[str, Any]] = []
        for spec in self._specs:
            actions.append(
                {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.parameters,
                    "x402_supported": spec.x402_supported,
                    "invoke": lambda params=None, _n=spec.name: self.execute_action(_n, params),
                }
            )
        return actions

    def to_coinbase_actions(self, wallet_provider: Any = None) -> list[Any]:
        """Build native ``coinbase_agentkit.Action`` instances via lazy import."""
        try:
            from coinbase_agentkit import Action
            from pydantic import BaseModel, create_model
        except ImportError as exc:
            raise ImportError(
                'Coinbase AgentKit conversion requires coinbase-agentkit. '
                'Install with: pip install "meridian-data[agentkit]"'
            ) from exc

        _ = wallet_provider
        native_actions: list[Any] = []
        for spec in self._specs:
            fields: dict[str, Any] = {}
            required = set(spec.parameters.get("required", []))
            for prop_name, prop_schema in spec.parameters.get("properties", {}).items():
                py_type: Any = str
                t = prop_schema.get("type")
                if t == "integer":
                    py_type = int
                elif t == "number":
                    py_type = float
                elif t == "boolean":
                    py_type = bool
                default = ... if prop_name in required else prop_schema.get("default")
                fields[prop_name] = (py_type | None if prop_name not in required else py_type, default)
            schema_cls: type[BaseModel] = create_model(f"{spec.name}_Schema", **fields)
            native_actions.append(
                Action(
                    name=spec.name,
                    description=spec.description,
                    args_schema=schema_cls,
                    invoke=lambda args, _n=spec.name: self.execute_action(_n, args),
                )
            )
        return native_actions
