"""Tests for the tool executor (no live Jira/DB needed)."""

from app.tools.executor import execute_tool


class TestToolExecutor:
    def test_rejects_unknown_tool(self):
        result = execute_tool("delete_everything", {})
        assert "error" in result
        assert "not allowed" in result["error"]

    def test_rejects_missing_args(self):
        result = execute_tool("get_issue", {})
        assert "error" in result
        assert "Missing" in result["error"]

    def test_rejects_bad_issue_key_format(self):
        result = execute_tool("get_issue", {"issue_key": "bad-key"})
        assert "error" in result
        assert "Invalid issue key" in result["error"]

    def test_rejects_lowercase_key(self):
        result = execute_tool("get_issue", {"issue_key": "proj-123"})
        assert "error" in result

    def test_accepts_valid_issue_key_format(self):
        # Will fail at the HTTP level (no Jira configured), but should pass validation
        result = execute_tool("get_issue", {"issue_key": "PROJ-123"})
        # Either a Jira error or a timeout — not a validation error
        if "error" in result:
            assert "Invalid issue key" not in result["error"]
            assert "not allowed" not in result["error"]

    def test_rejects_url_in_non_search_args(self):
        result = execute_tool("get_issue", {"issue_key": "https://evil.com"})
        assert "error" in result

    def test_rejects_wrong_arg_type(self):
        result = execute_tool("get_issue", {"issue_key": 123})
        assert "error" in result
        assert "must be str" in result["error"]
