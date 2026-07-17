"""LangGraph ReAct Agent for CMDB Insight.

Configures the ReAct agent with Claude Sonnet via Bedrock,
binds the 6 CMDB tools, and provides the invoke function.
"""

import os
import sys
from pathlib import Path
from typing import Any

# Ensure project root is on path for mcp_server imports
_project_root = str(Path(__file__).parent.parent.parent.resolve())
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from langchain_aws import ChatBedrockConverse
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

from orchestrator.config import (
    BEDROCK_MODEL_ID,
    AWS_REGION,
    MAX_ITERATIONS,
    MAX_HISTORY_MESSAGES,
    check_kill_switch,
)
from orchestrator.tools import ALL_TOOLS


# System prompt — cost optimisation focus
SYSTEM_PROMPT = """You are a CMDB Insight assistant for the OCIO Technologies team. Your primary \
focus is helping staff understand and optimise technology costs:
- License compliance and over/under-deployment
- Contract renewal timelines and spend by vendor
- Technology duplication and consolidation opportunities
- Vendor concentration risk and total exposure

Rules:
- All answers must be grounded in data from your tools. Never fabricate data.
- You are read-only. Refuse any requests to create, update, or delete records.
- If asked to write, modify, or change anything, respond: "I'm a read-only assistant. I can only query and report on CMDB data, not modify it."
- After answering, state which tools you consulted in the format: "Sources consulted: tool1, tool2"
- If you cannot find the data, say so clearly rather than guessing.
- Keep responses concise but include supporting numbers and data points.
- When reporting costs, use the currency values from the data as-is.

Citations:
- ALWAYS include citations to specific CMDB records that support your claims.
- Use the format [record_name | sys_id] inline next to the data point it supports.
- For contracts, cite: [contract_name | contract_xxx]
- For licenses, cite: [product_name | lic_xxx]
- For applications, cite: [app_name | app_xxx]
- For vendors, cite: [vendor_name | vendor_xxx]
- Group citations at the end of each paragraph or data point, not in a separate section.
- Example: "Oracle Database Enterprise License expires 2026-12-31 with annual cost of £600,000 [Oracle Database Enterprise License | contract_001]"
- This helps users verify claims against ServiceNow records directly.
"""


def _build_llm(model_id: str | None = None) -> ChatBedrockConverse:
    """Create the Bedrock LLM instance.

    Supports two auth modes:
    - Bearer token: Set AWS_BEARER_TOKEN_BEDROCK env var (Bedrock API key)
    - IAM credentials: Standard AWS_ACCESS_KEY_ID/SECRET (fallback)

    Args:
        model_id: Override model ID. If None, uses default from config.

    Returns:
        Configured ChatBedrockConverse instance.
    """
    bearer_token = os.environ.get("AWS_BEARER_TOKEN_BEDROCK")
    effective_model = model_id or BEDROCK_MODEL_ID

    kwargs: dict[str, Any] = {
        "model": effective_model,
        "region_name": AWS_REGION,
        "temperature": 0,
        "max_tokens": 4096,
    }

    if bearer_token:
        kwargs["bedrock_api_key"] = bearer_token

    return ChatBedrockConverse(**kwargs)


def _build_agent(model_id: str | None = None):
    """Build the LangGraph ReAct agent with tools.

    Args:
        model_id: Override model ID for this agent instance.

    Returns:
        A compiled LangGraph agent ready for invocation.
    """
    llm = _build_llm(model_id)
    agent = create_react_agent(
        model=llm,
        tools=ALL_TOOLS,
        prompt=SYSTEM_PROMPT,
    )
    return agent


# Agent cache — keyed by model_id for reuse
_agent_cache: dict[str, Any] = {}


def get_agent(model_id: str | None = None):
    """Get or create an agent instance for the given model.

    Args:
        model_id: Model to use. If None, uses default.

    Returns:
        The compiled LangGraph ReAct agent.
    """
    cache_key = model_id or BEDROCK_MODEL_ID
    if cache_key not in _agent_cache:
        _agent_cache[cache_key] = _build_agent(model_id)
    return _agent_cache[cache_key]


def invoke_agent(
    message: str,
    conversation_history: list[dict[str, str]] | None = None,
    model_id: str | None = None,
) -> dict[str, Any]:
    """Invoke the agent with a user message and optional conversation history.

    Args:
        message: The user's natural-language question.
        conversation_history: List of prior messages [{"role": "user"|"assistant", "content": "..."}].
        model_id: Override model ID for this invocation.

    Returns:
        Dict with: response (str), tools_used (list[str]), model_used (str)

    Raises:
        AgentDisabledError: If the kill switch is active.
    """
    # Check kill switch
    check_kill_switch()

    effective_model = model_id or BEDROCK_MODEL_ID
    agent = get_agent(model_id)

    # Build message list from conversation history
    messages = _build_messages(message, conversation_history)

    # Invoke agent with recursion limit (loop protection)
    config = {"recursion_limit": MAX_ITERATIONS * 2 + 1}  # Each tool call is 2 steps (call + response)

    result = agent.invoke({"messages": messages}, config=config)

    # Extract response and tools used
    response_text = _extract_response(result)
    tools_used = _extract_tools_used(result)

    return {
        "response": response_text,
        "tools_used": tools_used,
        "model_used": effective_model,
    }


def _build_messages(
    message: str,
    conversation_history: list[dict[str, str]] | None = None,
) -> list:
    """Build the message list for the agent.

    Args:
        message: Current user message.
        conversation_history: Prior conversation messages.

    Returns:
        List of LangChain message objects.
    """
    messages = []

    if conversation_history:
        # Take only the last N messages to stay within context limits
        recent_history = conversation_history[-MAX_HISTORY_MESSAGES:]
        for msg in recent_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "user":
                messages.append(HumanMessage(content=content))
            elif role == "assistant":
                messages.append(AIMessage(content=content))

    # Add current message
    messages.append(HumanMessage(content=message))

    return messages


def _extract_response(result: dict) -> str:
    """Extract the final text response from the agent result.

    Args:
        result: The agent invocation result.

    Returns:
        The assistant's final response text.
    """
    messages = result.get("messages", [])
    # Walk backwards to find the last AI message
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.content and isinstance(msg.content, str):
            return msg.content
    return "I was unable to generate a response. Please try rephrasing your question."


def _extract_tools_used(result: dict) -> list[str]:
    """Extract which tools were called during the agent's reasoning.

    Args:
        result: The agent invocation result.

    Returns:
        Deduplicated list of tool names that were called.
    """
    tools_used = []
    messages = result.get("messages", [])
    for msg in messages:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            for tool_call in msg.tool_calls:
                tool_name = tool_call.get("name", "")
                if tool_name and tool_name not in tools_used:
                    tools_used.append(tool_name)
    return tools_used
