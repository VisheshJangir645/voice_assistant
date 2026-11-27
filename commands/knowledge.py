import wikipedia
import pyjokes

def search_wikipedia(text):
    # Clean query: remove "who is", "tell me about"
    query = text.lower().replace("who is", "").replace("what is", "").replace("tell me about", "").replace("wikipedia", "").strip()
    
    try:
        # Fetch only first 2 sentences
        summary = wikipedia.summary(query, sentences=2)
        return summary
    except wikipedia.exceptions.DisambiguationError:
        return "There are multiple pages for that. Please be more specific."
    except wikipedia.exceptions.PageError:
        return "I couldn't find anything on Wikipedia about that."
    except Exception:
        return "I encountered an error searching Wikipedia."

def tell_joke():
    return pyjokes.get_joke()