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

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
