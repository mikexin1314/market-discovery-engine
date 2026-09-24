# Market Discovery Engine

## Project boundaries

1. Upstream `AI Scenario Map V0.1` is frozen.
2. Do not modify or reimplement the upstream project.
3. Market Discovery starts from AI Scenarios in `ai_scenarios.json`.
4. Keep Hypothesis and Evidence separate.
5. LLM output is not Market Evidence.
6. Pricing evidence is not Payment evidence.
7. Adoption evidence is not Payment evidence.
8. A product or category transaction is not evidence of payment for an Exact Feature.
9. Preserve Contradicting Evidence.
10. Insufficient Evidence is a valid result.

## Engineering rules

1. Schema First.
2. Evidence Rules First.
3. Persist Before Stage Transition.
4. V0.1 does not include complex Multi-Agent systems, Opportunity Score, or large-scale platform scraping.
5. The current development stage is `M1 — Evidence Core`.
