"""AluxuryWatch SDK: a small client for the public store API at https://aluxurywatches.com.

No API key. Every product in the store is a replica, not an original product of the brand it resembles.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

__version__ = "1.0.0"
DEFAULT_BASE_URL = "https://aluxurywatches.com"

__all__ = ["AluxuryWatch", "AluxuryWatchError", "DEFAULT_BASE_URL", "__version__"]


class AluxuryWatchError(Exception):
    def __init__(self, message, status=None, code=None):
        super().__init__(message)
        self.status = status
        self.code = code


class AluxuryWatch:
    """Client for the AluxuryWatch store API (MCP tools, REST product list, NLWeb ask)."""

    def __init__(self, base_url=None, user_agent=None, timeout=30):
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.user_agent = user_agent or "aluxurywatch-python/" + __version__
        self.timeout = timeout
        self._id = 0

    def _raw(self, path, data=None):
        headers = {"Accept": "application/json", "User-Agent": self.user_agent}
        body = None
        if data is not None:
            body = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base_url + path, data=body, headers=headers, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as res:
                return res.status, res.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except urllib.error.URLError as e:
            raise AluxuryWatchError("Request failed: %s" % e.reason)

    def _json(self, path, data=None):
        status, text = self._raw(path, data)
        try:
            body = json.loads(text) if text.strip() else None
        except ValueError:
            body = None
        if status >= 400:
            b = body if isinstance(body, dict) else {}
            raise AluxuryWatchError(b.get("message") or "HTTP %d" % status, status=status, code=b.get("code"))
        return body

    def rpc(self, method, params=None):
        """Raw JSON-RPC call to the MCP endpoint."""
        self._id += 1
        body = self._json("/mcp", {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}})
        if body and body.get("error"):
            raise AluxuryWatchError(body["error"].get("message"), code=body["error"].get("code"))
        return body.get("result") if body else None

    def call_tool(self, name, arguments=None):
        """Call an MCP tool and return its structured result."""
        r = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        if r and r.get("isError"):
            content = r.get("content") or [{}]
            raise AluxuryWatchError(content[0].get("text") or "Tool error", code="tool_error")
        return r.get("structuredContent") if r else None

    def search(self, query=None, brand=None, min_price=None, max_price=None, limit=None):
        """Ranked search over the catalog."""
        a = {"query": query, "brand": brand, "min_price": min_price, "max_price": max_price, "limit": limit}
        return self.call_tool("search_products", {k: v for k, v in a.items() if v})

    def get_product(self, product_id):
        """Product details, options the buyer must choose, and the price table."""
        return self.call_tool("get_product", {"id": int(product_id)})

    def get_store_info(self):
        """Store facts: brands, price ranges, shipping, payment, contact."""
        return self.call_tool("get_store_info", {})

    def create_checkout_link(self, items):
        """Build a checkout link. Nothing is ordered or charged: the user pays on the checkout page.

        items: list of dicts with product_id, and optionally quantity, options, variation_id.
        """
        out = []
        for i in items:
            item = {"product_id": int(i["product_id"]), "quantity": int(i.get("quantity") or 1), "options": i.get("options") or {}}
            if i.get("variation_id"):
                item["variation_id"] = int(i["variation_id"])
            out.append(item)
        return self.call_tool("create_checkout_link", {"items": out})

    def list_products(self, q=None, brand=None, min_price=None, max_price=None, limit=None, cursor=None):
        """One batch of the catalog in id order. Pass next_cursor as cursor for the next batch."""
        p = {"q": q, "brand": brand, "min_price": min_price, "max_price": max_price, "limit": limit, "cursor": cursor}
        qs = urllib.parse.urlencode({k: v for k, v in p.items() if v})
        return self._json("/api/v1/products" + ("?" + qs if qs else ""))

    def iterate_products(self, **filters):
        """Generator over every product that matches the filters."""
        cursor = filters.pop("cursor", None)
        while True:
            page = self.list_products(cursor=cursor, **filters)
            for item in page["items"]:
                yield item
            cursor = page.get("next_cursor") if page.get("has_more") else None
            if not cursor:
                return

    def ask(self, text):
        """Natural-language search (NLWeb). Returns schema.org Product objects."""
        return self._json("/ask", {"query": {"text": text}})
