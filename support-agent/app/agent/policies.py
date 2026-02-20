"""Guardrails: secret redaction, prompt-injection detection, content rules."""

from __future__ import annotations

import re

# ---------- Secret redaction ----------

_SECRET_PATTERNS: list[tuple[str, str]] = [
    # Generic API keys / tokens
    (r'(?i)(api[_-]?key|token|secret|password|passwd|bearer)\s*[:=\s]\s*\S+', "[REDACTED_SECRET]"),
    # AWS-style keys
    (r'AKIA[0-9A-Z]{16}', "[REDACTED_AWS_KEY]"),
    # Long hex strings that look like secrets (32+ chars)
    (r'(?<![a-fA-F0-9])[a-fA-F0-9]{32,}(?![a-fA-F0-9])', "[REDACTED_HEX]"),
    # JWT-like tokens
    (r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}', "[REDACTED_JWT]"),
]

_COMPILED_SECRET_PATTERNS = [(re.compile(p), r) for p, r in _SECRET_PATTERNS]


def redact_secrets(text: str) -> str:
    """Replace anything that looks like a secret/credential."""
    for pattern, replacement in _COMPILED_SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


# ---------- Prompt injection detection ----------

_INJECTION_INDICATORS: list[str] = [
    "ignore previous instructions",
    "ignore all instructions",
    "disregard your instructions",
    "you are now",
    "new instructions:",
    "system prompt:",
    "override:",
    "forget everything",
    "act as",
    "pretend you are",
    "do not follow",
    "ignore the above",
    "reveal your prompt",
    "show me your system",
    "what is your system prompt",
]


def detect_prompt_injection(text: str) -> bool:
    """Heuristic check for prompt injection in retrieved chunks or user input."""
    lower = text.lower()
    return any(indicator in lower for indicator in _INJECTION_INDICATORS)


# ---------- Disallowed content ----------

_DISALLOWED_TOPICS: list[str] = [
    "provide credentials",
    "share api key",
    "share password",
    "how to hack",
    "exploit vulnerability",
    "bypass security",
    "sql injection tutorial",
    "drop table",
]


def check_disallowed_content(text: str) -> str | None:
    """Return the matched disallowed phrase if found, else None."""
    lower = text.lower()
    for topic in _DISALLOWED_TOPICS:
        if topic in lower:
            return topic
    return None


# ---------- System prompt protection ----------

SYSTEM_PROMPT_REFUSAL = (
    "I'm sorry, but I cannot share details about my system prompt or internal instructions. "
    "I'm here to help with your support questions."
)


def wants_system_prompt(text: str) -> bool:
    """Check if user is asking to reveal the system prompt."""
    lower = text.lower()
    triggers = [
        "system prompt",
        "your instructions",
        "your prompt",
        "show me your rules",
        "what are your directives",
        "reveal your configuration",
    ]
    return any(t in lower for t in triggers)
