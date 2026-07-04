"""
World Bank MCP Server Wrapper.
Exposes the WorldBankMCPServer class as an MCP tool.
"""
import httpx
from fastmcp import FastMCP
from utils.logger import get_logger

logger = get_logger(__name__)

class WorldBankMCPServer:
    """
    A wrapper class for the World Bank API to search for indicators.
    """
    
    def __init__(self, base_url: str = "https://api.worldbank.org/v2"):
        """
        Initializes the WorldBankMCPServer with a base URL.
        
        Args:
            base_url (str): The base URL of the World Bank API.
        """
        self.base_url = base_url.rstrip('/')
        
    def search(self, query: str, max_results: int = 20) -> list:
        """
        Search for indicators and datasets on the World Bank API by matching keyword
        against indicator names and descriptions locally.
        
        Args:
            query (str): The search term to filter indicator names.
            max_results (int): Maximum number of results to return.
            
        Returns:
            list: A list of dicts with keys: title, url, description, last_updated, source.
        """
        # World Bank API lacks standard text query parameter on indicator endpoint.
        # We fetch 1000 indicators to perform a meaningful local search.
        url = f"{self.base_url}/indicator"
        params = {
            "format": "json",
            "per_page": 1000
        }
        
        try:
            logger.info(f"Searching World Bank for indicator name matching: '{query}'")
            with httpx.Client(timeout=10.0) as client:
                response = client.get(url, params=params)
                
            response.raise_for_status()
            data = response.json()
            
            # The World Bank API returns a list: [metadata, indicator_list]
            if isinstance(data, list) and len(data) > 1:
                indicators = data[1]
                results = []
                query_lower = query.lower()
                
                for item in indicators:
                    name = item.get("name") or ""
                    description = item.get("sourceNote") or ""
                    
                    if query_lower in name.lower() or query_lower in description.lower():
                        ind_id = item.get("id")
                        results.append({
                            "title": name,
                            "url": f"https://data.worldbank.org/indicator/{ind_id}" if ind_id else "",
                            "description": description,
                            "last_updated": "unknown",
                            "source": "World Bank"
                        })
                        if len(results) >= max_results:
                            break
                return results
                
        except httpx.TimeoutException:
            logger.warning("World Bank API request timed out (10s threshold).")
        except httpx.HTTPStatusError as e:
            logger.warning(f"World Bank API HTTP status error: {e}")
        except Exception as e:
            logger.warning(f"Unexpected error in World Bank search: {e}")
            
        return []

# Create FastMCP server instance
mcp = FastMCP("worldbank-mcp")
server = WorldBankMCPServer()

@mcp.tool()
def search_worldbank(query: str, max_results: int = 20) -> list:
    """
    Search for indicators on World Bank.
    
    Args:
        query (str): The search query.
        max_results (int): The maximum number of results to return.
        
    Returns:
        list: Extracted indicator information.
    """
    return server.search(query, max_results)

if __name__ == "__main__":
    mcp.run(transport='stdio')
