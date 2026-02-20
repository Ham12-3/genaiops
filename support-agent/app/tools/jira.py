"""Read-only Jira API client."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = 10.0  # seconds


@dataclass
class JiraIssue:
    key: str
    summary: str
    status: str
    assignee: str | None
    updated: str
    link: str


def _headers() -> dict[str, str]:
    return {"Accept": "application/json"}


def _auth() -> tuple[str, str]:
    return (settings.jira_email, settings.jira_api_token)


def get_issue(issue_key: str) -> JiraIssue:
    """Fetch a single Jira issue by key."""
    url = f"{settings.jira_base_url}/rest/api/3/issue/{issue_key}"
    try:
        resp = httpx.get(url, headers=_headers(), auth=_auth(), timeout=_TIMEOUT)
        resp.raise_for_status()
    except httpx.TimeoutException:
        raise TimeoutError(f"Jira request timed out for {issue_key}")
    except httpx.HTTPStatusError as e:
        raise ValueError(f"Jira API error: {e.response.status_code} for {issue_key}")

    data = resp.json()
    fields = data["fields"]
    assignee_obj = fields.get("assignee")
    return JiraIssue(
        key=data["key"],
        summary=fields.get("summary", ""),
        status=fields["status"]["name"],
        assignee=assignee_obj["displayName"] if assignee_obj else None,
        updated=fields.get("updated", ""),
        link=f"{settings.jira_base_url}/browse/{data['key']}",
    )


def search_issues(jql: str, max_results: int = 10) -> list[JiraIssue]:
    """Search Jira with JQL. Returns up to max_results issues."""
    url = f"{settings.jira_base_url}/rest/api/3/search"
    params: dict[str, Any] = {
        "jql": jql,
        "maxResults": min(max_results, 10),
        "fields": "summary,status,assignee,updated",
    }
    try:
        resp = httpx.get(url, headers=_headers(), auth=_auth(), params=params, timeout=_TIMEOUT)
        resp.raise_for_status()
    except httpx.TimeoutException:
        raise TimeoutError("Jira search timed out")
    except httpx.HTTPStatusError as e:
        raise ValueError(f"Jira search error: {e.response.status_code}")

    issues: list[JiraIssue] = []
    for item in resp.json().get("issues", []):
        fields = item["fields"]
        assignee_obj = fields.get("assignee")
        issues.append(
            JiraIssue(
                key=item["key"],
                summary=fields.get("summary", ""),
                status=fields["status"]["name"],
                assignee=assignee_obj["displayName"] if assignee_obj else None,
                updated=fields.get("updated", ""),
                link=f"{settings.jira_base_url}/browse/{item['key']}",
            )
        )
    return issues
