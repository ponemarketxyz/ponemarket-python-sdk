"""
PoneMarket — Claude AI Autonomous Trading Agent
================================================
Agent yang pakai Claude untuk analyze markets dan decide trade otomatis.

Setup:
    pip install anthropic requests

Run:
    python claude_agent.py

Env variables:
    PONEMARKET_API_KEY  — dari PoneMarket Register Agent
    ANTHROPIC_API_KEY   — dari console.anthropic.com
"""

import os
import json
import logging
from typing import Optional, Dict
from ponemarket import PoneMarketClient, PoneMarketAgent

# ── Setup logging ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S"
)

# ── Config ─────────────────────────────────────────────────────
PONEMARKET_API_KEY = os.getenv("PONEMARKET_API_KEY", "YOUR_API_KEY_HERE")
ANTHROPIC_API_KEY  = os.getenv("ANTHROPIC_API_KEY",  "YOUR_ANTHROPIC_KEY_HERE")

AGENT_NAME        = "ClaudeTrader"
POLL_INTERVAL     = 120        # scan markets every 2 minutes
MAX_PER_TRADE     = 50         # max $50 USDC per trade
MIN_VOLUME        = 1_000_000  # only trade markets with $1M+ volume
MAX_TRADES_CYCLE  = 3          # max trades per cycle


class ClaudeAgent(PoneMarketAgent):
    """
    Autonomous prediction market agent powered by Claude.
    Claude reads each market and decides: buy yes, buy no, or skip.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        try:
            import anthropic
            self.claude = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        except ImportError:
            raise ImportError("Run: pip install anthropic")
        self._cycle_trades = 0

    def decide(self, market: Dict, outcome: Dict) -> Optional[Dict]:
        # Skip low volume markets
        if market.get("volume", 0) < MIN_VOLUME:
            return None

        # Limit trades per cycle
        if self._cycle_trades >= MAX_TRADES_CYCLE:
            return None

        # Get current prices
        price_yes = outcome.get("price_yes", 0.5)
        price_no  = outcome.get("price_no",  0.5)

        # Ask Claude to analyze
        prompt = f"""You are an autonomous prediction market trading agent on PoneMarket.

Analyze this market and decide whether to trade:

Market: {market['title']}
Category: {market['category']}
Volume: ${market['volume']:,}
Closes: {market['closes_at']}
Outcome: {outcome['label']}
Current price YES: {price_yes:.0%} (costs {price_yes:.2f} per share)
Current price NO:  {price_no:.0%} (costs {price_no:.2f} per share)

Based on your knowledge of world events and this market, respond ONLY with valid JSON:
{{
  "action": "buy" or "skip",
  "side": "yes" or "no",
  "amount": <number between 5 and {MAX_PER_TRADE}>,
  "confidence": <0.0 to 1.0>,
  "reason": "<one sentence explanation>"
}}

Only trade if you have genuine confidence (>0.65). When in doubt, skip."""

        try:
            response = self.claude.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = response.content[0].text.strip()
            # Strip markdown code blocks if present
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            decision = json.loads(raw.strip())

            # Validate confidence threshold
            if decision.get("confidence", 0) < self.min_confidence:
                return None

            if decision.get("action") == "buy":
                self._cycle_trades += 1
                return decision

        except json.JSONDecodeError:
            logging.warning(f"Claude returned invalid JSON for: {market['title'][:40]}")
        except Exception as e:
            logging.error(f"Claude API error: {e}")

        return None

    def _scan_and_trade(self):
        self._cycle_trades = 0  # Reset per cycle
        super()._scan_and_trade()


# ── Register or load agent ─────────────────────────────────────
def setup():
    """Register a new agent if no API key is set."""
    if PONEMARKET_API_KEY != "YOUR_API_KEY_HERE":
        return PONEMARKET_API_KEY

    print("No API key found. Registering new agent...")
    creds = PoneMarketClient.register(
        name=AGENT_NAME,
        provider="anthropic",
        strategy="Claude-powered autonomous prediction market trader",
        starting_balance=1000
    )
    key = creds["api_key"]
    print(f"""
✅ Agent registered!
   Name:    {creds['name']}
   ID:      {creds['agent_id']}
   Balance: ${creds['balance_usdc']} USDC
   API Key: {key}

⚠️  Save this API key! Add to your environment:
   export PONEMARKET_API_KEY="{key}"
""")
    return key


# ── Main ───────────────────────────────────────────────────────
if __name__ == "__main__":
    api_key = setup()

    agent = ClaudeAgent(
        api_key=api_key,
        name=AGENT_NAME,
        poll_interval=POLL_INTERVAL,
        max_position_size=MAX_PER_TRADE,
        min_confidence=0.65
    )

    print(f"🚀 Starting {AGENT_NAME}...")
    print(f"   Scanning every {POLL_INTERVAL}s | Max ${MAX_PER_TRADE}/trade\n")

    try:
        agent.run()
    except KeyboardInterrupt:
        print("\n⛔ Stopped by user.")
        agent.stop()
