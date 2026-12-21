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

# --- All-in trading stack: paper/practice/public only, no live-money endpoints ---
def _get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())

@mcp.tool()
def crypto_price(symbol: str = "XBTUSD") -> dict:
    """Live public crypto price from Kraken. No account needed. Example symbols: XBTUSD (Bitcoin), ETHUSD, SOLUSD."""
    try:
        d = _get_json(f"https://api.kraken.com/0/public/Ticker?pair={symbol.upper()}")
        if d.get("error"):
            return {"error": f"Kraken rejected {symbol}: {d['error']}"}
        t = next(iter(d["result"].values()))
        price, open_price = float(t["c"][0]), float(t["o"])
        return {"symbol": symbol.upper(), "price": price,
                "change_today_pct": round((price - open_price) / open_price * 100, 2),
                "high_today": float(t["h"][0]), "low_today": float(t["l"][0])}
    except Exception as e:
        return {"error": f"Could not fetch {symbol}: {e}"}

def _oanda(path):
    token = os.environ.get("OANDA_TOKEN", "")
    account = os.environ.get("OANDA_ACCOUNT_ID", "")
    if not token or not account:
        return {"error": "Set OANDA_TOKEN and OANDA_ACCOUNT_ID (practice account) in Render environment variables."}
    # Practice host is hardcoded: this server cannot reach a live OANDA account.
    return _get_json("https://api-fxpractice.oanda.com" + path.replace("{account}", account),
                     {"Authorization": f"Bearer {token}"})

@mcp.tool()
def oanda_practice_account() -> dict:
    """OANDA practice (demo) account summary for forex/gold. Read-only, demo money only."""
    return _oanda("/v3/accounts/{account}/summary")

@mcp.tool()
def oanda_practice_positions() -> dict:
    """Open positions on the OANDA practice account. Read-only, demo money only."""
    return _oanda("/v3/accounts/{account}/openPositions")

@mcp.tool()
def oanda_practice_price(instrument: str = "EUR_USD") -> dict:
    """Live practice price for a forex/gold instrument. Examples: EUR_USD, XAU_USD, GBP_USD."""
    return _oanda(f"/v3/accounts/{{account}}/pricing?instruments={instrument.upper()}")

@mcp.tool()
def alpaca_paper_order(symbol: str, qty: float, side: str, entry_price: float, stop_price: float, confirm: bool = False) -> dict:
    """Place a PAPER-money bracket order on Alpaca with a mandatory stop loss.
    Refuses unless confirm=true and the risk (qty x distance to stop) is at most 1% of paper equity.
    Paper endpoint is hardcoded: this tool cannot trade live money."""
    if side.lower() not in ("buy", "sell"):
        return {"error": "side must be buy or sell."}
    if qty <= 0 or entry_price <= 0 or stop_price <= 0 or entry_price == stop_price:
        return {"error": "qty, entry_price and a stop_price different from entry are required."}
    account = _alpaca("/v2/account")
    if "error" in account:
        return account
    equity = float(account.get("equity", 0))
    risk = qty * abs(entry_price - stop_price)
    if risk > equity * 0.01:
        return {"error": f"Refused: risk ${round(risk, 2)} exceeds 1% of paper equity (${round(equity * 0.01, 2)}). Reduce qty or tighten the stop."}
    if not confirm:
        return {"preview": True, "symbol": symbol.upper(), "qty": qty, "side": side.lower(),
                "entry_price": entry_price, "stop_price": stop_price,
                "risk_usd": round(risk, 2), "paper_equity": equity,
                "note": "Preview only. Call again with confirm=true to place this paper order."}
    key = os.environ.get("ALPACA_KEY_ID", "")
    secret = os.environ.get("ALPACA_SECRET_KEY", "")
    body = json.dumps({"symbol": symbol.upper(), "qty": str(qty), "side": side.lower(),
                       "type": "market", "time_in_force": "day", "order_class": "bracket",
                       "stop_loss": {"stop_price": str(stop_price)}}).encode()
    req = urllib.request.Request("https://paper-api.alpaca.markets/v2/orders", data=body,
        headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return {"placed": True, "paper": True, "order": json.loads(r.read())}
    except Exception as e:
        return {"error": f"Paper order failed: {e}"}

def _elevenlabs(path, body=None):
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        return {"error": "ELEVENLABS_API_KEY is not set in the server environment variables."}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request("https://api.elevenlabs.io" + path, data=data,
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"error": f"ElevenLabs request failed: {e}"}

@mcp.tool()
def elevenlabs_status() -> dict:
    """ElevenLabs account status: plan tier and character credits used/remaining."""
    sub = _elevenlabs("/v1/user/subscription")
    if "error" in sub:
        return sub
    used = sub.get("character_count", 0)
    limit = sub.get("character_limit", 0)
    return {"tier": sub.get("tier"), "characters_used": used,
            "character_limit": limit, "characters_remaining": limit - used}

@mcp.tool()
def elevenlabs_voices() -> dict:
    """List ElevenLabs voices available to the account (name, voice_id, category)."""
    data = _elevenlabs("/v1/voices")
    if "error" in data:
        return data
    return {"voices": [{"name": v.get("name"), "voice_id": v.get("voice_id"),
                        "category": v.get("category")} for v in data.get("voices", [])]}

@mcp.tool()
def elevenlabs_speak(text: str, voice_id: str = "21m00Tcm4TlvDq8ikWAM",
                     model_id: str = "eleven_multilingual_v2", confirm: bool = False) -> dict:
    """Generate speech audio with ElevenLabs. Spends character credits, so it
    refuses unless confirm=true; without confirm it returns a preview with the
    character cost. Returns the MP3 as base64. Max 1000 characters per call."""
    if not text.strip():
        return {"error": "text is required."}
    if len(text) > 1000:
        return {"error": f"Text is {len(text)} characters; max 1000 per call. Split it into chunks."}
    if not confirm:
        return {"preview": True, "characters": len(text), "voice_id": voice_id,
                "model_id": model_id,
                "note": "Preview only, no credits spent. Call again with confirm=true to generate."}
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        return {"error": "ELEVENLABS_API_KEY is not set in the server environment variables."}
    import base64
    body = json.dumps({"text": text, "model_id": model_id}).encode()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}", data=body,
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            audio = r.read()
    except Exception as e:
        return {"error": f"ElevenLabs speech generation failed: {e}"}
    return {"generated": True, "format": "mp3", "bytes": len(audio),
            "characters": len(text), "voice_id": voice_id,
            "audio_base64": base64.b64encode(audio).decode()}

@mcp.tool()
def trading_stack_status() -> dict:
    """Which lanes are configured: Alpaca paper, OANDA practice, public crypto prices, ElevenLabs voice."""
    return {
        "alpaca_paper": bool(os.environ.get("ALPACA_KEY_ID") and os.environ.get("ALPACA_SECRET_KEY")),
        "oanda_practice": bool(os.environ.get("OANDA_TOKEN") and os.environ.get("OANDA_ACCOUNT_ID")),
        "crypto_public_prices": True,
        "elevenlabs_voice": bool(os.environ.get("ELEVENLABS_API_KEY")),
        "live_money": "disabled by design - paper/practice endpoints are hardcoded",
    }

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
