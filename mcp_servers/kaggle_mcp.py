"""
Kaggle MCP Server Wrapper.
Exposes the KaggleMCPServer class as an MCP tool.
"""
from fastmcp import FastMCP
from utils.logger import get_logger

logger = get_logger(__name__)

class KaggleMCPServer:
    """
    A wrapper class for the Kaggle API to search for datasets.
    Requires KAGGLE_USERNAME and KAGGLE_KEY environment variables to be set.
    """
    
    def __init__(self):
        """
        Initializes the KaggleMCPServer.
        """
        self.api = None
        self._initialize_api()
        
    def _initialize_api(self):
        """
        Attempts to import and authenticate the Kaggle API client.
        """
        try:
            import kaggle
            self.api = kaggle.api
            self.api.authenticate()
        except Exception as e:
            logger.warning(f"Kaggle API initialization failed (check KAGGLE_USERNAME/KEY env variables): {e}")
            self.api = None

    def search(self, query: str, max_results: int = 20) -> list:
        """
        Search for datasets on Kaggle.
        
        Args:
            query (str): The search term to find relevant datasets.
            max_results (int): Maximum number of results to return.
            
        Returns:
            list: A list of dicts with keys: title, url, description, last_updated, size, source.
        """
        if not self.api:
            self._initialize_api()
            
        if not self.api:
            logger.warning("Kaggle API is not configured or authenticated. Returning empty results.")
            return []
            
        try:
            logger.info(f"Searching Kaggle for: '{query}' with limit {max_results}")
            datasets = self.api.dataset_list(search=query)
            
            results = []
            for dataset in datasets[:max_results]:
                ref = getattr(dataset, 'ref', '')
                url = f"https://www.kaggle.com/datasets/{ref}" if ref else ""
                
                results.append({
                    "title": getattr(dataset, 'title', '') or "Untitled Kaggle Dataset",
                    "url": url,
                    "description": getattr(dataset, 'subtitle', '') or "",
                    "last_updated": str(getattr(dataset, 'lastUpdated', '')),
                    "size": getattr(dataset, 'size', '') or "unknown",
                    "source": "Kaggle"
                })
            return results
        except Exception as e:
            logger.warning(f"Unexpected error in Kaggle search: {e}")
            
        return []

# Create FastMCP server instance
mcp = FastMCP("kaggle-mcp")
server = KaggleMCPServer()

@mcp.tool()
def search_kaggle(query: str, max_results: int = 20) -> list:
    """
    Search for datasets on Kaggle.
    
    Args:
        query (str): The search query.
        max_results (int): The maximum number of results to return.
        
    Returns:
        list: Extracted dataset information.
    """
    return server.search(query, max_results)

if __name__ == "__main__":
    mcp.run(transport='stdio')
