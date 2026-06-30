"""
Skill name canonicalization.

Design decision (see design doc): a deterministic alias lookup table,
not fuzzy string matching. Fuzzy matching can map unrelated skills
together (e.g. "Java" -> "JavaScript" under naive similarity scoring),
which is a worse failure mode for a hiring pipeline than simply
leaving an unrecognized skill un-canonicalized.

Skills not found in the table are kept as-is (title-cased) rather
than dropped — we never silently discard a candidate's stated skill.
"""
from __future__ import annotations

# Maps lowercased aliases to their canonical display name. Extend this
# table as new aliases are observed in real data; no code changes
# needed elsewhere when adding an alias.
SKILL_ALIASES: dict[str, str] = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "py": "Python",
    "python": "Python",
    "python3": "Python",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "ai": "Artificial Intelligence",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "Google Cloud Platform",
    "google cloud": "Google Cloud Platform",
    "docker": "Docker",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "sql": "SQL",
    "nosql": "NoSQL",
    "mongo": "MongoDB",
    "mongodb": "MongoDB",
    "go": "Go",
    "golang": "Go",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "git": "Git",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "graphql": "GraphQL",
}


def canonicalize_skill(raw: str) -> tuple[str, bool]:
    """
    Map a raw skill string to its canonical name.

    Args:
        raw: The raw skill string as extracted from a source, e.g.
            "JS", "node.js", "Kubernetes".

    Returns:
        A tuple of (canonical_name, was_known). `was_known` is True if
        the skill was found in the alias table (high confidence) and
        False if we fell back to title-casing the raw value (lower
        confidence — the confidence calculator uses this flag).
    """
    cleaned = raw.strip()
    lookup_key = cleaned.lower()

    if lookup_key in SKILL_ALIASES:
        return SKILL_ALIASES[lookup_key], True

    # Fallback for unknown skills: preserve the candidate's own
    # capitalization if it looks intentional (e.g. "TensorFlow",
    # "GraphQL"-style mixed case), otherwise title-case simple
    # lowercase/uppercase input. str.title() alone would mangle
    # camelCase names like "SomeRandomTool" into "Somerandomtool".
    if cleaned.islower() or cleaned.isupper():
        return cleaned.title(), False
    return cleaned, False


def canonicalize_skill_list(raw_skills: list[str]) -> list[tuple[str, bool]]:
    """
    Canonicalize a list of raw skill strings, deduplicating by canonical name.

    Args:
        raw_skills: Raw skill strings, e.g. from a comma-split resume line.

    Returns:
        A list of (canonical_name, was_known) tuples, deduplicated —
        if two raw skills map to the same canonical name (e.g. "JS"
        and "JavaScript" both appearing), only one entry is kept,
        preferring the one with was_known=True.
    """
    seen: dict[str, bool] = {}

    for raw in raw_skills:
        if not raw or not raw.strip():
            continue
        canonical, was_known = canonicalize_skill(raw)
        if canonical not in seen or (was_known and not seen[canonical]):
            seen[canonical] = was_known

    # Sorted for deterministic output ordering regardless of input order.
    return sorted(seen.items(), key=lambda item: item[0])
