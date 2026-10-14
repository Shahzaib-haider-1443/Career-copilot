"""Skill list used to group skills and to find skills inside job text. Free, no model needed."""
import re

SKILLS = {
    "Programming": ["python", "java", "javascript", "typescript", "c++", "c#", "php", "go", "kotlin", "dart"],
    "Web": ["html", "css", "react", "node.js", "fastapi", "django", "flask", "angular", "vue", "rest api", "tailwind"],
    "Data and AI": ["sql", "pandas", "numpy", "machine learning", "deep learning", "data analysis", "power bi", "tableau", "nlp"],
    "Database": ["postgresql", "mysql", "mongodb", "sqlite", "firebase"],
    "Tools and Cloud": ["git", "github", "docker", "linux", "jira", "aws", "azure", "ci/cd", "postman", "figma"],
    "Testing": ["pytest", "selenium", "playwright", "unit testing", "manual testing"],
    "Soft Skills": ["communication", "teamwork", "problem solving", "time management", "leadership"],
}
ALL = [(s, cat) for cat, items in SKILLS.items() for s in items]


def _pattern(skill):
    return re.compile(r"(?<![a-z0-9+#.])" + re.escape(skill) + r"(?![a-z0-9+#])")


PATTERNS = {s: _pattern(s) for s, _ in ALL}
CATEGORY = {s: c for s, c in ALL}


def extract_skills(text):
    """Return the known skills that appear in a piece of text."""
    t = (text or "").lower()
    return [s for s, p in PATTERNS.items() if p.search(t)]


def group_skills(skills):
    """Group a list of skills by category. Unknown skills go under 'Other'."""
    out = {}
    for s in skills:
        s = s.strip().lower()
        if not s:
            continue
        out.setdefault(CATEGORY.get(s, "Other"), []).append(s)
    return out
