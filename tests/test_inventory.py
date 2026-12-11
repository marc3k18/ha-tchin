"""Tests for the inventory search."""

from custom_components.tchin.inventory import search

from .conftest import INVENTORY


def _names(result: dict) -> list[str]:
    return [b["name"] for b in result["bottles"]]


def test_default_is_in_stock() -> None:
    """Finished bottles are left out by default."""
    result = search(INVENTORY)
    assert _names(result) == ["Vermouth rouge", "Gin Ungava"]
    assert result["matches"] == 2
    assert result["summary"] == INVENTORY["summary"]
    assert result["currency"] == "CAD"
    assert result["updated_at"] == INVENTORY["generated_at"]
    assert "truncated" not in result


def test_all_bottles() -> None:
    """in_stock_only=False includes finished bottles."""
    assert len(search(INVENTORY, in_stock_only=False)["bottles"]) == 3


def test_query_ignores_case_and_accents() -> None:
    """Every word must match, accents and case ignored."""
    assert _names(search(INVENTORY, "APERITIF")) == ["Vermouth rouge"]
    assert _names(search(INVENTORY, "fruite genereux")) == ["Vermouth rouge"]
    assert _names(search(INVENTORY, "spiritueux canada")) == ["Gin Ungava"]
    assert _names(search(INVENTORY, "tonic")) == ["Gin Ungava"]
    assert _names(search(INVENTORY, "gin rhum")) == []
    assert _names(search(INVENTORY, "   ")) == ["Vermouth rouge", "Gin Ungava"]


def test_flags() -> None:
    """to_buy_only and to_taste_only filter on the flags."""
    assert _names(search(INVENTORY, to_buy_only=True)) == ["Vermouth rouge"]
    assert _names(search(INVENTORY, to_buy_only=True, in_stock_only=False)) == ["Vermouth rouge", "Rhum fini"]
    assert _names(search(INVENTORY, to_taste_only=True)) == ["Vermouth rouge"]


def test_limit() -> None:
    """Results are capped and marked as truncated."""
    result = search(INVENTORY, in_stock_only=False, limit=1)
    assert result["matches"] == 3
    assert len(result["bottles"]) == 1
    assert result["truncated"] is True


def test_empty_inventory() -> None:
    """An empty answer gives no bottles."""
    assert search({})["bottles"] == []


def test_query_matches_word_starts() -> None:
    """A query word must start a word: "gin" is not found inside "Original"."""
    inventory = {
        "bottles": [
            {"id": 1, "name": "Gordon's", "family": "Gin", "qty": 1},
            {"id": 2, "name": "Disaronno Originale", "family": "Liqueur", "qty": 1},
            {"id": 3, "name": "Château Margaux", "family": "Vin rouge", "qty": 1},
        ]
    }
    assert [b["id"] for b in search(inventory, "gin")["bottles"]] == [1]
    assert [b["id"] for b in search(inventory, "chat marg")["bottles"]] == [3]
    assert [b["id"] for b in search(inventory, "rouge")["bottles"]] == [3]
