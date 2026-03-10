import json
from pathlib import Path

from storage.models import McpConfig


class McpCatalog:
    def __init__(self, catalog_path: Path):
        with open(catalog_path) as f:
            self._catalog: dict = json.load(f)

    def lookup(self, names: list[str]) -> dict:
        """Look up MCP servers by name. Case-insensitive."""
        found = []
        not_found = []
        for name in names:
            key = name.lower().strip()
            if key in self._catalog:
                entry = self._catalog[key]
                found.append(McpConfig(name=key, **entry))
            else:
                not_found.append(name)
        return {"found": found, "not_found": not_found}

    def list_all(self) -> list[McpConfig]:
        """Return all MCPs in the catalog."""
        return [McpConfig(name=k, **v) for k, v in self._catalog.items()]

    def recommend(self, goal: str) -> list[McpConfig]:
        """Recommend MCPs by keyword matching against descriptions and capabilities."""
        goal_lower = goal.lower()
        matches = []
        for key, entry in self._catalog.items():
            searchable = f"{entry.get('description', '')} {' '.join(entry.get('capabilities', []))}".lower()
            score = sum(1 for word in goal_lower.split() if word in searchable)
            if score > 0:
                matches.append((score, McpConfig(name=key, **entry)))
        matches.sort(key=lambda x: x[0], reverse=True)
        return [m[1] for m in matches]
