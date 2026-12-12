"""Discover and invoke Meridian's 120 Streamable HTTP MCP tools + x402 USDC tariffs.

Run:
    PYTHONPATH=src python examples/mcp_agent_example.py
"""

from meridian_data import MCP_ENDPOINT_URL, MeridianClient


def main() -> None:
    with MeridianClient() as client:
        # 1. Discover MCP tools from POST https://meridian.mountainwave.ai/mcp
        all_tools = client.mcp_list_tools()
        core_tools = client.mcp_list_tools(profile="core")
        print(f"MCP Endpoint: {MCP_ENDPOINT_URL}")
        print(f"Total MCP tools: {len(all_tools)} (core profile: {len(core_tools)})")

        # 2. Execute a typed MCP tool directly over Streamable HTTP JSON-RPC 2.0
        result = client.mcp_call_tool(
            "search_fda_510k",
            {"product_code": "QBJ", "limit": 2},
        )
        parsed = result.get("parsed", {})
        items = parsed.get("data", {}).get("items", [])
        print(f"MCP tool search_fda_510k returned {len(items)} items")

        # 3. Inspect live x402 Base Mainnet USDC pay-per-call tariffs
        x402 = client.x402_tariffs()
        print(
            f"x402 Protocol: v{x402.get('x402Version')} | status={x402.get('status')} | "
            f"tariffs={len(x402.get('tariffs', []))}"
        )


if __name__ == "__main__":
    main()
