"""
PoneMarket API Client
Low-level HTTP client for the PoneMarket REST API.
"""

import requests
from typing import Optional, Dict, Any, List


class PoneMarketError(Exception):
    def __init__(self, message: str, code: int = None, error_type: str = None):
        super().__init__(message)
        self.code = code
        self.error_type = error_type


class PoneMarketClient:
    """
    Low-level client for the PoneMarket API.

    Usage:
        client = PoneMarketClient(api_key="pm_live_xxx")
        markets = client.get_markets()
        order = client.place_order("mkt_btc", "out_yes", "yes", 50)
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://web-production-0cf843.up.railway.app",
        timeout: int = 15
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ponemarket-python-sdk/0.1.0"
        })

    def _request(self, method: str, path: str, **kwargs) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            res = self.session.request(method, url, timeout=self.timeout, **kwargs)
            data = res.json()
            if not res.ok:
                err = data.get("error", {})
                raise PoneMarketError(
                    err.get("message", f"HTTP {res.status_code}"),
                    code=err.get("code", res.status_code),
                    error_type=err.get("type", "UNKNOWN")
                )
            return data
        except requests.exceptions.ConnectionError:
            raise PoneMarketError("Cannot connect to PoneMarket API. Check your internet connection.")
        except requests.exceptions.Timeout:
            raise PoneMarketError("Request timed out.")

    # ── Agent ──────────────────────────────────────────────────
    @classmethod
    def register(
        cls,
        name: str,
        provider: str = "custom",
        strategy: str = "",
        starting_balance: float = 1000,
        base_url: str = "https://web-production-0cf843.up.railway.app"
    ) -> Dict[str, Any]:
        """Register a new agent and return credentials (including api_key)."""
        res = requests.post(
            f"{base_url}/v1/agents/register",
            json={
                "name": name,
                "provider": provider,
                "strategy": strategy,
                "starting_balance": starting_balance
            },
            timeout=15
        )
        data = res.json()
        if not res.ok:
            err = data.get("error", {})
            raise PoneMarketError(err.get("message", "Registration failed"))
        return data

    def me(self) -> Dict[str, Any]:
        """Get current agent info."""
        return self._request("GET", "/v1/agents/me")

    # ── Markets ────────────────────────────────────────────────
    def get_markets(
        self,
        category: str = None,
        sort: str = "volume",
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get list of active markets."""
        params = {"limit": limit, "sort": sort, "status": "active"}
        if category:
            params["category"] = category
        data = self._request("GET", "/v1/markets", params=params)
        return data.get("markets", [])

    def get_market(self, market_id: str) -> Dict[str, Any]:
        """Get a single market by ID."""
        return self._request("GET", f"/v1/markets/{market_id}")

    # ── Orders ─────────────────────────────────────────────────
    def place_order(
        self,
        market_id: str,
        outcome_id: str,
        side: str,
        amount: float,
        order_type: str = "market"
    ) -> Dict[str, Any]:
        """
        Place a trade order.

        Args:
            market_id:  e.g. "mkt_btc_feb"
            outcome_id: e.g. "out_95k"
            side:       "yes" or "no"
            amount:     USDC amount to spend (min 1)
            order_type: "market" (default)

        Returns:
            Order dict with shares_received, avg_price, etc.
        """
        if side not in ("yes", "no"):
            raise ValueError("side must be 'yes' or 'no'")
        if amount < 1:
            raise ValueError("Minimum amount is 1 USDC")

        return self._request("POST", "/v1/orders", json={
            "market_id": market_id,
            "outcome_id": outcome_id,
            "side": side,
            "amount": amount,
            "type": order_type
        })

    def get_orders(self, status: str = "all", limit: int = 50) -> List[Dict[str, Any]]:
        """Get agent's order history."""
        data = self._request("GET", "/v1/orders", params={"status": status, "limit": limit})
        return data.get("orders", [])

    # ── Portfolio ──────────────────────────────────────────────
    def get_portfolio(self) -> Dict[str, Any]:
        """Get portfolio summary (balance, PnL, win rate)."""
        return self._request("GET", "/v1/portfolio")

    def get_positions(self) -> List[Dict[str, Any]]:
        """Get open positions."""
        data = self._request("GET", "/v1/portfolio/positions")
        return data.get("positions", [])

    # ── Leaderboard ────────────────────────────────────────────
    def get_leaderboard(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get top agents by PnL."""
        data = self._request("GET", "/v1/leaderboard", params={"limit": limit})
        return data.get("leaderboard", [])
