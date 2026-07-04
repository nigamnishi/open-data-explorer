# Open Data Explorer

Open Data Explorer is an intelligent, multi-agent AI system built using the Google Agent Development Kit (ADK) and Python. It translates natural language research questions into lists of validated, quality-scored datasets retrieved dynamically from public data platforms including CKAN, Zenodo, Kaggle, and the World Bank. The system automates the metadata search, deduplicates entries based on string similarity, filters them using weighted quality parameters, generates analytical summaries with the Gemini API, and applies session-persistent memory caching for subsequent lookups.

## Architecture

The system coordinates specialized agents to search, validate, analyze, and cache data discovery tasks:

1.  **Coordinator Agent ([agents/coordinator.py](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/coordinator.py))**: The central orchestrator that manages context propagation, monitors execution timing, runs caching checks, and maps the sub-agent pipeline flow.
2.  **Memory Agent ([agents/memory.py](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/memory.py))**: Handles session-level caching (storing discovery, validation, and analysis results with distinct TTL configurations) and logs user relevancy feedback.
3.  **Discovery Agent ([agents/discovery.py](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/discovery.py))**: Extracts search keywords from queries, executes multisource platform requests via MCP bindings, removes duplicates with $>80\%$ string similarity, and ranks candidate datasets.
4.  **Validator Agent ([agents/validator.py](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/validator.py))**: Assesses dataset quality in parallel using a weighted metric (completeness, recency, coverage, and reachability HEAD checks) and applies feedback penalties.
5.  **Analyst Agent ([agents/analyst.py](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/analyst.py))**: Enriches the top datasets with LLM-generated summaries, key scope findings, analytical recommendations, and assesses gaps collectively.

## Setup

1.  **Clone the Repository**:
    ```bash
    git clone https://github.com/[username]/open-data-explorer.git
    cd open-data-explorer
    ```
2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```
3.  **Configure Environment Variables**:
    Copy the sample environment file and add your credentials:
    ```bash
    cp .env.example .env
    ```
    *Open `.env` and fill in your `GEMINI_API_KEY`, `KAGGLE_USERNAME`, and `KAGGLE_KEY`.*
4.  **Run the CLI Application**:
    ```bash
    python main.py
    ```

## Example Query & Output

### Query
`Enter your research question (or 'quit' to exit): global CO2 emissions`

### Expected Output
```text
======================================================================
Query: 'global CO2 emissions'
Source: FRESH
Found 15 datasets across 4 platforms
3 datasets pass quality threshold (>= 0.60)
======================================================================

Top datasets:

[1] Global CO2 Emissions and Historical Trends (1750-2023)
    Platform: Kaggle | Quality Score: 0.875
    URL: https://www.kaggle.com/datasets/sudalairajkumar/historical-co2-emissions
    Summary: This dataset contains global carbon dioxide emissions from fossil fuels and industry spanning 1750 to 2023. It is relevant for analyzing historical climate trends and correlates industrialization events with atmospheric CO2 rises.
    Key Findings:
      * Coverage scope: Global coverage (all major industrial countries)
      * Time span: Annual records from 1750 to 2023
      * Data type: Measurements (million metric tons of CO2)
    Suggested Analysis: Correlate with historical global temperature anomalies to model warming sensitivities.

...

----------------------------------------------------------------------
Identified Data Gaps:
Geographic gaps exist for developing nations in Sub-Saharan Africa which lack granular regional reporting. Temporal gaps occur prior to 1850 where records are reconstructed using ice core proxy data rather than direct measurements.

Query time: 4.821 seconds
======================================================================
```

## Course Concepts

| Concept | Where demonstrated |
|---|---|
| **Multi-agent system** | [agents/](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/) folder — 5 specialized agents collaborating on search, validation, analysis, caching, and orchestration. |
| **MCP integration** | [mcp_servers/](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/mcp_servers/) — 4 separate platform wrappers extending capabilities via Model Context Protocol tools. |
| **Antigravity** | Built using Antigravity 2.0 IDE agent pair programming environment. |
| **Long-term memory** | [agents/memory.py](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/agents/memory.py) — session-state cache lookup containing TTL expiration (up to 7 days) and user dataset ratings. |
| **Security** | [.env](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/.env.example) for loading secret API keys, sanitizing search terms, and validating external URL endpoints safely. |
| **Deployability** | Contained and packaged via a dedicated Dockerfile. |

## Deployment

A standard [Dockerfile](file:///Users/nishi/Documents/Kaggle Google Agentic AI Course/Capstone Project/open-data-explorer/Dockerfile) is included for containerized deployments:

```dockerfile
# Use the official Python image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Install system requirements
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install python modules
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the source code
COPY . .

# Expose main entry point execution
CMD ["python", "main.py"]
```

Build and run via Docker:
```bash
docker build -t open-data-explorer .
docker run -it --env-file .env open-data-explorer
```

## GitHub Repository
GitHub Repository Placeholder: `https://github.com/[username]/open-data-explorer`
