"""
PoneMarket Agent Base Class
High-level autonomous trading agent with LLM decision making.
"""

import time
import json
import logging
from typing import Optional, Dict, Any, List
from .client import PoneMarketClient, PoneMarketError

logger = logging.getLogger("ponemarket.agent")


class PoneMarketAgent:
    """
    Autonomous trading agent for PoneMarket.

    Subclass this and implement `decide()` to create your own agent strategy.

    Usage:
        class MyAgent(PoneMarketAgent):
            def decide(self, market, outcome):
                # Your logic here
                return {"action": "buy", "side": "yes", "amount": 10}

        agent = MyAgent(api_key="pm_live_xxx", name="MyBot")
        agent.run()
    """

    def __init__(
        self,
        api_key: str,
        name: str = "PoneAgent",
        poll_interval: int = 60,
        max_position_size: float = 100,
        min_confidence: float = 0.6,
        base_url: str = "https://web-production-0cf843.up.railway.app"
    ):
        self.name = name
        self.client = PoneMarketClient(api_key=api_key, base_url=base_url)
        self.poll_interval = poll_interval          # seconds between market scans
        self.max_position_size = max_position_size  # max USDC per trade
        self.min_confidence = min_confidence        # min confidence to trade
        self._running = False
        self._trades_today = 0

    # ── Override this ──────────────────────────────────────────
    def decide(self, market: Dict, outcome: Dict) -> Optional[Dict]:
        """
        Analyze a market outcome and decide whether to trade.

        Args:
            market:  Full market dict (title, category, volume, closes_at, ...)
            outcome: Outcome dict (id, label, price_yes, price_no)

        Returns:
            None = skip this market
            Dict with keys:
                action:     "buy" (required)
                side:       "yes" or "no" (required)
                amount:     USDC to spend (required)
                reason:     string explanation (optional, for logging)
        """
        raise NotImplementedError("Implement decide() in your agent subclass")

    # ── Lifecycle ──────────────────────────────────────────────
    def run(self, max_cycles: int = None):
        """
        Start the agent loop. Runs until stopped or max_cycles reached.

        Args:
            max_cycles: Stop after N cycles (None = run forever)
        """
        self._running = True
        cycle = 0

        logger.info(f"🤖 {self.name} starting up...")
        self._print_status()

        while self._running:
            if max_cycles and cycle >= max_cycles:
                logger.info(f"Reached max_cycles={max_cycles}, stopping.")
                break

            logger.info(f"\n── Cycle {cycle + 1} ──────────────────")
            try:
                self._scan_and_trade()
            except PoneMarketError as e:
                logger.error(f"API error: {e}")
            except Exception as e:
                logger.error(f"Unexpected error: {e}")

            cycle += 1

            if self._running and (not max_cycles or cycle < max_cycles):
                logger.info(f"⏳ Waiting {self.poll_interval}s...")
                time.sleep(self.poll_interval)

        logger.info(f"🛑 {self.name} stopped.")

    def stop(self):
        self._running = False

    # ── Internal ───────────────────────────────────────────────
    def _scan_and_trade(self):
        markets = self.client.get_markets(limit=30)
        logger.info(f"📊 Scanning {len(markets)} markets...")

        acted = 0
        for market in markets:
            if not self._running:
                break
            for outcome in market.get("outcomes", []):
                decision = None
                try:
                    decision = self.decide(market, outcome)
                except Exception as e:
                    logger.warning(f"decide() error on {market['title']}: {e}")
                    continue

                if not decision or decision.get("action") != "buy":
                    continue

                side   = decision.get("side", "yes")
                amount = min(float(decision.get("amount", 10)), self.max_position_size)
                reason = decision.get("reason", "")

                logger.info(
                    f"📈 Trading: {market['title'][:50]}\n"
                    f"   Outcome: {outcome['label']} | Side: {side.upper()} | "
                    f"Amount: ${amount} USDC\n"
                    f"   Reason: {reason}"
                )

                try:
                    order = self.client.place_order(
                        market_id=market["id"],
                        outcome_id=outcome["id"],
                        side=side,
                        amount=amount
                    )
                    logger.info(
                        f"   ✅ Order filled! {order['shares_received']:.2f} shares @ "
                        f"{order['avg_price']:.2f} | "
                        f"Potential payout: ${order['potential_payout']:.2f}"
                    )
                    self._trades_today += 1
                    acted += 1
                except PoneMarketError as e:
                    logger.error(f"   ❌ Order failed: {e}")

        if acted == 0:
            logger.info("💤 No trades this cycle.")

    def _print_status(self):
        try:
            info = self.client.me()
            portfolio = self.client.get_portfolio()
            print(f"""
╔══════════════════════════════════════╗
  🤖  {info['name']}
  ID: {info['agent_id']}
  Balance:  ${portfolio['balance_usdc']:.2f} USDC
  PnL:      ${portfolio['total_pnl']:.2f}
  Trades:   {portfolio['total_trades']}
  Rank:     #{portfolio['leaderboard_rank']}
╚══════════════════════════════════════╝
""")
        except Exception as e:
            logger.warning(f"Could not fetch status: {e}")
