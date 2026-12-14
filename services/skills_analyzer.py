"""Dictionary-based extraction; each skill is counted once per posting."""

import re
from collections import defaultdict

from schemas.models import SkillInsight


ALIASES = {
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "py": "Python",
    "python": "Python", "ml": "Machine Learning", "machine learning": "Machine Learning",
    "amazon web services": "AWS", "aws": "AWS", "js": "JavaScript", "javascript": "JavaScript",
    "reactjs": "React", "react.js": "React", "node.js": "Node.js", "nodejs": "Node.js",
    "sql": "SQL", "excel": "Excel", "power bi": "Power BI", "tableau": "Tableau",
    "pytorch": "PyTorch", "tensorflow": "TensorFlow", "docker": "Docker", "kubernetes": "Kubernetes",
    "spark": "Apache Spark", "apache spark": "Apache Spark", "git": "Git", "java": "Java",
}


def extract_skills(postings: list[dict], limit: int = 10, extra_evidence: dict[str, list[str]] | None = None) -> list[SkillInsight]:
    evidence: dict[str, list[str]] = defaultdict(list)
    patterns = [(alias, canonical, re.compile(rf"(?<![\w]){re.escape(alias)}(?![\w])", re.I)) for alias, canonical in ALIASES.items()]
    for posting in postings:
        text = f"{posting.get('title', '')} {posting.get('description', '')}"
        matched = set()
        for _, canonical, pattern in patterns:
            if pattern.search(text):
                matched.add(canonical)
        for skill in matched:
            evidence[skill].append(posting["evidence_id"])
    # Additional candidates come from the small-model batch extractor, but the
    # agent validates their literal presence and evidence IDs before this merge.
    for skill, ids in (extra_evidence or {}).items():
        evidence[skill].extend(ids)
    for skill in evidence:
        evidence[skill] = list(dict.fromkeys(evidence[skill]))
    total = max(len(postings), 1)
    return [SkillInsight(skill=s, posting_count=len(ids), percentage=round(100 * len(ids) / total, 1), evidence_ids=ids)
            for s, ids in sorted(evidence.items(), key=lambda pair: (-len(pair[1]), pair[0]))[:limit]]
