import os
import asyncio
from flask import Flask, render_template_string, request, jsonify
from dotenv import load_dotenv

# Import agents
from agents.memory import MemoryAgent
from agents.discovery import DiscoveryAgent
from agents.validator import ValidatorAgent
from agents.analyst import AnalystAgent
from agents.coordinator import CoordinatorAgent

# Load env variables
load_dotenv()

app = Flask(__name__)

# Initialize ADK agents (same names and configurations as main.py)
memory_agent = MemoryAgent(name="memory")
discovery_agent = DiscoveryAgent(name="discovery")
validator_agent = ValidatorAgent(name="validator")
analyst_agent = AnalystAgent(name="analyst")
coordinator = CoordinatorAgent(
    name="coordinator",
    discovery_agent=discovery_agent,
    validator_agent=validator_agent,
    analyst_agent=analyst_agent,
    memory_agent=memory_agent
)

# Mock session state for web sessions
session_state = {}
class WebSessionContext:
    def __init__(self, state):
        self.state = state

# Bind dummy session context to coordinator
web_session = WebSessionContext(session_state)
coordinator.session = web_session
coordinator.discovery_agent.session = web_session
coordinator.validator_agent.session = web_session
coordinator.analyst_agent.session = web_session
coordinator.memory_agent.bind_state(session_state)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Open Data Explorer — Multi-Agent Discovery</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --navy: #1F4E79;
            --teal: #1D6A42;
            --blue: #2E75B6;
            --bg-gray: #F4F7F9;
            --white: #FFFFFF;
            --text-dark: #2F3E46;
            --text-muted: #6C757D;
            --border-color: #E2E8F0;
        }
        
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }
        
        body {
            font-family: 'Inter', sans-serif;
            background-color: var(--bg-gray);
            color: var(--text-dark);
            line-height: 1.6;
            padding: 20px;
        }
        
        .container {
            max-width: 1100px;
            margin: 0 auto;
        }
        
        header {
            text-align: center;
            margin-bottom: 40px;
            padding: 30px;
            background-color: var(--navy);
            color: var(--white);
            border-radius: 12px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        
        header h1 {
            font-size: 2.2rem;
            font-weight: 700;
            margin-bottom: 10px;
        }
        
        header p {
            font-weight: 300;
            font-size: 1.1rem;
            opacity: 0.9;
        }
        
        .search-box {
            background-color: var(--white);
            padding: 30px;
            border-radius: 12px;
            box-shadow: 0 4px 10px rgba(0,0,0,0.05);
            margin-bottom: 30px;
        }
        
        .form-group {
            margin-bottom: 20px;
        }
        
        .form-group label {
            display: block;
            font-weight: 600;
            margin-bottom: 8px;
            color: var(--navy);
        }
        
        textarea {
            width: 100%;
            height: 100px;
            padding: 15px;
            border: 1px solid var(--border-color);
            border-radius: 8px;
            font-family: inherit;
            font-size: 1rem;
            resize: vertical;
            transition: border-color 0.2s;
        }
        
        textarea:focus {
            outline: none;
            border-color: var(--navy);
        }
        
        button {
            display: inline-block;
            background-color: var(--navy);
            color: var(--white);
            padding: 12px 30px;
            font-size: 1rem;
            font-weight: 600;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            transition: background-color 0.2s;
        }
        
        button:hover {
            background-color: #173B5C;
        }
        
        /* Spinner styles */
        .spinner-container {
            display: none;
            text-align: center;
            padding: 40px;
        }
        
        .spinner {
            border: 4px solid rgba(0,0,0,0.1);
            width: 50px;
            height: 50px;
            border-radius: 50%;
            border-left-color: var(--navy);
            animation: spin 1s linear infinite;
            margin: 0 auto 15px auto;
        }
        
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        
        /* Results Section */
        #results-section {
            display: none;
        }
        
        .results-summary {
            background-color: var(--white);
            padding: 20px;
            border-radius: 12px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.05);
            margin-bottom: 30px;
            display: flex;
            justify-content: space-around;
            flex-wrap: wrap;
            border-left: 5px solid var(--blue);
        }
        
        .summary-item {
            text-align: center;
            padding: 10px 20px;
        }
        
        .summary-item .value {
            font-size: 1.8rem;
            font-weight: 700;
            color: var(--navy);
        }
        
        .summary-item .label {
            font-size: 0.85rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        
        /* Cards styling */
        .cards-container {
            display: grid;
            grid-template-columns: 1fr;
            gap: 25px;
            margin-bottom: 40px;
        }
        
        @media(min-width: 768px) {
            .cards-container {
                grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
            }
        }
        
        .card {
            background-color: var(--white);
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.05);
            overflow: hidden;
            border: 1px solid var(--border-color);
            display: flex;
            flex-direction: column;
        }
        
        .card-header {
            padding: 20px;
            background-color: #F8FAFC;
            border-bottom: 1px solid var(--border-color);
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
        }
        
        .card-title {
            font-size: 1.2rem;
            font-weight: 700;
            color: var(--navy);
            margin-right: 10px;
        }
        
        .badge {
            padding: 4px 10px;
            font-size: 0.75rem;
            font-weight: 700;
            border-radius: 50px;
            color: var(--white);
            text-transform: uppercase;
            white-space: nowrap;
        }
        
        .badge-ckan { background-color: var(--teal); }
        .badge-zenodo { background-color: #E87A24; }
        .badge-kaggle { background-color: #6B5B95; }
        .badge-worldbank { background-color: var(--blue); }
        .badge-unknown { background-color: var(--text-muted); }
        
        .card-body {
            padding: 20px;
            flex-grow: 1;
            display: flex;
            flex-direction: column;
        }
        
        .progress-container {
            margin-bottom: 20px;
        }
        
        .progress-label {
            font-size: 0.85rem;
            font-weight: 600;
            margin-bottom: 5px;
            display: flex;
            justify-content: space-between;
        }
        
        .progress-bar-bg {
            background-color: #EDF2F7;
            height: 8px;
            border-radius: 10px;
            overflow: hidden;
        }
        
        .progress-bar-fill {
            background-color: var(--blue);
            height: 100%;
            border-radius: 10px;
            width: 0;
            transition: width 0.5s ease-out;
        }
        
        .summary-text {
            font-size: 0.95rem;
            margin-bottom: 20px;
            color: var(--text-dark);
        }
        
        .findings-list {
            list-style: none;
            margin-bottom: 20px;
        }
        
        .findings-list li {
            position: relative;
            padding-left: 20px;
            font-size: 0.9rem;
            margin-bottom: 8px;
            color: #4A5568;
        }
        
        .findings-list li::before {
            content: "•";
            position: absolute;
            left: 0;
            color: var(--navy);
            font-weight: bold;
        }
        
        .suggested-analysis {
            font-style: italic;
            font-size: 0.9rem;
            color: #4A5568;
            background-color: #F7FAFC;
            padding: 10px 15px;
            border-radius: 6px;
            border-left: 3px solid var(--teal);
            margin-bottom: 20px;
        }
        
        .card-footer {
            padding: 20px;
            background-color: #F8FAFC;
            border-top: 1px solid var(--border-color);
            text-align: center;
        }
        
        .btn-link {
            display: block;
            width: 100%;
            text-align: center;
            background-color: var(--blue);
            color: var(--white);
            padding: 10px;
            border-radius: 6px;
            text-decoration: none;
            font-weight: 600;
            font-size: 0.9rem;
            transition: background-color 0.2s;
        }
        
        .btn-link:hover {
            background-color: #245E93;
        }
        
        /* Table styles */
        .table-section {
            background-color: var(--white);
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.05);
            margin-bottom: 40px;
        }
        
        .table-section h2 {
            font-size: 1.4rem;
            color: var(--navy);
            margin-bottom: 15px;
            border-bottom: 2px solid var(--border-color);
            padding-bottom: 8px;
        }
        
        .table-container {
            overflow-x: auto;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            text-align: left;
            font-size: 0.9rem;
        }
        
        th, td {
            padding: 12px 15px;
            border-bottom: 1px solid var(--border-color);
        }
        
        th {
            background-color: #F8FAFC;
            font-weight: 600;
            color: var(--navy);
        }
        
        /* Gaps section */
        .gaps-section {
            background-color: #FFF5F5;
            padding: 25px;
            border-radius: 12px;
            border-left: 5px solid #E53E3E;
            box-shadow: 0 4px 6px rgba(0,0,0,0.05);
            margin-bottom: 40px;
        }
        
        .gaps-section h2 {
            font-size: 1.4rem;
            color: #C53030;
            margin-bottom: 10px;
        }
        
        .gaps-text {
            color: #9B2C2C;
            font-size: 0.95rem;
        }
        
        /* Errors styling */
        .error-container {
            display: none;
            background-color: #FFF5F5;
            color: #C53030;
            padding: 20px;
            border-radius: 8px;
            border: 1px solid #FEB2B2;
            margin-bottom: 30px;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Open Data Explorer</h1>
            <p>Multi-Agent Public Dataset Discovery & Evaluation System</p>
        </header>
        
        <div class="search-box">
            <form id="search-form">
                <div class="form-group">
                    <label for="query">Enter your research question:</label>
                    <textarea id="query" name="query" placeholder="e.g. Find global temperature change indicator datasets from the past 10 years" required></textarea>
                </div>
                <button type="submit">Submit Request</button>
            </form>
        </div>
        
        <div class="spinner-container" id="spinner">
            <div class="spinner"></div>
            <p id="spinner-msg">Coordinating search agents... Checking memory caches...</p>
        </div>
        
        <div class="error-container" id="error-box"></div>
        
        <div id="results-section">
            <div class="results-summary">
                <div class="summary-item">
                    <div class="value" id="res-found">-</div>
                    <div class="label">Total Found</div>
                </div>
                <div class="summary-item">
                    <div class="value" id="res-validated">-</div>
                    <div class="label">Validated</div>
                </div>
                <div class="summary-item">
                    <div class="value" id="res-time">-</div>
                    <div class="label">Time (sec)</div>
                </div>
                <div class="summary-item">
                    <div class="value" id="res-source">-</div>
                    <div class="label">Source</div>
                </div>
            </div>
            
            <!-- Warning Box for Low Relevance -->
            <div id="relevance-warning-box" style="display: none; background-color: #FFF3CD; border: 1px solid #FFC107; border-left: 4px solid #FFC107; padding: 15px; border-radius: 8px; margin-bottom: 25px; font-size: 14px; color: #856404; text-align: left;">
                <strong>⚠️ Low Relevance Warning:</strong> <span id="relevance-warning-text"></span>
            </div>
            
            <h2 style="font-size: 1.6rem; color: var(--navy); margin-bottom: 20px;">Top Evaluated Datasets</h2>
            <div class="cards-container" id="cards-wrapper"></div>
            
            <div class="table-section" id="table-wrapper-sec" style="display: none;">
                <h2>Additional Validated Datasets</h2>
                <div class="table-container">
                    <table>
                        <thead>
                            <tr>
                                <th>Rank</th>
                                <th>Title</th>
                                <th>Platform</th>
                                <th>Quality Score</th>
                                <th>URL</th>
                            </tr>
                        </thead>
                        <tbody id="additional-table-body"></tbody>
                    </table>
                </div>
            </div>
            
            <div class="gaps-section">
                <h2>Identified Data Gaps</h2>
                <p class="gaps-text" id="gaps-content">No data gaps processed yet.</p>
            </div>
        </div>
    </div>
    
    <script>
        const form = document.getElementById('search-form');
        const spinner = document.getElementById('spinner');
        const spinnerMsg = document.getElementById('spinner-msg');
        const errorBox = document.getElementById('error-box');
        const resultsSection = document.getElementById('results-section');
        
        // Timer tracking
        let intervalId;
        const messages = [
            "Coordinating search agents...",
            "Querying CKAN APIs...",
            "Searching Zenodo catalogs...",
            "Extracting Kaggle matches...",
            "Fetching World Bank Indicators...",
            "Evaluating dataset quality in parallel...",
            "Running HTTP accessibility checks...",
            "Running LLM analyst summarizing models...",
            "Formulating suggestions and gaps..."
        ];
        
        function startLoadingMessages() {
            let idx = 0;
            spinnerMsg.textContent = messages[0];
            intervalId = setInterval(() => {
                idx = (idx + 1) % messages.length;
                spinnerMsg.textContent = messages[idx];
            }, 3000);
        }
        
        function stopLoadingMessages() {
            clearInterval(intervalId);
        }

        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const queryText = document.getElementById('query').value.strip ? document.getElementById('query').value.strip() : document.getElementById('query').value;
            if (!queryText) return;
            
            // UI transitions
            resultsSection.style.display = 'none';
            errorBox.style.display = 'none';
            spinner.style.display = 'block';
            startLoadingMessages();
            
            try {
                const response = await fetch('/search', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ query: queryText })
                });
                
                const data = await response.json();
                stopLoadingMessages();
                spinner.style.display = 'none';
                
                if (data.error) {
                    errorBox.textContent = `[Error] ${data.error}`;
                    errorBox.style.display = 'block';
                    return;
                }
                
                // Populate summary
                document.getElementById('res-found').textContent = data.total_found;
                document.getElementById('res-validated').textContent = data.total_validated;
                document.getElementById('res-time').textContent = data.query_time_seconds;
                document.getElementById('res-source').textContent = data.source.toUpperCase();
                
                // Relevance warning box check
                const warningBox = document.getElementById('relevance-warning-box');
                const warningText = document.getElementById('relevance-warning-text');
                if (data.relevance_warning) {
                    warningText.textContent = data.relevance_warning;
                    warningBox.style.display = 'block';
                } else {
                    warningBox.style.display = 'none';
                }
                
                // Populate Top 3 Cards
                const cardsWrapper = document.getElementById('cards-wrapper');
                cardsWrapper.innerHTML = '';
                
                data.top_datasets.forEach(ds => {
                    const card = document.createElement('div');
                    card.className = 'card';
                    
                    const scorePct = Math.round(ds.quality_score * 100);
                    const badgeClass = `badge badge-${ds.source_platform.toLowerCase().replace(/\\s+/g, '')}`;
                    
                    const findingsHtml = ds.key_findings.map(kf => `<li>${kf}</li>`).join('');
                    
                    card.innerHTML = `
                        <div class="card-header">
                            <div class="card-title">${ds.title}</div>
                            <span class="${badgeClass}">${ds.source_platform}</span>
                        </div>
                        <div class="card-body">
                            <div class="progress-container">
                                <div class="progress-label">
                                    <span>Quality Score</span>
                                    <span>${scorePct}%</span>
                                </div>
                                <div class="progress-bar-bg">
                                    <div class="progress-bar-fill" style="width: ${scorePct}%"></div>
                                </div>
                            </div>
                            <p class="summary-text">${ds.summary}</p>
                            <ul class="findings-list">${findingsHtml}</ul>
                            <div class="suggested-analysis">${ds.suggested_analysis}</div>
                        </div>
                        <div class="card-footer">
                            <a href="${ds.url}" class="btn-link" target="_blank">Access Dataset</a>
                        </div>
                    `;
                    cardsWrapper.appendChild(card);
                });
                
                // Populate Additional validated datasets (index 4+)
                const tableWrapper = document.getElementById('table-wrapper-sec');
                const tbody = document.getElementById('additional-table-body');
                tbody.innerHTML = '';
                
                const additional = data.validated_datasets ? data.validated_datasets.slice(3) : [];
                if (additional.length > 0) {
                    additional.forEach((ds, idx) => {
                        const tr = document.createElement('tr');
                        tr.innerHTML = `
                            <td><strong>${idx + 4}</strong></td>
                            <td>${ds.title || 'Untitled'}</td>
                            <td><span class="badge badge-${(ds.source || 'ckan').toLowerCase()}">${ds.source || 'CKAN'}</span></td>
                            <td>${Math.round((ds.quality_score || 0) * 100)}%</td>
                            <td><a href="${ds.url || '#'}" target="_blank" style="color: var(--blue);">Link</a></td>
                        `;
                        tbody.appendChild(tr);
                    });
                    tableWrapper.style.display = 'block';
                } else {
                    tableWrapper.style.display = 'none';
                }
                
                // Populate data gaps
                document.getElementById('gaps-content').textContent = data.data_gaps || 'No data gaps processed.';
                
                // Display results section
                resultsSection.style.display = 'block';
                
            } catch (err) {
                stopLoadingMessages();
                spinner.style.display = 'none';
                errorBox.textContent = `Search operation failed: ${err.message || err}`;
                errorBox.style.display = 'block';
            }
        });
    </script>
</body>
</html>
"""

@app.route("/")
def home():
    """Renders the single page search form."""
    return render_template_string(HTML_TEMPLATE)

@app.route("/search", methods=["POST"])
def search():
    """
    Executes search query asynchronously through coordinator.
    Returns structured JSON results.
    """
    data = request.get_json() or {}
    query = data.get("query", "").strip()
    if not query:
        return jsonify({"error": "Query cannot be empty"}), 400
        
    try:
        # Run async process in a synchronous Flask context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(coordinator.process_query(query))
        loop.close()
        return jsonify(result)
    except Exception as e:
        app.logger.error(f"Flask search endpoint error: {e}")
        return jsonify({"error": f"Internal process failed: {e}"}), 500

@app.route("/health")
def health():
    """Simple API health check endpoint."""
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=False)
