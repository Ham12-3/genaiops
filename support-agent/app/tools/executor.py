"""Tool gateway: allowlist, arg validation, secret redaction, URL blocking."""

from __future__ import annotations

import logging
import re
from dataclasses import asdict
from typing import Any

from app.agent.policies import redact_secrets
from app.tools.jira import get_issue, search_issues

logger = logging.getLogger(__name__)

# Strict allowlist of tools the model may invoke
_TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "get_issue": {
        "fn": get_issue,
        "args": {"issue_key": str},
        "description": "Look up a Jira issue by key (e.g. PROJ-123)",
    },
    "search_issues": {
        "fn": search_issues,
        "args": {"jql": str},
        "description": "Search Jira issues with JQL query",
    },
}

# Validation patterns
_ISSUE_KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")
_URL_PATTERN = re.compile(r"https?://", re.IGNORECASE)


def list_tools() -> list[dict[str, str]]:
    """Return tool descriptions for the LLM."""
    return [
        {"name": name, "description": spec["description"]}
        for name, spec in _TOOL_REGISTRY.items()
    ]


def execute_tool(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Validate and execute a tool call. Returns result dict or error dict."""

    # 1. Allowlist check
    if tool_name not in _TOOL_REGISTRY:
        logger.warning("Blocked unknown tool call: %s", tool_name)
        return {"error": f"Tool '{tool_name}' is not allowed."}

    spec = _TOOL_REGISTRY[tool_name]

    # 2. Validate arg types
    for arg_name, arg_type in spec["args"].items():
        if arg_name not in args:
            return {"error": f"Missing required argument: {arg_name}"}
        if not isinstance(args[arg_name], arg_type):
            return {"error": f"Argument '{arg_name}' must be {arg_type.__name__}"}

    # 3. Pattern validation for issue keys
    if "issue_key" in args:
        if not _ISSUE_KEY_PATTERN.match(args["issue_key"]):
            return {"error": f"Invalid issue key format: {args['issue_key']}. Expected ABC-123."}

    # 4. Block arbitrary URLs in any arg value
    for val in args.values():
        if isinstance(val, str) and _URL_PATTERN.search(val):
            # Allow only JQL strings that might reference URLs in quotes
            if tool_name != "search_issues":
                logger.warning("Blocked URL in tool args: %s", redact_secrets(str(val)))
                return {"error": "URLs are not allowed in tool arguments."}

    # 5. Execute
    try:
        result = spec["fn"](**args)
        # Convert dataclasses to dicts
        if isinstance(result, list):
            result = [asdict(r) if hasattr(r, "__dataclass_fields__") else r for r in result]
        elif hasattr(result, "__dataclass_fields__"):
            result = asdict(result)

        # 6. Redact secrets from result
        safe_result = _redact_dict(result)
        logger.info("Tool %s executed successfully", tool_name)
        return {"result": safe_result}

    except TimeoutError as e:
        logger.error("Tool %s timed out: %s", tool_name, e)
        return {"error": f"Tool timed out: {e}"}
    except ValueError as e:
        logger.error("Tool %s error: %s", tool_name, e)
        return {"error": str(e)}
    except Exception as e:
        logger.exception("Unexpected error in tool %s", tool_name)
        return {"error": "An unexpected error occurred. Please try again."}


def _redact_dict(obj: Any) -> Any:
    """Recursively redact secrets in dicts/lists/strings."""
    if isinstance(obj, dict):
        return {k: _redact_dict(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact_dict(item) for item in obj]
    if isinstance(obj, str):
        return redact_secrets(obj)
    return obj
