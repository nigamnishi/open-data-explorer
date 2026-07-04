"""
Discovery Agent.
Searches multiple public data platforms (CKAN, Zenodo, Kaggle, World Bank)
and returns ranked, scored candidate datasets using Google ADK.
"""
import sys
import re
import difflib
from datetime import datetime
from typing import AsyncGenerator, Optional, List, Any
from pydantic import ConfigDict
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.adk.tools import FunctionTool

# Import wrappers
from mcp_servers.ckan_mcp import CKANMCPServer
from mcp_servers.zenodo_mcp import ZenodoMCPServer
from mcp_servers.kaggle_mcp import KaggleMCPServer
from mcp_servers.worldbank_mcp import WorldBankMCPServer
from utils.logger import get_logger

logger = get_logger(__name__)

# Stopwords for keyword extraction
STOPWORDS = {
    "the", "a", "in", "of", "and", "for", "to", "on", "with", "about", 
    "is", "are", "dataset", "data", "search", "find", "query", "question", 
    "how", "what", "where", "why", "who", "which", "an"
}

# Module-level tool bindings for Google ADK
def ckan_search_binding(query: str, max_results: int = 20) -> list:
    """Tool to search CKAN API."""
    return CKANMCPServer().search(query, max_results)

def zenodo_search_binding(query: str, max_results: int = 20) -> list:
    """Tool to search Zenodo API."""
    return ZenodoMCPServer().search(query, max_results)

def kaggle_search_binding(query: str, max_results: int = 20) -> list:
    """Tool to search Kaggle API."""
    return KaggleMCPServer().search(query, max_results)

def worldbank_search_binding(query: str, max_results: int = 20) -> list:
    """Tool to search World Bank API."""
    return WorldBankMCPServer().search(query, max_results)

class DiscoveryAgent(BaseAgent):
    """
    DiscoveryAgent searches CKAN, Zenodo, Kaggle, and World Bank,
    aggregates results, deduplicates, scores by relevance, and returns the top 30.
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    ckan: Optional[Any] = None
    zenodo: Optional[Any] = None
    kaggle: Optional[Any] = None
    worldbank: Optional[Any] = None
    tools: Optional[List[Any]] = None
    session: Optional[Any] = None
    
    def model_post_init(self, __context):
        """
        Initializes the DiscoveryAgent with wrapper instances and ADK tool bindings.
        """
        self.ckan = CKANMCPServer()
        self.zenodo = ZenodoMCPServer()
        self.kaggle = KaggleMCPServer()
        self.worldbank = WorldBankMCPServer()
        
        # Tools exposed by the Discovery Agent
        self.tools = [
            FunctionTool(ckan_search_binding),
            FunctionTool(zenodo_search_binding),
            FunctionTool(kaggle_search_binding),
            FunctionTool(worldbank_search_binding)
        ]

    def _parse_date(self, date_str: str) -> datetime | None:
        """
        Parses a date string into a datetime object.
        
        Args:
            date_str (str): Input date string.
            
        Returns:
            datetime | None: Parsed datetime or None.
        """
        if not date_str or not isinstance(date_str, str):
            return None
        date_str = date_str.strip()
        date_str = re.sub(r'[\+\-]\d{2}:?\d{2}$', '', date_str) # Strip offset
        date_str = date_str.replace('Z', '')
        
        for fmt in (
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
        ):
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        return None

    def search(self, query: str, filters: dict = None) -> list[dict]:
        """
        Search all 4 APIs, aggregate, deduplicate, score, and return top 30.
        
        Args:
            query (str): Natural language query.
            filters (dict): Optional search filters (not used in default logic).
            
        Returns:
            list[dict]: Deduplicated and scored datasets.
        """
        # 1. Extract keywords
        clean_query = re.sub(r'[^\w\s]', '', query.lower())
        words = clean_query.split()
        keywords = [w for w in words if w not in STOPWORDS and len(w) > 1]
        if not keywords:
            keywords = words
            
        logger.info(f"Extracted search keywords: {keywords}")

        # 2. Search all 4 APIs
        ckan_res = self.ckan.search(query, max_results=20)
        logger.info(f"CKAN search returned {len(ckan_res)} results.")
        
        zenodo_res = self.zenodo.search(query, max_results=20)
        logger.info(f"Zenodo search returned {len(zenodo_res)} results.")
        
        kaggle_res = self.kaggle.search(query, max_results=20)
        logger.info(f"Kaggle search returned {len(kaggle_res)} results.")
        
        worldbank_res = self.worldbank.search(query, max_results=20)
        logger.info(f"World Bank search returned {len(worldbank_res)} results.")

        # 3. Aggregate results
        aggregated = []
        for item in (ckan_res + zenodo_res + kaggle_res + worldbank_res):
            last_updated = item.get("last_updated") or item.get("last_modified") or item.get("published") or "unknown"
            fmt = item.get("format") or item.get("size") or "unknown"
            
            aggregated.append({
                "title": item.get("title") or "Untitled Dataset",
                "url": item.get("url") or "",
                "description": item.get("description") or "",
                "source": item.get("source") or "unknown",
                "last_updated": last_updated,
                "format": fmt,
                "relevance_score": 0.0
            })
            
        total_before = len(aggregated)
        logger.info(f"Aggregated total candidates: {total_before}")

        # 4. Remove duplicates (title similarity > 80%)
        deduplicated = []
        for candidate in aggregated:
            title = candidate["title"].lower()
            is_dup = False
            for dup in deduplicated:
                sim = difflib.SequenceMatcher(None, title, dup["title"].lower()).ratio()
                if sim > 0.80:
                    is_dup = True
                    break
            if not is_dup:
                deduplicated.append(candidate)
                
        total_after = len(deduplicated)
        logger.info(f"Deduplicated total candidates from {total_before} to {total_after}")

        # 5. Score each result
        ref_date = datetime(2026, 7, 4) # Current reference time
        
        for candidate in deduplicated:
            # Base Score
            title_desc = f"{candidate['title']} {candidate['description']}".lower()
            matches = 0
            if keywords:
                for kw in keywords:
                    if kw in title_desc:
                        matches += 1
                base_score = matches / len(keywords)
            else:
                base_score = 0.0
                
            # Recency Boost
            boost = 0.0
            dt = self._parse_date(candidate["last_updated"])
            if dt:
                delta_days = (ref_date - dt).days
                if delta_days >= 0:
                    if delta_days <= 180:
                        boost = 0.1
                    elif delta_days <= 365:
                        boost = 0.05
                        
            candidate["relevance_score"] = round(base_score + boost, 3)

        # 6. Sort by relevance descending
        deduplicated.sort(key=lambda x: x["relevance_score"], reverse=True)

        # 7. Return top 30
        return deduplicated[:30]

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Executes the agent logic within the ADK runner pipeline.
        
        Args:
            ctx (InvocationContext): The invocation context.
            
        Yields:
            Event: Progress or result event.
        """
        cache_hit = ctx.session.state.get("cache_hit", False)
        if cache_hit:
            logger.info("Discovery Agent: Bypassing search due to cache hit.")
            yield Event(author=self.name, content="[Bypassed due to cache hit]")
            return

        query = ctx.session.state.get("research_topic")
        if not query:
            # Fallback to the latest message in context
            query = ctx.session.events[-1].content if ctx.session.events else ""
            
        logger.info(f"Discovery Agent: Executing search for '{query}'")
        results = self.search(query)
        
        # Save to state
        ctx.session.state["discovery_results"] = results
        
        yield Event(
            author=self.name,
            content=f"Successfully discovered and ranked {len(results)} candidate datasets."
        )

