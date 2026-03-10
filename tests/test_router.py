from agents.router import route


def test_route_build():
    result = route("build me a bot called foo using Atlassian MCP")
    assert result["type"] == "build"
    assert "build me a bot" in result["text"]


def test_route_query():
    result = route("cataloginterfaces summarize the updates from last 2 days")
    assert result["type"] == "query"
    assert result["keyword"] == "cataloginterfaces"
    assert "summarize the updates" in result["query"]


def test_route_help():
    result = route("help")
    assert result["type"] == "help"


def test_route_list():
    result = route("list")
    assert result["type"] == "help"


def test_route_empty():
    result = route("")
    assert result["type"] == "help"


def test_route_strips_bot_mention():
    result = route("<@U12345> cataloginterfaces what's new")
    assert result["type"] == "query"
    assert result["keyword"] == "cataloginterfaces"


def test_route_build_variations():
    for text in ["build a bot", "Build me a bot", "BUILD a new bot"]:
        result = route(text)
        assert result["type"] == "build", f"Failed for: {text}"


def test_route_query_keyword_only():
    result = route("cataloginterfaces")
    assert result["type"] == "query"
    assert result["keyword"] == "cataloginterfaces"
    assert result["query"] == ""
