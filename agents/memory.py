"""
Memory Agent and Memory tools.
Provides session-level caching and feedback storage using Google ADK state.
"""
import hashlib
import time
from google.adk.agents import Agent
from google.adk.tools import ToolContext
from utils.logger import get_logger

from typing import Optional
from pydantic import ConfigDict
from google.adk.agents import BaseAgent

logger = get_logger(__name__)

class MemoryAgent(BaseAgent):
    """
    MemoryAgent provides session-level caching for the multi-agent system.
    It integrates with the ADK session state to persist data.
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    state: Optional[dict] = None
    
    def model_post_init(self, __context):
        """
        Initializes the MemoryAgent and sets up state containers.
        """
        if self.state is None:
            self.state = {}
        self._init_structures()

    def bind_state(self, session_state: dict):
        """
        Binds a session state dictionary to this MemoryAgent.
        
        Args:
            session_state (dict): The active session state dictionary.
        """
        self.state = session_state
        self._init_structures()
        
    def _init_structures(self):
        """Initializes required state structures if not already present."""
        if "memory_cache" not in self.state:
            self.state["memory_cache"] = {}
        if "dataset_feedback" not in self.state:
            self.state["dataset_feedback"] = {}

    def generate_hash(self, query: str) -> str:
        """
        Creates a consistent SHA256 hash of the normalized query string.
        
        Args:
            query (str): The search query.
            
        Returns:
            str: Consistent SHA256 hex digest.
        """
        normalized = query.strip().lower()
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()

    def clear_expired(self):
        """
        Removes all entries in the cache that have passed their TTL.
        Called automatically on each store operation.
        """
        now = time.time()
        empty_hashes = []
        
        # Ensure we have state initialized
        if "memory_cache" not in self.state:
            self.state["memory_cache"] = {}
            
        for q_hash, cache_entry in list(self.state["memory_cache"].items()):
            for key in list(cache_entry.keys()):
                if cache_entry[key]["expires_at"] <= now:
                    del cache_entry[key]
            if not cache_entry:
                empty_hashes.append(q_hash)
                
        for q_hash in empty_hashes:
            del self.state["memory_cache"][q_hash]
            
        logger.info("Cleared expired cache entries.")

    def store(self, query_hash: str, results: dict):
        """
        Stores results with timestamp.
        TTL rules: discovery results = 7 days, validation = 1 day, analysis = 1 day.
        
        Args:
            query_hash (str): The cache key.
            results (dict): Dict containing the outputs to store.
        """
        self.clear_expired()
        
        if query_hash not in self.state["memory_cache"]:
            self.state["memory_cache"][query_hash] = {}
            
        now = time.time()
        cache_entry = self.state["memory_cache"][query_hash]
        
        # Support both raw keys and coordinator flow keys
        if "candidates" in results:
            cache_entry["discovery"] = {
                "data": results["candidates"],
                "expires_at": now + (7 * 24 * 60 * 60)
            }
        elif "discovery_results" in results:
            cache_entry["discovery"] = {
                "data": results["discovery_results"],
                "expires_at": now + (7 * 24 * 60 * 60)
            }
            
        if "validated" in results:
            cache_entry["validation"] = {
                "data": results["validated"],
                "expires_at": now + (1 * 24 * 60 * 60)
            }
        elif "validated_datasets" in results:
            cache_entry["validation"] = {
                "data": results["validated_datasets"],
                "expires_at": now + (1 * 24 * 60 * 60)
            }
            
        if "insights" in results:
            cache_entry["analysis"] = {
                "data": results["insights"],
                "expires_at": now + (1 * 24 * 60 * 60)
            }
        elif "analysis_results" in results:
            cache_entry["analysis"] = {
                "data": results["analysis_results"],
                "expires_at": now + (1 * 24 * 60 * 60)
            }
            
        if "data_gaps" in results:
            cache_entry["gaps"] = {
                "data": results["data_gaps"],
                "expires_at": now + (1 * 24 * 60 * 60)
            }
            
        logger.info(f"Stored caching results under hash: {query_hash}")

    def retrieve(self, query_hash: str) -> dict | None:
        """
        Returns cached results if within TTL.
        Returns None if expired or not found.
        
        Args:
            query_hash (str): The cache key.
            
        Returns:
            dict | None: The active cache data or None.
        """
        # Ensure we have state initialized
        if "memory_cache" not in self.state:
            self.state["memory_cache"] = {}
            
        if query_hash not in self.state["memory_cache"]:
            logger.info(f"Cache miss for hash: {query_hash}")
            return None
            
        now = time.time()
        cache_entry = self.state["memory_cache"][query_hash]
        retrieved = {}
        
        for key, ttl_key in [("discovery", "candidates"), 
                             ("validation", "validated"), 
                             ("analysis", "insights"),
                             ("gaps", "data_gaps")]:
            if key in cache_entry:
                if cache_entry[key]["expires_at"] > now:
                    retrieved[ttl_key] = cache_entry[key]["data"]
                else:
                    del cache_entry[key]
                    
        # Backward compatibility for old discovery_results keys
        if "candidates" in retrieved:
            retrieved["discovery_results"] = retrieved["candidates"]
        if "validated" in retrieved:
            retrieved["validated_datasets"] = retrieved["validated"]
        if "insights" in retrieved:
            retrieved["analysis_results"] = retrieved["insights"]
            
        if retrieved:
            logger.info(f"Cache hit for hash: {query_hash}")
            return retrieved
            
        logger.info(f"Cache miss (expired) for hash: {query_hash}")
        return None

    def feedback(self, dataset_id: str, rating: str):
        """
        Stores user feedback ("relevant" or "not_relevant") for a dataset.
        
        Args:
            dataset_id (str): Unique dataset identifier or URL.
            rating (str): Feedback rating.
        """
        self.state["dataset_feedback"][dataset_id] = rating
        logger.info(f"Stored user feedback: {dataset_id} marked as {rating}")

def check_cache(query: str, tool_context: ToolContext) -> dict:
    """
    Checks if query results are cached in memory.
    
    Args:
        query: The search query to check.
        
    Returns:
        dict: Cache status details.
    """
    memory = MemoryAgent(tool_context.state)
    q_hash = memory.generate_hash(query)
    cached = memory.retrieve(q_hash)
    
    if cached:
        tool_context.state["discovery_results"] = cached.get("discovery_results")
        tool_context.state["validated_datasets"] = cached.get("validated_datasets")
        tool_context.state["analysis_results"] = cached.get("analysis_results")
        tool_context.state["cache_hit"] = True
        tool_context.state["query_hash"] = q_hash
        return {
            "status": "hit",
            "query_hash": q_hash,
            "cached_results": cached
        }
        
    tool_context.state["cache_hit"] = False
    tool_context.state["query_hash"] = q_hash
    return {"status": "miss", "query_hash": q_hash}

def store_cache(query_hash: str, tool_context: ToolContext) -> dict:
    """
    Stores accumulated workflow results into session cache.
    
    Args:
        query_hash: The SHA256 query hash used as the key.
        
    Returns:
        dict: Status of the store operation.
    """
    memory = MemoryAgent(tool_context.state)
    
    results = {}
    if "discovery_results" in tool_context.state:
        results["discovery_results"] = tool_context.state["discovery_results"]
    if "validated_datasets" in tool_context.state:
        results["validated_datasets"] = tool_context.state["validated_datasets"]
    if "analysis_results" in tool_context.state:
        results["analysis_results"] = tool_context.state["analysis_results"]
        
    memory.store(query_hash, results)
    return {"status": "success"}

def submit_feedback(dataset_id: str, rating: str, tool_context: ToolContext) -> dict:
    """
    Stores user feedback ('relevant' or 'not_relevant') for a specific dataset.
    
    Args:
        dataset_id: Unique identifier/URL of the dataset.
        rating: Rating, either 'relevant' or 'not_relevant'.
        
    Returns:
        dict: Status of feedback submit.
    """
    if rating not in ["relevant", "not_relevant"]:
        return {"status": "error", "message": "Rating must be 'relevant' or 'not_relevant'."}
        
    memory = MemoryAgent(tool_context.state)
    memory.feedback(dataset_id, rating)
    return {"status": "success", "message": f"Feedback registered for {dataset_id}"}

# Memory Check Agent
memory_check_agent = Agent(
    name="memory_check",
    model="gemini-flash-latest",
    instruction=(
        "You are the Memory Check agent. Review the user's latest query in the conversation history.\n"
        "First, use the check_cache tool with the user's query to see if we have cached results.\n"
        "If it is a cache hit, extract the cached discovery results, validated datasets, "
        "and analysis results, and output the analysis summary to the user.\n"
        "If it is a cache miss, extract the main research topic from the user's query and output it.\n"
        "Always output the query_hash returned by the check_cache tool."
    ),
    output_key="research_topic",
    tools=[check_cache],
)

# Memory Store Agent
memory_store_agent = Agent(
    name="memory_store",
    model="gemini-flash-latest",
    instruction=(
        "You are the Memory Store agent. The analysis of the datasets is complete.\n"
        "If cache_hit is True (from {cache_hit}), do not store anything. Just output the final analysis results: {analysis_results}.\n"
        "Otherwise (cache_hit is False), you MUST call the store_cache tool using the query_hash '{query_hash}' "
        "to save the results for future reference. Once stored, present the final analysis results to the user."
    ),
    output_key="final_output",
    tools=[store_cache, submit_feedback],
)
