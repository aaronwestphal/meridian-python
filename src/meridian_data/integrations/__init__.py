"""Optional AI agent framework connectors for Meridian by Mountain Wave.

All integrations use lazy imports so ``meridian-data`` stays lightweight with only
``httpx`` as a required runtime dependency.
"""

from .agentkit import MeridianActionProvider
from .crewai import (
    MeridianGovConTool,
    MeridianPermitsTool,
    MeridianRegulatoryTool,
    MeridianSearchTool,
)
from .langchain import get_meridian_langchain_tools
from .llamaindex import MeridianToolSpec
from .openai_agents import (
    MeridianOpenAIToolkit,
    dispatch_openai_tool,
    get_meridian_agents_sdk_tools,
    get_meridian_openai_tools,
)

__all__ = [
    "MeridianActionProvider",
    "MeridianGovConTool",
    "MeridianOpenAIToolkit",
    "MeridianPermitsTool",
    "MeridianRegulatoryTool",
    "MeridianSearchTool",
    "MeridianToolSpec",
    "dispatch_openai_tool",
    "get_meridian_agents_sdk_tools",
    "get_meridian_langchain_tools",
    "get_meridian_openai_tools",
]
