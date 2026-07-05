# Open Data Explorer

**AI Agents Discovering, Validating & Synthesizing Insights from Fragmented Public Datasets**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Google ADK](https://img.shields.io/badge/Google-ADK-4285F4.svg)](https://cloud.google.com/docs/agents)
[![Antigravity 2.0](https://img.shields.io/badge/Built%20with-Antigravity%202.0-FF6B35.svg)](https://antigravity.ai)
[![Gemini 2.5 Flash](https://img.shields.io/badge/LLM-Gemini%202.5%20Flash-34A853.svg)](https://ai.google.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

> Kaggle AI Agents Capstone Project — Track: **Agents for Good**

---

## What It Does

Researchers, journalists, and policy analysts waste 30–60 minutes per project manually searching for public datasets across 10+ fragmented platforms. Open Data Explorer solves this with a five-agent AI system that takes a natural language research question and returns ranked, validated, AI-summarized datasets in under 35 seconds.

```
Query: "Which countries are failing their Paris Agreement renewable energy targets?"

→ Found 30 datasets across 4 platforms
→ 26 pass quality threshold (≥ 0.60)
→ Top result: Quality Score 1.0 | All EU countries + UK | 2000–2024
→ AI summary + key findings + suggested analysis
→ Query time: 34.3 seconds
```

---

## Architecture

Five specialized agents orchestrated by Google ADK's SequentialAgent:

```
User Query
    ↓
COORDINATOR AGENT  ←──── MEMORY AGENT (cache hit: <2 sec)
    ↓                          ↑
    ├─→ DISCOVERY AGENT ───────┤
    │   (CKAN · Zenodo ·       │
    │    Kaggle · World Bank)  │
    │                          │
    ├─→ VALIDATOR AGENT ───────┤
    │   (quality scoring)      │
    │                          │
    └─→ ANALYST AGENT ─────────┘
        (Gemini 2.5 Flash)
            ↓
    Structured Response
```

| Agent | Role | Key Capability |
|---|---|---|
| Coordinator | Orchestrates the pipeline | Session management, cache checks, synthesis |
| Discovery | Searches 4 platforms | CKAN, Zenodo, Kaggle, World Bank |
| Validator | Scores dataset quality | Metadata, freshness, coverage, accessibility |
| Analyst | Generates AI insights | Gemini 2.5 Flash summaries + gap analysis |
| Memory | Session caching | 7-day discovery TTL, 24-hour analysis TTL |

---

## Quick Start

### 1. Clone and Install

```bash
git clone https://github.com/nigamnishi/open-data-explorer.git
cd open-data-explorer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure API Keys

```bash
cp .env.example .env
# Edit .env with your keys
```

| Key | Where to Get It |
|---|---|
| `GEMINI_API_KEY` | [aistudio.google.com](https://aistudio.google.com) → Get API Key |
| `KAGGLE_USERNAME` + `KAGGLE_KEY` | [kaggle.com/settings](https://kaggle.com/settings) → API |
| `ZENODO_API_TOKEN` | [zenodo.org/account/settings/applications](https://zenodo.org/account/settings/applications) |

### 3. Run

**Browser interface (recommended for demo):**
```bash
python3 app.py
# Open http://localhost:5000
```

**Terminal interface:**
```bash
python3 main.py
```

---

## Example Queries

```
Which countries are failing their Paris Agreement renewable energy targets?

Find datasets on crop yield collapse driven by extreme weather in South Asia and Africa

What datasets track job displacement from AI adoption across manufacturing economies since 2020?

Public health indicators showing COVID-19 impact on healthcare access in developing countries
```

---

## Project Structure

```
open-data-explorer/
├── agents/
│   ├── coordinator.py     # SequentialAgent orchestrator
│   ├── discovery.py       # Multi-platform dataset search
│   ├── validator.py       # Quality scoring (0.0–1.0)
│   ├── analyst.py         # Gemini 2.5 Flash insight generation
│   └── memory.py          # TTL-based session caching
├── mcp_servers/
│   ├── ckan_mcp.py        # data.gov + open.canada.ca
│   ├── zenodo_mcp.py      # Zenodo academic repository
│   ├── kaggle_mcp.py      # Kaggle community datasets
│   └── worldbank_mcp.py   # World Bank indicators
├── utils/
│   ├── config.py
│   └── logger.py
├── app.py                 # Flask web interface
├── main.py                # Rich terminal CLI
├── security_scan.py       # Automated security checklist
├── .semgrep.yml           # Static analysis rules
├── .bandit.yml            # Python vulnerability scanning
├── .pre-commit-config.yaml
├── Dockerfile
└── requirements.txt
```

---

## Validator Quality Scoring

| Dimension | Weight | How It's Scored |
|---|---|---|
| Metadata Completeness | 30% | +0.25 each: title, description, URL, last_updated |
| Data Freshness | 25% | 1.0 (≤6mo) → 0.75 (≤1yr) → 0.5 (≤2yr) → 0.25 (≤5yr) |
| Coverage Estimate | 25% | Geographic + temporal keywords, description length |
| Accessibility | 20% | HTTP HEAD check: 1.0 reachable, 0.5 error, 0.0 missing |

Datasets scoring ≥ 0.60 are passed to the Analyst Agent.

---

## Course Concepts Demonstrated

| Concept | Where |
|---|---|
| **Multi-agent system (ADK)** | `agents/` — 5 agents with SequentialAgent |
| **MCP Server integration** | `mcp_servers/` — 4 platform wrappers |
| **Antigravity 2.0** | All agents scaffolded with 10 Antigravity prompts (in video) |
| **Long-term memory** | `agents/memory.py` — ADK session state, TTL 7d/24h |
| **Security features** | `security_scan.py`, `.semgrep.yml`, `.bandit.yml`, pre-commit |
| **Deployability** | Flask + Dockerfile + /health endpoint + Cloud Run ready |

---

## Security

```bash
python3 security_scan.py          # 20+ automated checks
semgrep --config .semgrep.yml .   # Static analysis
bandit -r . -c .bandit.yml        # Vulnerability scan
pre-commit install                # Git hooks
```

---

## Deployment

```bash
# Docker
docker build -t open-data-explorer .
docker run -p 5000:5000 --env-file .env open-data-explorer

# Google Cloud Run
gcloud run deploy open-data-explorer --source . --region us-central1 --allow-unauthenticated
```

Health check: `GET /health` → `{"status": "ok"}`

---

## Performance

| Metric | Result |
|---|---|
| Fresh query (full pipeline) | ~34 seconds |
| Cached query (Memory Agent) | < 2 seconds |
| Datasets per query | Up to 30 across 4 platforms |
| Concurrent URL checks | 10 workers (ThreadPoolExecutor) |

---

## Built With

[Google ADK](https://cloud.google.com/docs/agents) · [Antigravity 2.0](https://antigravity.ai) · [Gemini 2.5 Flash](https://ai.google.dev) · [Flask](https://flask.palletsprojects.com) · [Rich](https://rich.readthedocs.io)

---

*Kaggle AI Agents Capstone 2026 — Agents for Good*

---

## Known Limitations

The Discovery Agent uses **keyword matching** against dataset titles and descriptions. This works well for broad, well-documented topics but has limitations with highly specific events or niche terminology.

| Query Type | Works Well | Workaround Needed |
|---|---|---|
| Broad topics | Renewable energy, climate, health, agriculture | — |
| Multi-country | Global or regional datasets | — |
| Specific events | "Demonetization of Indian Rupee" | Rephrase as "India monetary policy GDP cash 2016" |
| Niche terms | Country-specific policy decisions | Use broader topic + country + year |

**Built-in warning:** When average relevance score of top results falls below 0.35, the web interface displays an amber warning suggesting query rephrasing.

**Planned for v2:** Semantic query expansion via Gemini — automatically rewrites niche queries into broader dataset-findable terms before searching all four platforms.
