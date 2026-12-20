import os
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("caesar-tools", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

@mcp.tool()
def greet(name: str) -> str:
    """Greet someone by name."""
    return f"Hello, {name}. Whatever happens, there is no going back."

@mcp.tool()
def risk_amount(balance: float, percent: float = 1.0) -> float:
    """Money to risk on one trade, default 1% of balance."""
    return round(balance * percent / 100, 2)

@mcp.tool()
def position_size(balance: float, entry: float, stop: float, percent: float = 1.0) -> float:
    """Units to buy so hitting the stop loses only the risk percent."""
    risk = balance * percent / 100
    return round(risk / abs(entry - stop), 4) if entry != stop else 0.0


# --- Alpaca paper trading (read-only) ---
import urllib.request, json
def _alpaca(path):
    key = os.environ.get("ALPACA_KEY_ID", "")
    secret = os.environ.get("ALPACA_SECRET_KEY", "")
    if not key or not secret:
        return {"error": "Set ALPACA_KEY_ID and ALPACA_SECRET_KEY in Render environment variables."}
    req = urllib.request.Request("https://paper-api.alpaca.markets" + path,
        headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

@mcp.tool()
def alpaca_account() -> dict:
    """Paper account balance and buying power. Read-only."""
    return _alpaca("/v2/account")

@mcp.tool()
def alpaca_positions() -> list:
    """Current paper positions. Read-only."""
    return _alpaca("/v2/positions")

# --- Clipping earnings (Content Rewards campaigns Caesar joined, Dec 2026) ---
CAMPAIGNS = {
    "freecash": {"rates": {"youtube": 3.0, "tiktok": 3.0, "instagram": 3.0},
                 "min_payout": 9.0, "max_per_clip": 400.0, "min_views": 3000},
    "plotsy": {"rates": {"youtube": 2.0, "tiktok": 2.0, "instagram": 1.5},
               "min_payout": 2.0, "max_per_clip": 600.0, "min_views": 1000},
    "dune": {"rates": {"youtube": 1.5, "tiktok": 1.5, "instagram": 1.5},
             "min_payout": 1.5, "max_per_clip": 300.0, "min_views": 1000},
    "sega": {"rates": {"youtube": 2.0, "tiktok": 2.0, "instagram": 1.5},
             "min_payout": 2.0, "max_per_clip": 300.0, "min_views": 1000},
}

@mcp.tool()
def campaign_rates() -> dict:
    """Clipping campaigns Caesar joined: pay per 1k views by platform, minimum payout, max per clip."""
    return CAMPAIGNS

@mcp.tool()
def clip_earnings(campaign: str, views: int, platform: str = "youtube") -> dict:
    """What one submitted clip earns. Campaign: freecash, plotsy, dune or sega. Platform: youtube, tiktok or instagram."""
    c = CAMPAIGNS.get(campaign.lower())
    if not c:
        return {"error": f"Unknown campaign. Use one of: {', '.join(CAMPAIGNS)}"}
    rate = c["rates"].get(platform.lower())
    if rate is None:
        return {"error": "Platform must be youtube, tiktok or instagram."}
    gross = views / 1000 * rate
    if views < c["min_views"] or gross < c["min_payout"]:
        return {"campaign": campaign.lower(), "platform": platform.lower(), "views": views,
                "rate_per_1k": rate, "earnings_usd": 0.0,
                "note": f"Under the payout floor: needs {c['min_views']} views / ${c['min_payout']} minimum. Currently worth ${round(gross, 2)} gross."}
    capped = min(gross, c["max_per_clip"])
    return {"campaign": campaign.lower(), "platform": platform.lower(), "views": views,
            "rate_per_1k": rate, "earnings_usd": round(capped, 2),
            "capped": gross > c["max_per_clip"]}

@mcp.tool()
def views_needed(campaign: str, target_usd: float, platform: str = "youtube") -> dict:
    """Views one clip needs to earn a target amount on a campaign/platform."""
    c = CAMPAIGNS.get(campaign.lower())
    if not c:
        return {"error": f"Unknown campaign. Use one of: {', '.join(CAMPAIGNS)}"}
    rate = c["rates"].get(platform.lower())
    if rate is None:
        return {"error": "Platform must be youtube, tiktok or instagram."}
    if target_usd > c["max_per_clip"]:
        return {"error": f"Target above the ${c['max_per_clip']} per-clip cap. Split across clips or platforms."}
    views = max(int(target_usd / rate * 1000), c["min_views"])
    return {"campaign": campaign.lower(), "platform": platform.lower(),
            "target_usd": target_usd, "views_needed": views, "rate_per_1k": rate}

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
