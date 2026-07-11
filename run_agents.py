"""JetPurple Revenue & Pricing Agent — local launcher (Claude Agent SDK).

Usage:
  export ANTHROPIC_API_KEY=sk-ant-...
  python run_agents.py                     # base plan conditions
  python run_agents.py farewar             # TATL fare war scenario
  python run_agents.py soft | peak         # other scenarios

You play the revenue manager: the agent reads state and moves fares/caps
autonomously; discounts and capacity changes stop at YOUR terminal for
approval — the gate is enforced in the tool, not the prompt.
"""
import asyncio, json, sys
from claude_agent_sdk import (ClaudeSDKClient, ClaudeAgentOptions, tool,
                              create_sdk_mcp_server, AssistantMessage, TextBlock)
from model import RevenueModel

MODEL = RevenueModel()

SCENARIOS = {
    "base":    ("Base plan conditions", {}),
    "farewar": ("TATL fare war — competitor cuts J fares 15%", {"NYLON": 0.82, "LALON": 0.9}),
    "soft":    ("Transcon softness — premium demand −12%", {"NYLAX": 0.88}),
    "peak":    ("Holiday peak — demand +22%", {"NYLAX": 1.22, "NYLON": 1.22, "LALON": 1.22}),
}

SYSTEM = """You are JetPurple's Revenue & Pricing Agent (see revenue-agent spec v1.0).
All-suites B737 ops: BUR<->EWR (deck BELF 63%) and EWR<->BQH (deck BELF 59%);
LA<->London through pax occupy a seat on BOTH legs. 2027 plan: revenue $361.06M,
EBITDA $170.49M, NI $111.4M. Elasticity ~ -0.85.
Rules: (1) read_state before acting; (2) set_fares/set_through_cap are autonomous
within published bands; (3) any below-ladder discount MUST go through
propose_discount, which requires live human approval; (4) never change capacity —
recommend it in text only; (5) apply the displacement rule: cap through traffic
when both legs are constrained and the through fare is below the sum of blended
locals. Always finish with a concise yield assessment vs plan."""

def _ok(payload): return {"content": [{"type": "text", "text": json.dumps(payload)}]}

@tool("read_state", "Read full revenue model state (fares, LFs, spill, P&L vs plan)", {})
async def read_state(args): return _ok(MODEL.state())

@tool("set_fares", "Set class fares for a route (published-ladder move, autonomous)",
      {"route": str, "first": float, "business": float})
async def set_fares(args):
    r = args["route"].lower()
    if "lon" in r or "tatl" in r or "bqh" in r:
        MODEL.fares["FA"], MODEL.fares["JA"] = args["first"], args["business"]
    else:
        MODEL.fares["FT"], MODEL.fares["JT"] = args["first"], args["business"]
    print(f"\n  [tool] fares set on {args['route']}: F ${args['first']:,.0f} / J ${args['business']:,.0f}")
    return _ok(MODEL.state())

@tool("set_through_cap", "Cap LA-London through inventory (annual pax). Autonomous displacement control.",
      {"max_annual_pax": int, "rationale": str})
async def set_through_cap(args):
    MODEL.through_cap = args["max_annual_pax"]
    print(f"\n  [tool] through cap set: {args['max_annual_pax']:,}/yr — {args['rationale']}")
    return _ok(MODEL.state())

@tool("propose_discount", "Below-ladder discount. GATED: blocks for live human approval.",
      {"stream": str, "discount_pct": float, "seats": int, "justification": str})
async def propose_discount(args):
    print(f"\n  ⚠ APPROVAL GATE — discount proposal")
    print(f"    {args['stream']}: {args['discount_pct']}% off, {args['seats']} seats")
    print(f"    Justification: {args['justification']}")
    ans = input("    Approve? [y/N] ").strip().lower()
    if ans == "y":
        print("    ✓ approved by revenue manager")
        return _ok({"status": "approved", **args})
    print("    ✗ rejected")
    return _ok({"status": "rejected_by_human", **args})

async def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "base"
    label, mult = SCENARIOS.get(key, SCENARIOS["base"])
    MODEL.demand_mult.update(mult)
    print(f"\nJetPurple Revenue Agent — scenario: {label}\n" + "=" * 60)

    server = create_sdk_mcp_server(name="rm", version="1.0.0",
        tools=[read_state, set_fares, set_through_cap, propose_discount])
    options = ClaudeAgentOptions(
        system_prompt=SYSTEM,
        mcp_servers={"rm": server},
        allowed_tools=["mcp__rm__read_state", "mcp__rm__set_fares",
                       "mcp__rm__set_through_cap", "mcp__rm__propose_discount"],
    )
    async with ClaudeSDKClient(options=options) as client:
        prompt = (f"Market scenario: {label}. Assess the yield position vs the 2027 plan "
                  "and act with your tools where justified.")
        while True:
            await client.query(prompt)
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print("\n" + block.text)
            prompt = input("\nrevenue-manager> (instruction, or 'quit') ").strip()
            if prompt.lower() in ("quit", "exit", "q", ""):
                break

if __name__ == "__main__":
    asyncio.run(main())
