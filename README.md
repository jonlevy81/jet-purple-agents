# JetPurple Revenue & Pricing Agent — Local Launcher

Runnable implementation of the Revenue & Pricing Agent spec (v1.0) on the
Claude Agent SDK, wired to the seat-inventory model calibrated to the
Feb-2026 investor deck and stress-tested against the Jan-2024 financials.

## Quick start
1. Python 3.10+ required.
2. `pip install -r requirements.txt`
3. `export ANTHROPIC_API_KEY=sk-ant-...`   (from https://platform.claude.com)
4. `python run_agents.py`            — base plan conditions
   `python run_agents.py farewar`    — TATL fare war
   `python run_agents.py soft`       — transcon demand softness
   `python run_agents.py peak`       — holiday peak

## What happens
The agent reads the model state, reasons about yield vs the $361.1M plan,
and acts: published-ladder fare moves and through-traffic caps execute
autonomously; any below-ladder discount hits a hard approval gate in your
terminal — you approve or reject as revenue manager. The gate lives in the
tool code, not the prompt, exactly as the spec requires.

After each pass you get an interactive `revenue-manager>` prompt: give the
agent instructions ("stress the Jan-2024 cost basis", "defend the TATL fare
war without discounting") or `quit`.

## Files
- `run_agents.py` — agent loop, tools, approval gate
- `model.py`      — calibrated seat-inventory + P&L model (both cost bases)
- `../jetpurple-revenue-agent-spec.md` — the governing spec

## Production notes
This launcher is the seed of the production agent: swap `model.py` reads
for live reservation-system data, replace the terminal gate with your
approval-queue service, and add the audit log per the spec. Docs:
https://platform.claude.com/docs/en/agent-sdk/overview
