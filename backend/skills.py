"""Skill taxonomy: free-text skill extraction and grouping, shared across modules."""
import re

CATEGORY = {
    # Programming languages
    "python": "Programming", "javascript": "Programming", "typescript": "Programming",
    "java": "Programming", "kotlin": "Programming", "dart": "Programming", "php": "Programming",
    "sql": "Programming",
    # Web
    "html": "Web", "css": "Web", "react": "Web", "node.js": "Web", "django": "Web",
    "fastapi": "Web", "rest api": "Web", "tailwind": "Web", "figma": "Web",
    # DevOps / tools
    "docker": "DevOps", "git": "DevOps", "github": "DevOps", "linux": "DevOps",
    "aws": "DevOps", "azure": "DevOps", "ci/cd": "DevOps", "firebase": "DevOps", "jira": "DevOps",
    # Data
    "mysql": "Data", "postgresql": "Data", "mongodb": "Data", "pandas": "Data",
    "numpy": "Data", "data analysis": "Data", "power bi": "Data", "tableau": "Data",
    # AI/ML
    "machine learning": "AI/ML", "deep learning": "AI/ML", "nlp": "AI/ML",
    # Testing
    "manual testing": "Testing", "unit testing": "Testing", "pytest": "Testing",
    "selenium": "Testing", "playwright": "Testing", "postman": "Testing",
    # Soft skills
    "communication": "Soft Skills", "teamwork": "Soft Skills", "problem solving": "Soft Skills",
}

# longer phrases first so "machine learning" matches before "learning" would (it never does, but keeps intent clear)
SKILLS = sorted(CATEGORY, key=lambda s: -len(s))


def extract_skills(text):
    """Find known skills mentioned in free text (projects, experience, certifications)."""
    text = text.lower()
    found = []
    for s in SKILLS:
        if re.search(r"\b" + re.escape(s) + r"\b", text):
            found.append(s)
    return found


def group_skills(skill_list):
    groups = {}
    for s in skill_list:
        groups.setdefault(CATEGORY.get(s, "Other"), []).append(s)
    return groups


# The full catalog grouped by category, for suggestion UIs (e.g. the Profile page's
# "click a skill to add it" list). Built from CATEGORY so it always stays in sync
# with the skills actually used for extraction and matching.
SKILL_CATALOG = group_skills(sorted(CATEGORY))
