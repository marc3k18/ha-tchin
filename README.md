<p align="center">
  <img src="custom_components/tchin/brand/icon@2x.png" width="128" alt="Tchin icon">
</p>

# Tchin for Home Assistant

[![Validate](https://github.com/marc3k18/ha-tchin/actions/workflows/validate.yml/badge.svg)](https://github.com/marc3k18/ha-tchin/actions/workflows/validate.yml)
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Brings your [Tchin](https://github.com/marc3k18/app-tchin) home bar inventory into Home Assistant:
sensors for your dashboards and automations, and a tool that lets your voice assistant answer
questions about your bottles.

> "Est-ce qu'il me reste du gin?"
> "Oui, il te reste deux bouteilles de Gin Ungava, aromatique et rond, à 43 pour cent."

## Features

- **Assist tool for conversation agents.** Adds a **Tchin** entry to the *AI tools* of any LLM
  conversation agent (Google Gemini, OpenAI, Anthropic, Ollama...). The agent can then search the
  whole inventory: name, category, family, taste tag (SAQ pastille), format, alcohol, colour,
  country, region, producer, aromas, description, quantity, restock level, opened level, price
  paid, SAQ price and promo, ratings, notes and dates. Each question reads fresh data from Tchin.
- **Sensors:** bottles, products in stock, bar value, amount paid, bottles to buy and bottles to
  taste soon (with their names).
- **Action** `tchin.get_inventory` that returns the same search for scripts and automations.
- Read-only: Home Assistant can never change anything in Tchin.
- Reauthentication when the token changes, reconfiguration of the URL, diagnostics with the token
  redacted, English and French translations.

## Requirements

- Home Assistant 2026.10 or later.
- Tchin 1.20 or later, with the inventory API turned on: set `API_TOKEN` in the Tchin environment
  file (`/etc/tchin/tchin.env`) to a random secret of at least 32 characters, for example the output
  of `openssl rand -hex 32`. See [Inventory API](https://github.com/marc3k18/app-tchin#inventory-api).
- Home Assistant must reach the Tchin URL (the public address or a local one).

## Installation

### Marketplace (recommended)

[![Open your Home Assistant instance and add this repository to the Marketplace.](https://img.shields.io/badge/Home_Assistant-Add_to_Marketplace-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=marc3k18&repository=ha-tchin&category=integration)

Select the button above, then **Install**, then restart Home Assistant.

Or add it by hand:

1. Go to **Settings > Marketplace**.
2. Select **Add from link** in the upper right corner.
3. Enter `marc3k18/ha-tchin`, then select **Add**.
4. Open **Tchin**, select **Install**, then restart Home Assistant.

On Home Assistant 2026.10, before the Marketplace existed, add the same repository as a custom
repository of type **Integration** in HACS.

### Manual

1. Download the latest release.
2. Copy `custom_components/tchin` into the `custom_components` folder of your Home Assistant configuration.
3. Restart Home Assistant.

## Setup

1. Go to **Settings > Devices & services > Add integration > Tchin**.
2. Enter the Tchin URL (for example `https://tchin.example.com`) and the value of `API_TOKEN`.

If the token changes on the server, Home Assistant asks for the new one. To change the URL, open the
integration and select **Reconfigure**.

## Voice assistant

1. Go to **Settings > Voice assistants**, open your assistant and select the gear next to its
   **Conversation agent** (or open the agent under **Settings > Devices & services**).
2. In **AI tools**, keep what you already use (for example *Device control*) and also check **Tchin**.
3. Save, then ask:
   - "Qu'est-ce qu'il me reste comme vin rouge?"
   - "Combien vaut mon bar?"
   - "Qu'est-ce que je dois acheter?"
   - "Quelle bouteille ouverte je devrais finir?"
   - "Mon meilleur gin, c'est lequel?"

The tool gives the agent the bar summary and up to 100 matching bottles per question. Values are in
French, as stored in Tchin (categories such as *Spiritueux*, *Vin*, *Bière*), and prices are in
Canadian dollars. The agent is told to answer only from the tool result and never to guess.

**Privacy:** what the tool returns is sent to the conversation agent's provider, like any other
tool result. With a cloud agent (Gemini, OpenAI...), the details of the bottles you ask about,
including your notes, leave your home.

## Entities

One service device named **Tchin** holds the sensors. They refresh every 10 minutes, and right away
when the voice assistant or the action asks.

| Entity | Example ID | Description |
| --- | --- | --- |
| Bottles | `sensor.tchin_bottles` | Number of bottles in stock |
| Products in stock | `sensor.tchin_products_in_stock` | Number of different products with at least one bottle |
| Bar value | `sensor.tchin_bar_value` | Value at SAQ price, an opened bottle counting for its level (CAD) |
| Amount paid | `sensor.tchin_amount_paid` | What the bottles in stock cost (price paid, or SAQ price when unknown) |
| To buy | `sensor.tchin_to_buy` | Bottles at or below their restock level, names in the `bottles` attribute |
| To taste | `sensor.tchin_to_taste` | Opened fragile bottles (vermouth, wine, port...) to drink soon, names in `bottles` |

The `bottles` attributes are not stored in the history.

## Action

`tchin.get_inventory` returns the summary and the matching bottles:

| Field | Default | Description |
| --- | --- | --- |
| `query` | | Words that must all appear, accents ignored (name, category, family, type, taste tag, country, region, producer, aromas, notes) |
| `in_stock_only` | `true` | Leave out finished bottles |
| `to_buy_only` | `false` | Only bottles to buy |
| `to_taste_only` | `false` | Only opened bottles to drink soon |

Get a notification on Saturday morning with the shopping list:

```yaml
automation:
  - alias: "Tchin shopping list"
    triggers:
      - trigger: time
        at: "09:00:00"
    conditions:
      - condition: time
        weekday: sat
      - condition: numeric_state
        entity_id: sensor.tchin_to_buy
        above: 0
    actions:
      - action: notify.notify
        data:
          title: "À acheter"
          message: "{{ state_attr('sensor.tchin_to_buy', 'bottles') | join(', ') }}"
```

Use the full details in a script:

```yaml
script:
  tchin_gins:
    sequence:
      - action: tchin.get_inventory
        data:
          query: gin
        response_variable: inventory
      - action: persistent_notification.create
        data:
          message: >
            {% for b in inventory.bottles %}{{ b.name }} : {{ b.qty }}{% if not loop.last %}, {% endif %}{% endfor %}
```

## Troubleshooting

| Message | What to do |
| --- | --- |
| The token was refused | Copy `API_TOKEN` again from the Tchin environment file. |
| The inventory API is off | `API_TOKEN` is missing or shorter than 32 characters, or Tchin is older than 1.20. |
| Too many wrong tokens | Tchin locks an address after repeated wrong tokens (same limits as its login page). Wait for the lock to end. |
| Cannot reach Tchin | Check the URL from the Home Assistant host. Behind Apache, the virtual host needs `CGIPassAuth On`. |

**Settings > Devices & services > Tchin > Download diagnostics** gives the configuration (token
redacted), the last update status and the inventory summary, without bottle details.

## Development

```sh
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
pytest --cov=custom_components/tchin
```

The test suite uses [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component)
and covers the config flow, the API client, the sensors, the Assist tool, the action and diagnostics.
Versions follow `YYYY.MM.N`; each release is a GitHub release with a matching tag.

## License

[MIT](LICENSE). Tchin is a personal project by Marc (marc3k18); this integration is not affiliated with the SAQ.
