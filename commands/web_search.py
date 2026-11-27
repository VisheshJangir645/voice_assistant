from duckduckgo_search import DDGS
from utils.logger import setup_logger

logger = setup_logger("WebSearch")

def search_the_web(query):
    """Searches the web and returns a clean, spoken summary of the top result."""
    try:
        logger.info(f"🔎 Executing web search for: {query}")
        
        # We use DDGS because it never blocks AI agents
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=2))
        
        if not results:
            return "I searched the web, but I couldn't find a clear answer for that."
        
        # Grab the snippet from the very first result
        top_result = results[0]
        snippet = top_result.get('body', '')
        
        if snippet:
            return f"Here is what I found online: {snippet}"
        else:
            return "I found a result, but I couldn't extract the text."
            
    except Exception as e:
        logger.error(f"Search failed: {e}")
        return "I encountered a network error while trying to search the web."