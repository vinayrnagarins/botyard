import json

import pytest

from config.catalog import McpCatalog


@pytest.fixture
def catalog_file(tmp_path):
    catalog = {
        "atlassian": {
            "display_name": "Atlassian (Jira + Confluence)",
            "description": "Query Jira tickets, search Confluence docs",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/abc/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["jira_search", "confluence_search"],
        },
        "github": {
            "display_name": "GitHub",
            "description": "Query repos, PRs, issues",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/def/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["pr_search", "issue_search"],
        },
    }
    path = tmp_path / "mcp_catalog.json"
    path.write_text(json.dumps(catalog))
    return path


def test_lookup_found(catalog_file):
    catalog = McpCatalog(catalog_file)
    results = catalog.lookup(["atlassian", "github"])
    assert len(results["found"]) == 2
    assert len(results["not_found"]) == 0
    assert results["found"][0].name == "atlassian"


def test_lookup_partial(catalog_file):
    catalog = McpCatalog(catalog_file)
    results = catalog.lookup(["atlassian", "unknown_mcp"])
    assert len(results["found"]) == 1
    assert results["not_found"] == ["unknown_mcp"]


def test_lookup_case_insensitive(catalog_file):
    catalog = McpCatalog(catalog_file)
    results = catalog.lookup(["Atlassian", "GITHUB"])
    assert len(results["found"]) == 2


def test_list_all(catalog_file):
    catalog = McpCatalog(catalog_file)
    all_mcps = catalog.list_all()
    assert len(all_mcps) == 2


def test_recommend(catalog_file):
    catalog = McpCatalog(catalog_file)
    recs = catalog.recommend("I want to track Jira tickets and search code")
    # Should match atlassian (jira in description) at minimum
    assert len(recs) > 0
    names = [r.name for r in recs]
    assert "atlassian" in names
