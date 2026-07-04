"""
Zenodo MCP Server Wrapper.
Exposes the ZenodoMCPServer class as an MCP tool.
"""
import httpx
from fastmcp import FastMCP
from utils.logger import get_logger

logger = get_logger(__name__)

class ZenodoMCPServer:
    """
    A wrapper class for the Zenodo REST API to search for open-access datasets.
    """
    
    def __init__(self, base_url: str = "https://zenodo.org/api"):
        """
        Initializes the ZenodoMCPServer with a base URL.
        
        Args:
            base_url (str): The base URL of the Zenodo API.
        """
        self.base_url = base_url.rstrip('/')
        
    def search(self, query: str, max_results: int = 20) -> list:
        """
        Search for open access datasets on Zenodo.
        
        Args:
            query (str): The search term to find relevant datasets.
            max_results (int): Maximum number of results to return.
            
        Returns:
            list: A list of dicts with keys: title, url, description, published, format, source.
        """
        url = f"{self.base_url}/records"
        params = {
            "q": query,
            "size": max_results,
            "type": "dataset",
            "access_right": "open"
        }
        
        try:
            logger.info(f"Searching Zenodo for: '{query}' with limit {max_results}")
            with httpx.Client(timeout=10.0) as client:
                response = client.get(url, params=params)
                
            response.raise_for_status()
            data = response.json()
            
            results = []
            for hit in data.get("hits", {}).get("hits", []):
                metadata = hit.get("metadata", {})
                
                title = metadata.get("title") or "Untitled Dataset"
                links = hit.get("links", {})
                record_url = (
                    links.get("self_html") or
                    links.get("html") or
                    links.get("self") or
                    f"https://zenodo.org/records/{hit.get('id', '')}"
                )
                description = metadata.get("description") or ""
                published = metadata.get("publication_date") or ""
                
                # Extract file extensions/types as format
                files = hit.get("files", [])
                formats = list(set(
                    f.get("type") or f.get("key", "").split('.')[-1]
                    for f in files
                    if f.get("type") or (f.get("key") and '.' in f.get("key", ""))
                ))
                fmt = ", ".join(formats) if formats else "dataset"
                
                results.append({
                    "title": title,
                    "url": record_url,
                    "description": description,
                    "published": published,
                    "format": fmt,
                    "source": "Zenodo"
                })
            return results
            
        except httpx.TimeoutException:
            logger.warning("Zenodo API request timed out (10s threshold).")
        except httpx.HTTPStatusError as e:
            logger.warning(f"Zenodo API HTTP status error: {e}")
        except Exception as e:
            logger.warning(f"Unexpected error in Zenodo search: {e}")
            
        return []

# Create FastMCP server instance
mcp = FastMCP("zenodo-mcp")
server = ZenodoMCPServer()

@mcp.tool()
def search_zenodo(query: str, max_results: int = 20) -> list:
    """
    Search for datasets on Zenodo.
    
    Args:
        query (str): The search query.
        max_results (int): The maximum number of results to return.
        
    Returns:
        list: Extracted dataset information.
    """
    return server.search(query, max_results)

if __name__ == "__main__":
    mcp.run(transport='stdio')
