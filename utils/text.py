import re


def strip_markdown(text: str) -> str:
    """Remove markdown code fences and surrounding whitespace from LLM output."""
    if not text:
        return ""
    cleaned = re.sub(r"^```[a-zA-Z0-9_+-]*\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return cleaned.replace("```", "").strip()
