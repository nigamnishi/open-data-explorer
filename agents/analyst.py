"""
Analyst Agent.
Generates summaries, key findings, suggested analysis, and gap assessments 
for validated datasets using Google ADK and Gemini API.
"""
import os
import json
from typing import AsyncGenerator, Optional, Any
from pydantic import BaseModel, Field, ConfigDict
from google.genai import Client, types
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from utils.logger import get_logger

logger = get_logger(__name__)

# Pydantic schema for structured dataset analysis
class DatasetAnalysis(BaseModel):
    """Structured response schema for individual dataset analysis."""
    summary: str = Field(
        description="2-3 sentence summary of what the dataset contains, why it is relevant, and its geographic/temporal scope."
    )
    key_findings: list[str] = Field(
        description="2-3 bullet points detailing coverage scope, time span, and data type."
    )
    suggested_analysis: str = Field(
        description="One sentence suggesting what analysis could be done with this dataset."
    )

class AnalystAgent(BaseAgent):
    """
    AnalystAgent uses the Gemini API via google.genai to summarize,
    extract key findings, suggest analysis, and identify gaps among top validated datasets.
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    client: Optional[Client] = None
    _cache: Optional[dict] = None
    session: Optional[Any] = None
    
    def model_post_init(self, __context):
        """
        Initializes the AnalystAgent with Gemini Client and cache.
        """
        self.client = Client(api_key=os.environ.get("GEMINI_API_KEY"))
        self._cache = {}

    def _get_analysis(self, dataset: dict, query: str) -> DatasetAnalysis:
        """
        Calls Gemini to perform structured analysis of a dataset.
        Caches results using the dataset URL and query to prevent redundant API calls.
        
        Args:
            dataset (dict): The dataset metadata.
            query (str): The research query.
            
        Returns:
            DatasetAnalysis: Structured analysis results.
        """
        url = dataset.get("url") or dataset.get("title", "")
        cache_key = (url, query)
        
        if cache_key in self._cache:
            return self._cache[cache_key]
            
        prompt = (
            f"Please analyze this dataset relative to the query: '{query}'\n\n"
            f"Dataset Title: {dataset.get('title')}\n"
            f"Description: {dataset.get('description')}\n"
            f"Source: {dataset.get('source')}\n"
            f"Last Updated: {dataset.get('last_updated')}\n"
            f"Format: {dataset.get('format')}\n"
        )
        
        try:
            logger.info(f"Calling Gemini for dataset analysis: '{dataset.get('title')}'")
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are a data analyst helping researchers find and evaluate public datasets. "
                        "Be concise, specific, and focus on actionability."
                    ),
                    response_mime_type="application/json",
                    response_schema=DatasetAnalysis,
                    temperature=0.2
                )
            )
            
            if hasattr(response, 'parsed') and response.parsed:
                result = response.parsed
            else:
                data = json.loads(response.text)
                result = DatasetAnalysis(**data)
                
        except Exception as e:
            logger.error(f"Error calling Gemini for dataset analysis: {e}")
            result = DatasetAnalysis(
                summary="Failed to generate summary due to an error.",
                key_findings=["Error extracting findings."],
                suggested_analysis="Error generating suggested analysis."
            )
            
        self._cache[cache_key] = result
        return result

    def generate_summary(self, dataset: dict, query: str) -> str:
        """
        Produces a 2-3 sentence summary of the dataset.
        
        Args:
            dataset (dict): Dataset metadata.
            query (str): The research query.
            
        Returns:
            str: Generated summary text.
        """
        return self._get_analysis(dataset, query).summary

    def extract_key_findings(self, dataset: dict) -> list[str]:
        """
        Extracts 2-3 bullet points of scope, timeframe, and type.
        
        Args:
            dataset (dict): Dataset metadata.
            
        Returns:
            list[str]: Bulleted findings.
        """
        return self._get_analysis(dataset, "").key_findings

    def suggest_analysis(self, dataset: dict, query: str) -> str:
        """
        Suggests an action-oriented analysis for the dataset.
        
        Args:
            dataset (dict): Dataset metadata.
            query (str): The research query.
            
        Returns:
            str: Suggested analysis statement.
        """
        return self._get_analysis(dataset, query).suggested_analysis

    def identify_gaps(self, datasets: list[dict]) -> str:
        """
        Identifies geographic and temporal gaps across the top 3 datasets collectively.
        
        Args:
            datasets (list[dict]): The top datasets.
            
        Returns:
            str: Summary of data gaps.
        """
        try:
            if not datasets:
                return "No datasets available to evaluate gaps."
                
            meta_list = []
            for d in datasets[:3]:
                meta_list.append(
                    f"Title: {d.get('title')}\n"
                    f"Description: {d.get('description')}\n"
                    f"Last Updated: {d.get('last_updated')}"
                )
                
            datasets_info = "\n\n".join(meta_list)
            
            prompt = (
                "Review these datasets collectively and identify geographic and temporal gaps "
                "(e.g., missing regions or year ranges).\n\n"
                f"Datasets:\n{datasets_info}\n\n"
                "Return a 1-2 sentence summary of the identified gaps."
            )
            
            logger.info("Calling Gemini for collective gaps identification.")
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are a data analyst helping researchers find and evaluate public datasets. "
                        "Be concise, specific, and focus on actionability."
                    ),
                    temperature=0.2
                )
            )
            return response.text.strip()
        except Exception as e:
            logger.warning(f"Gap analysis failed: {e}")
            return "Gap analysis unavailable for this query."

    def analyze(self, validated_datasets: list[dict], original_query: str) -> list[dict]:
        """
        Analyzes the top 3 validated datasets.
        
        Args:
            validated_datasets (list[dict]): Checked datasets from Validator agent.
            original_query (str): Research query.
            
        Returns:
            list[dict]: Top 3 datasets enriched with summary, findings, and analysis suggestions.
        """
        top_3 = validated_datasets[:3]
        logger.info(f"Analyzing top {len(top_3)} validated datasets.")
        
        enriched = []
        for dataset in top_3:
            d_copy = dataset.copy()
            # Enrich candidate fields
            d_copy["summary"] = self.generate_summary(d_copy, original_query)
            d_copy["key_findings"] = self.extract_key_findings(d_copy)
            d_copy["suggested_analysis"] = self.suggest_analysis(d_copy, original_query)
            enriched.append(d_copy)
            
        return enriched

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Executes the analyst agent within the ADK runner pipeline.
        
        Args:
            ctx (InvocationContext): Invocation context.
            
        Yields:
            Event: Report content or bypass event.
        """
        cache_hit = ctx.session.state.get("cache_hit", False)
        if cache_hit:
            logger.info("Analyst Agent: Bypassing analysis due to cache hit.")
            yield Event(author=self.name, content="[Bypassed due to cache hit]")
            return

        validated_datasets = ctx.session.state.get("validated_datasets", [])
        query = ctx.session.state.get("research_topic")
        if not query:
            query = ctx.session.events[-1].content if ctx.session.events else ""

        if not validated_datasets:
            logger.info("Analyst Agent: No validated datasets found to analyze.")
            report_str = "No high-quality datasets were validated to complete the analysis."
            ctx.session.state["analysis_results"] = report_str
            yield Event(author=self.name, content=report_str)
            return

        # Perform analysis on top 3
        enriched = self.analyze(validated_datasets, query)
        gaps = self.identify_gaps(enriched)
        
        # Build markdown report
        report_lines = []
        report_lines.append(f"# Data Analysis Report for: '{query}'\n")
        
        for idx, d in enumerate(enriched):
            report_lines.append(f"## {idx+1}. {d.get('title')}")
            breakdown = d.get('quality_breakdown', {})
            report_lines.append(
                f"- **Source**: {d.get('source')} | **Format**: {d.get('format')} | "
                f"**Quality Score**: {d.get('quality_score')} (Feedback Penalty Applied: {breakdown.get('feedback_applied', False)})"
            )
            report_lines.append(f"- **URL**: {d.get('url')}")
            report_lines.append(f"- **Summary**: {d.get('summary')}")
            report_lines.append("- **Key Findings**:")
            for kf in d.get("key_findings", []):
                report_lines.append(f"  * {kf}")
            report_lines.append(f"- **Suggested Analysis**: {d.get('suggested_analysis')}\n")
            
        report_lines.append("## Identified Data Gaps")
        report_lines.append(gaps)
        
        report_str = "\n".join(report_lines)
        ctx.session.state["analysis_results"] = report_str
        
        yield Event(
            author=self.name,
            content=f"Completed analysis and compiled report for {len(enriched)} datasets."
        )


