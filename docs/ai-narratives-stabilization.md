# AI Narratives Stabilization — Production Ready

## Goal
Make LangGraph-powered narratives (Focus Analysis, Weekly Report, Holdings Analysis) reliable, grounded, high-quality, and safe for production testing and staged rollout.

## What was delivered

### 1. Enhanced `grounded_narrator.py`
- Stronger system prompt with explicit non-advice rules
- Defense-in-depth post-filter for residual advisory language
- Clear logging of fallbacks
- Soft-fail philosophy preserved (product never breaks when LLM is down)

### 2. New `focus_analysis.py` graph (primary Focus Analysis path)
Multi-step production graph:
1. Fetch price history
2. Compute technical signals + stock regime + sentiment
3. Add valuation + market regime context
4. Optional portfolio impact (when account_id supplied)
5. Build structured facts
6. Generate high-quality grounded narrative (LLM) with deterministic fallback
7. Return narrative + badges + confidence + explicit limitations

### 3. Updated router
- New endpoint: `POST /ai/graphs/focus-analysis`
- Clearer error messages (no raw "Not Found" for users)
- Same research / Lab gating as other analysis endpoints

### 4. State schemas extended
- `FocusAnalysisState` added with confidence, limitations, structured_facts, etc.

## How to enable for testing

In the deployment environment (or `.env`):

```bash
ENABLE_LANGGRAPH_GRAPHS=true
ANTHROPIC_API_KEY=sk-ant-...
```

Restart the backend. The graphs router will be mounted.

### Recommended test sequence
1. Call `POST /ai/graphs/focus-analysis` with `{ "symbol": "AAPL" }` (or any liquid name with price history).
2. Call the same with an `account_id` that holds the symbol to see portfolio context.
3. Call `POST /ai/graphs/weekly-report` with a real account that has positions.
4. Verify fallback path by temporarily unsetting `ANTHROPIC_API_KEY` — should still return a high-quality deterministic narrative.

## Quality & Safety Guarantees
- All narratives are grounded on computed numbers.
- Explicit limitations section is always present on Focus Analysis.
- Deterministic fallback is always available.
- Advisory language is forbidden both in prompts and via post-filter.
- Feature remains off by default (`ENABLE_LANGGRAPH_GRAPHS=false`).

## Next steps after testing
- Wire frontend Focus Analysis UI to the new `/ai/graphs/focus-analysis` endpoint.
- Add online evaluation sampling (LLM-as-judge + human review queue).
- Consider multi-model router (Claude primary + fallback models).
- Progressive unlock of Core Signals on Mini plan once narratives are stable.

## Branch
`feature/stabilize-ai-narratives-v2`
