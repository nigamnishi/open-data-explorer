"""
CKAN MCP Server Wrapper.
Exposes the CKANMCPServer class as an MCP tool.
"""
import httpx
from fastmcp import FastMCP
from utils.logger import get_logger

logger = get_logger(__name__)

class CKANMCPServer:
    """
    A wrapper class for CKAN API to search for datasets across public CKAN instances.
    """
    
    def __init__(self):
        """
        Initializes the CKANMCPServer.
        """
        pass
        
    def _query_endpoint(self, endpoint_url: str, base_dataset_url: str, query: str, max_results: int) -> list:
        """Helper to query a single CKAN endpoint."""
        params = {"q": query, "rows": max_results}
        
        try:
            logger.info(f"Searching CKAN endpoint {endpoint_url} for: '{query}' with limit {max_results}")
            with httpx.Client(timeout=10.0) as client:
                response = client.get(endpoint_url, params=params)
                
            if response.status_code == 429:
                logger.warning(f"CKAN API Rate limit exceeded for {endpoint_url}.")
                return []
                
            response.raise_for_status()
            data = response.json()
            
            if not data.get("success"):
                logger.warning(f"CKAN search action returned success=False on {endpoint_url}: {data.get('error')}")
                return []
                
            results = []
            for pkg in data.get("result", {}).get("results", []):
                resources = pkg.get("resources", [])
                primary_resource = resources[0] if resources else {}
                
                title = pkg.get("title") or pkg.get("name") or "Untitled Dataset"
                name = pkg.get("name")
                pkg_url = f"{base_dataset_url}/dataset/{name}" if name else primary_resource.get("url") or ""
                description = pkg.get("notes") or ""
                last_modified = pkg.get("metadata_modified") or primary_resource.get("last_modified") or ""
                fmt = primary_resource.get("format") or ""
                
                results.append({
                    "title": title,
                    "url": pkg_url,
                    "description": description,
                    "last_modified": last_modified,
                    "format": fmt,
                    "source": "CKAN"
                })
            return results
            
        except httpx.TimeoutException:
            logger.warning(f"CKAN API request timed out for {endpoint_url} (10s threshold).")
        except httpx.HTTPStatusError as e:
            logger.warning(f"CKAN API HTTP status error for {endpoint_url}: {e}")
        except Exception as e:
            logger.warning(f"Unexpected error in CKAN search for {endpoint_url}: {e}")
            
        return []

    def search(self, query: str, max_results: int = 20) -> list:
        """
        Search for datasets on CKAN using primary and fallback instances.
        
        Args:
            query (str): The search term to find relevant datasets.
            max_results (int): Maximum number of results to return.
            
        Returns:
            list: A list of dicts with keys: title, url, description, last_modified, format, source.
        """
        # Try primary URL first (data.gov)
        primary_results = self._query_endpoint(
            "https://catalog.data.gov/api/3/action/package_search",
            "https://catalog.data.gov",
            query,
            max_results
        )
        
        # If it returns 0 results or throws an error (returns []), try the fallback
        if not primary_results:
            return self._query_endpoint(
                "https://open.canada.ca/data/en/api/3/action/package_search",
                "https://open.canada.ca/data/en",
                query,
                max_results
            )
            
        # Try fallback to combine results if both return data
        fallback_results = self._query_endpoint(
            "https://open.canada.ca/data/en/api/3/action/package_search",
            "https://open.canada.ca/data/en",
            query,
            max_results
        )
        
        if fallback_results:
            return primary_results + fallback_results
            
        return primary_results

# Create FastMCP server instance
mcp = FastMCP("ckan-mcp")
server = CKANMCPServer()

@mcp.tool()
def search_ckan(query: str, max_results: int = 20) -> list:
    """
    Search for datasets on CKAN public API.
    
    Args:
        query (str): The search query.
        max_results (int): The maximum number of results to return.
        
    Returns:
        list: Extracted dataset information.
    """
    return server.search(query, max_results)

if __name__ == "__main__":
    mcp.run(transport='stdio')
