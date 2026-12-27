#!/usr/bin/env python3
"""predicted-perps-week-01 entrypoint (Python 3.13 stdlib only).

Dry-run by default: prints the planned orders, sends nothing.
Live requires PREDICTED_LIVE=1, PREDICTED_API_KEY (env only, never
committed) and PREDICTED_COMMIT8 (real submitted commit, not 00000000).
Every order is tagged mf1.<commit8>.<n>. Asset-class purity is a hard
check: any planned order outside the allowed class aborts the run.
Entrypoint contract: copies PREDICTED.json to /output/PREDICTED.json
when present (grader sandbox), falling back to ./output/ locally.
Plan override: PREDICTED_PLAN_JSON = JSON list of order dicts with
symbol/side/qty and optional type/limit_price/time_in_force.
"""
import json, os, shutil, sys, urllib.request

API_BASE = os.environ.get("PREDICTED_API_BASE", "https://api.predicted.gg/v1")
ASSET_CLASS = "crypto"
ALLOWED = {"BTC-PERP.HYPERLIQUID", "ETH-PERP.HYPERLIQUID", "SOL-PERP.HYPERLIQUID",
           "XRP-PERP.HYPERLIQUID", "NEAR-PERP.HYPERLIQUID", "HYPE-PERP.HYPERLIQUID",
           "ZEC-PERP.HYPERLIQUID"}  # perp only; spot is out of class
COMMIT8 = os.environ.get("PREDICTED_COMMIT8", "00000000")[:8]
DEFAULT_PLAN = [
    {"symbol": "BTC-PERP.HYPERLIQUID", "side": "sell", "qty": "0.0406"},
    {"symbol": "ETH-PERP.HYPERLIQUID", "side": "buy", "qty": "1.266"},
    {"symbol": "SOL-PERP.HYPERLIQUID", "side": "buy", "qty": "33.44"},
    {"symbol": "XRP-PERP.HYPERLIQUID", "side": "buy", "qty": "2494"},
    {"symbol": "NEAR-PERP.HYPERLIQUID", "side": "sell", "qty": "895.3"},
    {"symbol": "HYPE-PERP.HYPERLIQUID", "side": "sell", "qty": "28.91"},
    {"symbol": "ZEC-PERP.HYPERLIQUID", "side": "sell", "qty": "2.496"},
]


def copy_predicted_json():
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    if not os.path.exists(src):
        print("PREDICTED.json not present yet (agent not bound); skipping copy")
        return False
    for dest_dir in ("/output", os.path.join(os.getcwd(), "output")):
        try:
            os.makedirs(dest_dir, exist_ok=True)
            shutil.copyfile(src, os.path.join(dest_dir, "PREDICTED.json"))
            print(f"copied PREDICTED.json -> {dest_dir}/PREDICTED.json")
            return True
        except OSError as exc:
            print(f"cannot write {dest_dir}: {exc}", file=sys.stderr)
    return False


def validate(order):
    sym = order["symbol"]
    if sym not in ALLOWED:
        raise ValueError(f"out of class (not a listed perp): {sym}")
    if order["side"] not in ("buy", "sell"):
        raise ValueError(f"bad side {order['side']}")
    if float(order["qty"]) <= 0:
        raise ValueError(f"bad qty {order['qty']}")
    if float(order["qty"]) > 100000:
        raise ValueError(f"qty {order['qty']} above max_qty 100000 (fat-finger guard)")


def build_orders():
    raw = os.environ.get("PREDICTED_PLAN_JSON", "")
    plan = json.loads(raw) if raw else DEFAULT_PLAN
    if not plan:
        raise ValueError("empty plan: refusing to build zero orders")
    seen = [p["symbol"] for p in plan]
    if len(seen) != len(set(seen)):
        raise ValueError("duplicate symbol in plan: one leg per perp")
    orders = []
    for i, p in enumerate(plan):
        o = {"client_order_id": f"mf1.{COMMIT8}.{i + 1}",
             "symbol": p["symbol"], "asset_class": ASSET_CLASS,
             "side": p["side"], "qty": str(p["qty"]),
             "type": p.get("type", "market"),
             "time_in_force": p.get("time_in_force", "gtc")}
        if o["type"] == "limit":
            o["limit_price"] = str(p["limit_price"])
        validate(o)
        orders.append(o)
    return orders


def place_order(order, api_key):
    req = urllib.request.Request(
        f"{API_BASE}/orders", data=json.dumps(order).encode(),
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json",
                 "User-Agent": "xiaoyu-predicted-client/1.0"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def main():
    copy_predicted_json()
    orders = build_orders()
    live = os.environ.get("PREDICTED_LIVE") == "1"
    print(f"orders={len(orders)} live={live} asset_class={ASSET_CLASS}")
    longs = sum(1 for o in orders if o["side"] == "buy")
    print(f"legs long={longs} short={len(orders) - longs} (hedged book)")
    for o in orders:
        print(" ", json.dumps(o))
    if not live:
        print("dry-run: no orders sent (set PREDICTED_LIVE=1 to trade)")
        return 0
    api_key = os.environ.get("PREDICTED_API_KEY", "")
    if not api_key:
        print("refusing live: PREDICTED_API_KEY not set", file=sys.stderr); return 1
    if COMMIT8 == "00000000":
        print("refusing live: PREDICTED_COMMIT8 is placeholder", file=sys.stderr); return 1
    for o in orders:
        print(place_order(o, api_key))
    return 0


if __name__ == "__main__":
    sys.exit(main())
