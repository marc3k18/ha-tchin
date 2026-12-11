"""Assist (LLM) API: lets a conversation agent such as Google Gemini or OpenAI read the Tchin inventory."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.helpers.update_coordinator import UpdateFailed
import probatio as vol

from .const import (
    ATTR_IN_STOCK_ONLY,
    ATTR_QUERY,
    ATTR_TO_BUY_ONLY,
    ATTR_TO_TASTE_ONLY,
    DOMAIN,
    LLM_API_ID,
    LLM_API_NAME,
    LLM_TOOL_NAME,
)
from .coordinator import TchinConfigEntry
from .inventory import search

API_PROMPT = (
    "Tchin is the user's home bar and wine cellar inventory. When the user asks about drinks, bottles, alcohol, "
    "wine, beer, spirits, liqueurs or cocktails ingredients they have at home (what they have, how many are left, "
    "prices, taste, alcohol content, what to buy, what to drink soon), call the "
    f"{LLM_TOOL_NAME} tool and answer only from its result. Never guess the content of the bar. "
    "Values come from the Tchin app in French (for example category Spiritueux, Vin, Bière; family Gin, Rhum, "
    "Vermouth; taste tags such as Aromatique et rond). Prices are in Canadian dollars. qty is the number of "
    "bottles; opened_level_pct is how full the opened bottle is; to_buy means the bottle is at or below its "
    "restock level; to_taste means it has been open long enough to lose flavour. "
    "Say product, brand and producer names exactly as written in the result, in their original language: never "
    "translate them, even when you answer in another language (Captain Morgan stays Captain Morgan, not Capitaine "
    "Morgan; Grey Goose stays Grey Goose)."
)

TOOL_DESCRIPTION = (
    "Search the user's Tchin bar inventory. Returns a summary of the whole bar (bottles in stock, units, value) "
    "and the matching bottles with every detail: name, category, family, subtype, taste tag (SAQ pastille), "
    "format, alcohol, colour, country, region, producer, aromas, description, quantity, restock level, opened "
    "level, prices paid and at the SAQ, promo price, ratings, liked, notes and dates."
)


class TchinInventoryTool(llm.Tool):
    """Search the inventory."""

    name = LLM_TOOL_NAME
    description = TOOL_DESCRIPTION
    integration = DOMAIN
    parameters = vol.Schema(
        {
            vol.Optional(
                ATTR_QUERY,
                description=(
                    "Words to look for, all required, accents ignored, matched against name, category, family, "
                    "type, taste tag, country, region, producer, aromas and notes. Use French words as stored in "
                    "Tchin (gin, rhum, vin rouge, bière). Leave empty for the whole bar."
                ),
            ): str,
            vol.Optional(
                ATTR_IN_STOCK_ONLY,
                description="Only bottles in stock (default true). False also returns finished bottles.",
            ): bool,
            vol.Optional(ATTR_TO_BUY_ONLY, description="Only bottles to buy (at or below their restock level)."): bool,
            vol.Optional(ATTR_TO_TASTE_ONLY, description="Only opened bottles to drink soon."): bool,
        }
    )
    annotations = llm.ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=True)

    def __init__(self, entry: TchinConfigEntry) -> None:
        """Keep the config entry, whose coordinator holds the inventory."""
        self._entry = entry

    async def async_call(
        self, hass: HomeAssistant, tool_input: llm.ToolInput, llm_context: llm.LLMContext
    ) -> llm.ToolResult:
        """Refresh the inventory and return the matching bottles."""
        args = tool_input.tool_args
        try:
            inventory, stale = await self._entry.runtime_data.async_get_fresh()
        except UpdateFailed as err:
            return llm.ToolResult(data={"error": f"Tchin cannot be reached: {err}"}, error=True)
        data = search(
            inventory,
            args.get(ATTR_QUERY),
            in_stock_only=args.get(ATTR_IN_STOCK_ONLY, True),
            to_buy_only=args.get(ATTR_TO_BUY_ONLY, False),
            to_taste_only=args.get(ATTR_TO_TASTE_ONLY, False),
        )
        if stale:
            data["stale"] = True
        return llm.ToolResult(data=data)


class TchinLLMApi(llm.API):
    """The "Tchin" entry of a conversation agent's AI tools list."""

    def __init__(self, hass: HomeAssistant, entry: TchinConfigEntry) -> None:
        """Name the API after the integration."""
        super().__init__(hass=hass, id=LLM_API_ID, name=LLM_API_NAME)
        self._entry = entry

    async def async_get_api_instance(self, llm_context: llm.LLMContext) -> llm.APIInstance:
        """Return the prompt and the tool."""
        return llm.APIInstance(
            api=self,
            api_prompt=API_PROMPT,
            llm_context=llm_context,
            tools=[TchinInventoryTool(self._entry)],
        )
