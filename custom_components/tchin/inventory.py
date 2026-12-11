"""Search the inventory returned by Tchin. Shared by the LLM tool and the get_inventory action."""

from __future__ import annotations

import re
from typing import Any
import unicodedata

from .const import MAX_RESULTS

# Fields searched by the free-text query.
SEARCH_FIELDS = (
    "name",
    "category",
    "family",
    "subtype",
    "taste_tag",
    "format",
    "color",
    "country",
    "region",
    "producer",
    "aromas",
    "notes",
    "saq_code",
)


def _fold(text: str) -> str:
    """Lowercase and drop accents, so "Bière" matches "biere"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _words(text: str) -> list[str]:
    """Split folded text into words: "Dry gin aromatisé" -> ["dry", "gin", "aromatise"]."""
    return re.findall(r"\w+", _fold(text))


def search(
    inventory: dict[str, Any],
    query: str | None = None,
    *,
    in_stock_only: bool = True,
    to_buy_only: bool = False,
    to_taste_only: bool = False,
    limit: int = MAX_RESULTS,
) -> dict[str, Any]:
    """Return the summary and the bottles matching every word of the query and the filters."""
    words = _words(query) if query else []
    matches = []
    for bottle in inventory.get("bottles", []):
        if in_stock_only and int(bottle.get("qty", 0)) <= 0:
            continue
        if to_buy_only and not bottle.get("to_buy"):
            continue
        if to_taste_only and not bottle.get("to_taste"):
            continue
        if words:
            # Each query word must start a word of the bottle: "gin" finds "Dry gin", not "Original".
            text = _words(" ".join(str(bottle[f]) for f in SEARCH_FIELDS if bottle.get(f) is not None))
            if not all(any(t.startswith(w) for t in text) for w in words):
                continue
        matches.append(bottle)

    result: dict[str, Any] = {
        "summary": inventory.get("summary", {}),
        "currency": inventory.get("currency", "CAD"),
        "updated_at": inventory.get("generated_at"),
        "matches": len(matches),
        "bottles": matches[:limit],
    }
    if len(matches) > limit:
        result["truncated"] = True
    return result
