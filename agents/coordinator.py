"""
Coordinator Agent.
Orchestrates the entire multi-agent query exploration pipeline, from cache checking
and discovery to validation, analysis, and storing in memory.
"""
import time
import json
from typing import AsyncGenerator, Optional, Any
from pydantic import ConfigDict
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event

# Import agents
from .discovery import DiscoveryAgent
from .validator import ValidatorAgent
from .analyst import AnalystAgent
from .memory import MemoryAgent
from utils.logger import get_logger

logger = get_logger(__name__)

class CoordinatorAgent(BaseAgent):
    """
    CoordinatorAgent orchestrates the discovery, validation, analysis, and caching
    of datasets based on research questions.
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    discovery_agent: Optional[Any] = None
    validator_agent: Optional[Any] = None
    analyst_agent: Optional[Any] = None
    memory_agent: Optional[Any] = None
    session: Optional[Any] = None

    async def process_query(self, query: str) -> dict:
        """
        Orchestrates the fresh exploration flow or returns cached entries.
        
        Args:
            query (str): User research question.
            
        Returns:
            dict: Structured final response output.
        """
        start_time = time.time()
        
        # 1. Generate query hash
        query_hash = self.memory_agent.generate_hash(query)
        logger.info(f"Coordinator processing query '{query}' with hash '{query_hash}'")
        
        # 2. Check memory cache
        cached = self.memory_agent.retrieve(query_hash)
        if cached:
            elapsed = time.time() - start_time
            logger.info(f"Coordinator: Cache hit for query '{query}'")
            
            top_datasets = []
            for rank, ds in enumerate(cached.get("insights", []), 1):
                url = (
                    ds.get("url") or 
                    ds.get("link") or 
                    ds.get("html_url") or 
                    ds.get("download_url") or 
                    "URL not available"
                )
                top_datasets.append({
                    "rank": rank,
                    "title": ds.get("title"),
                    "source_platform": ds.get("source"),
                    "url": url,
                    "quality_score": ds.get("quality_score"),
                    "summary": ds.get("summary"),
                    "key_findings": ds.get("key_findings"),
                    "suggested_analysis": ds.get("suggested_analysis")
                })
                
            mapped_validated = []
            for ds in cached.get("validated", []):
                url = (
                    ds.get("url") or 
                    ds.get("link") or 
                    ds.get("html_url") or 
                    ds.get("download_url") or 
                    "URL not available"
                )
                item = ds.copy()
                item["url"] = url
                mapped_validated.append(item)
                
            relevance_scores = [ds.get("relevance_score", 0.0) for ds in cached.get("insights", [])[:3]]
            avg_relevance = sum(relevance_scores) / len(relevance_scores) if relevance_scores else 0.0
            relevance_warning = None
            if avg_relevance < 0.35:
                relevance_warning = (
                    "Results may not directly match your query. "
                    "The system uses keyword matching, so highly specific "
                    "events or niche terminology may return partial matches. "
                    "Try rephrasing with broader terms — for example, "
                    "instead of 'demonetization of Indian Rupee', "
                    "try 'India monetary policy GDP cash economy 2016'."
                )
                
            return {
                "query": query,
                "total_found": len(cached.get("candidates", [])),
                "total_validated": len(cached.get("validated", [])),
                "source": "cache",
                "top_datasets": top_datasets,
                "validated_datasets": mapped_validated,
                "data_gaps": cached.get("data_gaps", "No gaps data cached."),
                "query_time_seconds": round(elapsed, 3),
                "note": "Results from cache",
                "relevance_warning": relevance_warning
            }

        # 3. Fresh pipeline
        logger.info("Coordinator starting fresh search and analysis pipeline.")
        
        # 4. Discovery
        candidates = self.discovery_agent.search(query)
        if not candidates:
            elapsed = time.time() - start_time
            logger.info("Discovery returned 0 candidates. Returning early.")
            return {
                "error": "No datasets found",
                "suggestions": [
                    "Try using broader keywords (e.g. 'population' instead of 'rural populations in 2020')",
                    "Verify your spelling of specific countries or indicators",
                    "Try combining indicator names with geographic levels (e.g., 'climate global')"
                ],
                "query_time_seconds": round(elapsed, 3)
            }
            
        # 5. Validation
        validated = self.validator_agent.validate(candidates)
        if not validated:
            logger.warning("No datasets passed quality score threshold >= 0.60. Retrying with lowered threshold.")
            # Retry with top 5 by relevance_score and threshold of 0.0 to guarantee some results
            top_5 = candidates[:5]
            validated = self.validator_agent.validate(top_5, threshold=0.0)
            
        # 6. Analysis
        insights = self.analyst_agent.analyze(validated[:3], query)
        gaps = self.analyst_agent.identify_gaps(insights)
        
        # 7. Store to memory
        self.memory_agent.store(query_hash, {
            "candidates": candidates,
            "validated": validated,
            "insights": insights,
            "data_gaps": gaps
        })
        
        # 8. Return structured response
        elapsed = time.time() - start_time
        top_datasets = []
        for rank, ds in enumerate(insights, 1):
            url = (
                ds.get("url") or 
                ds.get("link") or 
                ds.get("html_url") or 
                ds.get("download_url") or 
                "URL not available"
            )
            top_datasets.append({
                "rank": rank,
                "title": ds.get("title"),
                "source_platform": ds.get("source"),
                "url": url,
                "quality_score": ds.get("quality_score"),
                "summary": ds.get("summary"),
                "key_findings": ds.get("key_findings"),
                "suggested_analysis": ds.get("suggested_analysis")
            })
            
        mapped_validated = []
        for ds in validated:
            url = (
                ds.get("url") or 
                ds.get("link") or 
                ds.get("html_url") or 
                ds.get("download_url") or 
                "URL not available"
            )
            item = ds.copy()
            item["url"] = url
            mapped_validated.append(item)
            
        relevance_scores = [ds.get("relevance_score", 0.0) for ds in validated[:3]]
        avg_relevance = sum(relevance_scores) / len(relevance_scores) if relevance_scores else 0.0
        relevance_warning = None
        if avg_relevance < 0.35:
            relevance_warning = (
                "Results may not directly match your query. "
                "The system uses keyword matching, so highly specific "
                "events or niche terminology may return partial matches. "
                "Try rephrasing with broader terms — for example, "
                "instead of 'demonetization of Indian Rupee', "
                "try 'India monetary policy GDP cash economy 2016'."
            )
            
        return {
            "query": query,
            "total_found": len(candidates),
            "total_validated": len(validated),
            "source": "fresh",
            "top_datasets": top_datasets,
            "validated_datasets": mapped_validated,
            "data_gaps": gaps,
            "query_time_seconds": round(elapsed, 3),
            "relevance_warning": relevance_warning
        }

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Executes the agent logic within the ADK runner pipeline.
        
        Args:
            ctx (InvocationContext): Invocation context.
            
        Yields:
            Event: JSON formatted final response.
        """
        # Bind session to ensure context propagation
        self.session = ctx.session
        self.discovery_agent.session = ctx.session
        self.validator_agent.session = ctx.session
        self.analyst_agent.session = ctx.session
        self.memory_agent.bind_state(ctx.session.state)
        
        query = ctx.session.events[-1].content if ctx.session.events else ""
        
        try:
            result = await self.process_query(query)
            # Store final output in state
            ctx.session.state["coordinator_output"] = result
            
            yield Event(
                author=self.name,
                content=json.dumps(result, indent=2)
            )
        finally:
            if hasattr(self, "session"):
                del self.session
            if hasattr(self.discovery_agent, "session"):
                del self.discovery_agent.session
            if hasattr(self.validator_agent, "session"):
                del self.validator_agent.session
            if hasattr(self.analyst_agent, "session"):
                del self.analyst_agent.session


