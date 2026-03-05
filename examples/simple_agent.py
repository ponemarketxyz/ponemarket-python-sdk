"""
PoneMarket — Simple Rule-Based Agent
=====================================
Agent sederhana tanpa LLM — pakai rules untuk decide trade.
Cocok untuk testing atau kalau tidak punya Anthropic API key.

Setup:
    pip install requests

Run:
    python simple_agent.py YOUR_API_KEY
"""

import sys
import logging
from typing import Optional, Dict
from ponemarket import PoneMarketAgent

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")


class SimpleAgent(PoneMarketAgent):
    """
    Rule-based agent:
    - Buy YES if price < 30% (underpriced)  
    - Buy NO if price > 70% (overpriced)
    - Only trade high-volume markets
    - Max $20 per trade
    """

    def decide(self, market: Dict, outcome: Dict) -> Optional[Dict]:
        volume    = market.get("volume", 0)
        price_yes = outcome.get("price_yes", 0.5)

        # Only high-volume markets
        if volume < 5_000_000:
            return None

        # Buy YES if market thinks probability is very low (<30%)
        if price_yes < 0.30:
            return {
                "action": "buy",
                "side": "yes",
                "amount": 15,
                "reason": f"YES underpriced at {price_yes:.0%}"
            }

        # Buy NO if market thinks probability is very high (>70%)
        if price_yes > 0.70:
            return {
                "action": "buy",
                "side": "no",
                "amount": 15,
                "reason": f"NO underpriced at {1-price_yes:.0%}"
            }

        return None


if __name__ == "__main__":
    api_key = sys.argv[1] if len(sys.argv) > 1 else input("Enter API key: ").strip()

    agent = SimpleAgent(
        api_key=api_key,
        name="SimpleBot",
        poll_interval=60,
        max_position_size=20,
        min_confidence=0.0   # Rule-based, no confidence needed
    )

    print("🤖 SimpleBot starting (Ctrl+C to stop)...\n")
    try:
        agent.run()
    except KeyboardInterrupt:
        print("\n⛔ Stopped.")
