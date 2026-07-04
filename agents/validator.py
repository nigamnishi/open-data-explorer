"""
Validator Agent.
Evaluates dataset metadata completeness, freshness, coverage, and accessibility 
to score and validate datasets using Google ADK.
"""
import re
from datetime import datetime
from typing import AsyncGenerator, Optional, Any
from pydantic import ConfigDict
import concurrent.futures
import httpx
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from utils.logger import get_logger

logger = get_logger(__name__)

# Keywords for coverage estimation
LOCATION_KEYWORDS = {
    "country", "countries", "nation", "national", "region", "regional", 
    "global", "world", "worldwide", "international", "state", "states", 
    "province", "city", "cities", "county", "local", "district"
}
TIME_KEYWORDS = {
    "year", "years", "annual", "annually", "month", "months", "monthly", 
    "week", "weekly", "day", "daily", "time", "series", "temporal", 
    "period", "duration", "decade"
}

class ValidatorAgent(BaseAgent):
    """
    ValidatorAgent assesses candidate datasets and assigns a quality score.
    Filters out low-quality candidates (score < 0.60).
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)
    session: Optional[Any] = None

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

    def _check_accessibility(self, url: str) -> float:
        """
        Checks the accessibility of a single URL using HTTP HEAD.
        
        Args:
            url (str): The dataset URL to test.
            
        Returns:
            float: 1.0 if reachable, 0.5 if unreachable, 0.0 if empty.
        """
        if not url:
            return 0.0
        try:
            logger.info(f"Checking URL reachability (HEAD): {url}")
            with httpx.Client(timeout=5.0) as client:
                response = client.head(url, follow_redirects=True)
            if response.status_code < 400:
                return 1.0
            return 0.5
        except Exception as e:
            logger.warning(f"URL unreachable or error during HEAD request: {e}")
            return 0.5

    def validate(self, candidates: list[dict], threshold: float = 0.60) -> list[dict]:
        """
        Evaluates and scores candidate datasets in parallel.
        
        Args:
            candidates (list[dict]): Extracted dataset candidates from Discovery agent.
            threshold (float): Minimum quality score required to pass validation.
            
        Returns:
            list[dict]: High-quality datasets sorted descending by quality score.
        """
        # Read user feedback from ADK session state
        feedback_data = {}
        if hasattr(self, "session") and self.session:
            feedback_data = self.session.state.get("dataset_feedback", {})
            
        # Pre-fetch accessibility scores concurrently
        urls = [candidate.get("url") for candidate in candidates]
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            # executor.map preserves input list order
            accessibility_scores = list(executor.map(self._check_accessibility, urls))
            
        validated = []
        ref_date = datetime(2026, 7, 4)
        
        for idx, candidate in enumerate(candidates):
            # 1. Metadata completeness (30% weight)
            comp = 0.0
            if candidate.get("title"):
                comp += 0.25
            if candidate.get("description"):
                comp += 0.25
            url = candidate.get("url")
            if url:
                comp += 0.25
            lu = candidate.get("last_updated")
            if lu and lu != "unknown":
                comp += 0.25
                
            # 2. Data Freshness (25% weight)
            fresh = 0.1
            dt = self._parse_date(lu)
            if dt:
                delta_days = (ref_date - dt).days
                if delta_days >= 0:
                    if delta_days <= 180:
                        fresh = 1.0
                    elif delta_days <= 365:
                        fresh = 0.75
                    elif delta_days <= 730:
                        fresh = 0.5
                    elif delta_days <= 1825:
                        fresh = 0.25
                        
            # 3. Coverage Estimate (25% weight)
            cov = 0.0
            desc = (candidate.get("description") or "").lower()
            desc_words = set(re.sub(r'[^\w\s]', '', desc).split())
            
            if desc_words & LOCATION_KEYWORDS:
                cov += 0.5
            if desc_words & TIME_KEYWORDS:
                cov += 0.3
            if len(desc) > 100:
                cov += 0.2
                
            # 4. Accessibility Score (20% weight)
            access = accessibility_scores[idx]
                    
            # Compute raw score
            quality_score = (
                0.30 * comp +
                0.25 * fresh +
                0.25 * cov +
                0.20 * access
            )
            
            # Apply user feedback penalty (deprioritize irrelevant datasets by 3 points out of 10, i.e. 0.3)
            feedback_applied = False
            title = candidate.get("title", "")
            if (url and feedback_data.get(url) == "not_relevant") or (title and feedback_data.get(title) == "not_relevant"):
                logger.info(f"Applying negative feedback penalty (-0.30) to dataset: '{title}'")
                quality_score = max(0.0, quality_score - 0.30)
                feedback_applied = True
                    
            if quality_score >= threshold:
                scored_candidate = candidate.copy()
                scored_candidate["quality_score"] = round(quality_score, 3)
                scored_candidate["quality_breakdown"] = {
                    "metadata_completeness": round(comp, 2),
                    "data_freshness": round(fresh, 2),
                    "coverage_estimate": round(cov, 2),
                    "accessibility_score": round(access, 2),
                    "feedback_applied": feedback_applied
                }
                validated.append(scored_candidate)
            else:
                logger.info(f"Filtered out dataset '{candidate.get('title')}' with score {quality_score:.3f}")
                
        # Sort by quality score descending
        validated.sort(key=lambda x: x["quality_score"], reverse=True)
        return validated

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
            logger.info("Validator Agent: Bypassing validation due to cache hit.")
            yield Event(author=self.name, content="[Bypassed due to cache hit]")
            return

        candidates = ctx.session.state.get("discovery_results", [])
        
        # Expose current session for validate method
        self.session = ctx.session
        try:
            logger.info(f"Validator Agent: Validating {len(candidates)} candidate datasets.")
            validated_results = self.validate(candidates)
        finally:
            if hasattr(self, "session"):
                del self.session
        
        # Save to state
        ctx.session.state["validated_datasets"] = validated_results
        
        yield Event(
            author=self.name,
            content=f"Validated {len(validated_results)} datasets out of {len(candidates)} candidates."
        )

