"""Command-line tool for the AluxuryWatch store API."""
import json
import sys

from . import DEFAULT_BASE_URL, AluxuryWatch, AluxuryWatchError, __version__

HELP = """aluxurywatch %s: CLI for the AluxuryWatch store API (replica watches, Israel, prices in ILS)

Usage:
  aluxurywatch search <query> [--brand <name>] [--min-price <n>] [--max-price <n>] [--limit <n>]
  aluxurywatch list [--q <words>] [--brand <name>] [--limit <n>] [--cursor <cursor>]
  aluxurywatch product <id>
  aluxurywatch checkout <id> [--qty <n>] [--option key=value ...]
  aluxurywatch info
  aluxurywatch ask <question>
  aluxurywatch mcp            Run a local (stdio) MCP server that forwards to the store's MCP endpoint

Options:
  --json            Print raw JSON
  --base-url <url>  API base URL (default %s)
  -h, --help        Show this help
  -v, --version     Show the version

Every product is a replica, not an original product of the brand it resembles.
Docs: https://aluxurywatches.com/developers""" % (__version__, DEFAULT_BASE_URL)


def _parse(argv):
    pos, opt = [], {"option": []}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--json", "--help", "--version"):
            opt[a[2:]] = True
        elif a == "-h":
            opt["help"] = True
        elif a == "-v":
            opt["version"] = True
        elif a.startswith("--"):
            k = a[2:]
            i += 1
            if i >= len(argv):
                raise ValueError("Missing value for --" + k)
            if k == "option":
                opt["option"].append(argv[i])
            else:
                opt[k] = argv[i]
        else:
            pos.append(a)
        i += 1
    return pos, opt


def _money(n):
    return "₪" + "{:,}".format(int(float(n or 0)))


def _out(text=""):
    sys.stdout.write(text + "\n")


def _print_products(items):
    for p in items:
        _out("%-7s %-8s %s %s\n        %s" % (p.get("id"), _money(p.get("price_from")), "in stock " if p.get("in_stock") else "sold out ", p.get("name"), p.get("url")))


def _mcp_stdio(store):
    """Newline-delimited JSON-RPC on stdin/stdout, forwarded to the remote Streamable HTTP endpoint."""
    for line in sys.stdin:
        t = line.strip()
        if not t:
            continue
        try:
            msg = json.loads(t)
        except ValueError:
            _out(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}))
            sys.stdout.flush()
            continue
        has_id = isinstance(msg, dict) and "id" in msg
        try:
            _status, text = store._raw("/mcp", msg)
            if has_id and text.strip():
                _out(text.strip())
        except AluxuryWatchError as e:
            if has_id:
                _out(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32000, "message": "Upstream request failed: %s" % e}}))
        sys.stdout.flush()


def _run(argv):
    pos, opt = _parse(argv)
    if opt.get("version"):
        return _out(__version__)
    cmd = pos[0] if pos else None
    if opt.get("help") or not cmd or cmd == "help":
        return _out(HELP)
    store = AluxuryWatch(base_url=opt.get("base-url"), user_agent="aluxurywatch-cli-python/" + __version__)

    def num(k):
        return float(opt[k]) if k in opt else None

    def integer(k):
        return int(opt[k]) if k in opt else None

    if cmd == "mcp":
        return _mcp_stdio(store)
    if cmd == "search":
        data = store.search(query=" ".join(pos[1:]), brand=opt.get("brand"), min_price=num("min-price"), max_price=num("max-price"), limit=integer("limit"))
        if not opt.get("json"):
            _out("%s matching, showing %s (replica watches, starting prices in ILS)" % (data.get("total_matches"), data.get("returned")))
            return _print_products(data.get("products") or [])
    elif cmd == "list":
        data = store.list_products(q=opt.get("q"), brand=opt.get("brand"), min_price=num("min-price"), max_price=num("max-price"), limit=integer("limit"), cursor=opt.get("cursor"))
        if not opt.get("json"):
            _print_products(data.get("items") or [])
            return _out("More: --cursor %s" % data.get("next_cursor") if data.get("has_more") else "End of list.")
    elif cmd == "product":
        if len(pos) < 2:
            raise ValueError("Usage: aluxurywatch product <id>")
        data = store.get_product(pos[1])
        if not opt.get("json"):
            _out("%s\n%s\nFrom %s, %s\n" % (data.get("name"), data.get("url"), _money(data.get("price_from")), "in stock" if data.get("in_stock") else "out of stock"))
            for o in data.get("options") or []:
                _out("  %s%s: %s" % (o.get("key"), " (required)" if o.get("required") else "", " | ".join(str(v) for v in o.get("values") or [])))
            return _out("\nOrder: aluxurywatch checkout %s --option key=value ..." % data.get("id"))
    elif cmd == "checkout":
        if len(pos) < 2:
            raise ValueError("Usage: aluxurywatch checkout <id> [--qty n] [--option key=value ...]")
        options = {}
        for kv in opt["option"]:
            k, sep, v = kv.partition("=")
            if not sep or not k:
                raise ValueError('Bad --option "%s", use key=value' % kv)
            options[k] = v
        data = store.create_checkout_link([{"product_id": int(pos[1]), "quantity": integer("qty") or 1, "options": options}])
        if not opt.get("json"):
            return _out("Total: %s (%s)\nCheckout: %s\nNothing is ordered or charged until payment on the checkout page." % (_money(data.get("total")), data.get("shipping"), data.get("checkout_url")))
    elif cmd == "info":
        data = store.get_store_info()
        if not opt.get("json"):
            _out("%s: %s\n%s  currency %s\n" % (data.get("store"), data.get("sells"), data.get("website"), data.get("currency")))
            for b in data.get("brands") or []:
                _out("  %-18s %4s models  %s to %s" % (b.get("brand_style"), b.get("models"), _money(b.get("price_from")), _money(b.get("price_to"))))
            c = data.get("contact") or {}
            return _out("\nContact: WhatsApp %s, %s" % (c.get("whatsapp"), c.get("email")))
    elif cmd == "ask":
        data = store.ask(" ".join(pos[1:]))
        if not opt.get("json"):
            for r in data.get("results") or []:
                _out("%s\n  %s\n  %s" % (r.get("name"), r.get("url"), r.get("description")))
            return None
    else:
        raise ValueError('Unknown command "%s". Run aluxurywatch --help' % cmd)
    return _out(json.dumps(data, indent=2, ensure_ascii=False))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    try:
        _run(sys.argv[1:] if argv is None else argv)
    except (AluxuryWatchError, ValueError) as e:
        sys.stderr.write("Error: %s\n" % e)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
