# Market Research Agent — Tavily Integration
**AI Engineering Portfolio | Autonomous Research Agent**

An autonomous competitor research agent using the **Tavily** search API. Same bounded research loop and normalization pipeline as the Keenable variant, adapted for Tavily's search response format and ranking methodology.

---

## Architecture

```
Competitor List
      │
      ▼
  [Research Planner]      ← generate search intents per competitor:
      │                      pricing, features, market_position, news
      │
      ▼
  [Search Loop]           ← bounded iteration (max 12 API calls)
      │
      ├── [Tavily Search]    ← Tavily API query
      │         │
      │         ▼
      │   [URL Validator]    ← reject private IPs, invalid schemes
      │         │
      │         ▼
      │   [Response           ← normalize Tavily response format
      │    Normalizer]           to standard competitive analysis schema
      │         │
      │         ▼
      │   [Freshness Check]  ← filter by date cutoff
      │
      ▼ (until all intents covered or budget exhausted)
      │
  [Report Generator]      ← merge findings per competitor
      │
      ▼
   Competitive Analysis Report (JSON)
```

---

## Keenable vs Tavily Comparison

| Feature | Keenable Variant | Tavily Variant |
|---|---|---|
| Search Provider | Keenable API | Tavily API |
| Response Format | Keenable schema | Tavily schema |
| Normalization | Keenable adapter | Tavily adapter |
| Core Pipeline | Identical | Identical |

The core research loop, URL validation, budget control, and report generation are shared. Only the search adapter and response normalization differ.

---

## Setup & Usage

```bash
python -B market_research.py research data/demo.json
python -B market_research.py evaluate
python -B -m unittest discover -s tests -v
```
