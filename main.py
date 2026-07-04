"""
Open Data Explorer - Main entry point.
Launches the interactive CLI interface to query the multi-agent Explorer system.
"""
import sys
import asyncio
from dotenv import load_dotenv

# Import utilities
from utils.logger import get_logger

# Import Agent classes
from agents.memory import MemoryAgent
from agents.discovery import DiscoveryAgent
from agents.validator import ValidatorAgent
from agents.analyst import AnalystAgent
from agents.coordinator import CoordinatorAgent

logger = get_logger(__name__)

# Mock Session class to bridge CLI loop with ADK session requirements
class MockSession:
    """Mock ADK Session for passing session state context to sub-agents."""
    def __init__(self, state: dict):
        self.state = state

async def run_cli_loop():
    """Starts the CLI loop for querying Open Data Explorer."""
    logger.info("Initializing multi-agent discovery workflow...")
    
    # 1. Load environment variables
    load_dotenv()
    
    # 2. Initialize all agents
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
    
    # Persistent session state dict across iterations
    session_state = {}
    session_context = MockSession(session_state)
    
    # Bind context to coordinator and sub-agents
    coordinator.session = session_context
    coordinator.discovery_agent.session = session_context
    coordinator.validator_agent.session = session_context
    coordinator.analyst_agent.session = session_context
    coordinator.memory_agent.bind_state(session_state)
    
    print("\n" + "="*70)
    print("      Open Data Explorer — Multi-Agent Dataset Discovery")
    print("="*70)
    print("Ask research questions to search CKAN, Zenodo, Kaggle, and World Bank.")
    print("Type 'quit' or 'exit' to close.")
    print("-"*70 + "\n")
    
    while True:
        try:
            query = input("Enter your research question (or 'quit' to exit): ").strip()
            if not query:
                continue
                
            if query.lower() in ["quit", "exit"]:
                print("Exiting Open Data Explorer. Goodbye!")
                break
                
            print("\nAnalyzing query and executing fresh pipeline...")
            
            # Process query
            results = await coordinator.process_query(query)
            
            # Display errors if any
            if "error" in results:
                print(f"\n[Error] {results['error']}")
                print("Suggestions:")
                for sugg in results.get("suggestions", []):
                    print(f" - {sugg}")
                print("\n" + "-"*70 + "\n")
                continue
                
            # Print formatted results
            print("\n" + "="*70)
            print(f"Query: '{results['query']}'")
            print(f"Source: {results['source'].upper()}")
            print(f"Found {results['total_found']} datasets across 4 platforms")
            print(f"{results['total_validated']} datasets pass quality threshold (>= 0.60)")
            print("="*70)
            
            print("\nTop datasets:")
            for ds in results.get("top_datasets", []):
                print(f"\n[{ds['rank']}] {ds['title']}")
                print(f"    Platform: {ds['source_platform']} | Quality Score: {ds['quality_score']}")
                print(f"    URL: {ds['url']}")
                print(f"    Summary: {ds['summary']}")
                print("    Key Findings:")
                for kf in ds.get("key_findings", []):
                    print(f"      * {kf}")
                print(f"    Suggested Analysis: {ds['suggested_analysis']}")
                
            # Additional validated datasets (4 through N)
            additional = results.get("validated_datasets", [])[3:]
            if additional:
                print("\n" + "-"*70)
                print("Additional validated datasets:")
                for idx, ds in enumerate(additional, 4):
                    url = (
                        ds.get("url") or 
                        ds.get("link") or 
                        ds.get("html_url") or 
                        ds.get("download_url") or 
                        "URL not available"
                    )
                    print(f"\n[{idx}] {ds.get('title')}")
                    print(f"    Platform: {ds.get('source')} | Quality Score: {ds.get('quality_score')}")
                    print(f"    URL: {url}")
                
            print("\n" + "-"*70)
            print("Identified Data Gaps:")
            print(results.get("data_gaps", "No gaps identified."))
            print(f"\nQuery time: {results['query_time_seconds']} seconds")
            print("="*70 + "\n")
            
        except KeyboardInterrupt:
            print("\nExiting Open Data Explorer. Goodbye!")
            break
        except Exception as e:
            logger.error(f"Execution failed: {e}")
            print("\n[Error] Something went wrong. Check logs for details.\n")

if __name__ == "__main__":
    # Flush output immediately for clean printing in terminal
    sys.stdout.reconfigure(line_buffering=True)
    asyncio.run(run_cli_loop())
