# aluxurywatch

Official CLI, Python SDK and local MCP server for the [AluxuryWatch](https://aluxurywatches.com) store API.

AluxuryWatch is a replica (העתק) watch store in Israel, prices in ILS. **Every product is a replica and not an original product of the brand it resembles.** The API is public, free and needs no API key.

- CLI and SDK page: https://aluxurywatches.com/developers/cli
- API documentation: https://aluxurywatches.com/developers
- MCP server: https://aluxurywatches.com/developers/mcp (endpoint `https://aluxurywatches.com/mcp`, registry name `com.aluxurywatches/store`)
- OpenAPI: https://aluxurywatches.com/openapi.json
- Sandbox: https://aluxurywatches.com/sandbox

## Install

```bash
pip install aluxurywatch
pipx run aluxurywatch info      # or: uvx aluxurywatch info (run once without installing)
```

Python 3.8 or newer, no dependencies.

## CLI

```bash
aluxurywatch search "Nautilus blue" --max-price 1500
aluxurywatch list --brand omega --limit 20        # cursor pagination: --cursor <next_cursor>
aluxurywatch product 18703                        # options the buyer must choose + prices
aluxurywatch checkout 18703 --option grade=AAA+ --option box=no --option diameter=40
aluxurywatch info
aluxurywatch ask "Seamaster under 1500"
```

Add `--json` to any command for machine-readable output. `checkout` only builds a link: nothing is ordered or charged until the user pays on the checkout page.

## Local MCP server (stdio)

The store runs a remote MCP server (Streamable HTTP). Clients that only start local servers can use this package as a bridge:

```json
{
  "mcpServers": {
    "aluxurywatch": { "command": "uvx", "args": ["aluxurywatch", "mcp"] }
  }
}
```

Clients that support remote servers should connect directly: `https://aluxurywatches.com/mcp`.

Tools: `search_products`, `get_product`, `get_store_info`, `create_checkout_link`.

## SDK

```python
from aluxurywatch import AluxuryWatch

store = AluxuryWatch()
found = store.search(query="Nautilus blue", max_price=1500)
details = store.get_product(found["products"][0]["id"])
link = store.create_checkout_link([{"product_id": details["id"], "options": {"grade": "AAA+"}}])

for item in store.iterate_products(brand="Omega"):   # cursor pagination handled for you
    print(item["id"], item["name"])
```

A JavaScript version lives at https://github.com/aluxurywatch/aluxurywatch.

## License

MIT
