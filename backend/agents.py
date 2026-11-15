"""Skill-extraction agent: tries the local LLM first, falls back to the rule-based extractor."""
import json
import re

from llm import ask
from skills import SKILLS, extract_skills


def extract_skills_ai(text):
    """Returns (skills, source) where source is 'ollama' or 'rules'."""
    reply = ask(
        "List only the technical skills mentioned in this text, as a JSON array of lowercase "
        f"strings, picking only from this list: {SKILLS}. Text: {text}"
    )
    if reply:
        match = re.search(r"\[.*\]", reply, re.S)
        if match:
            try:
                found = [s.lower() for s in json.loads(match.group(0)) if s.lower() in SKILLS]
                if found:
                    return found, "ollama"
            except Exception:
                pass
    return extract_skills(text), "rules"
