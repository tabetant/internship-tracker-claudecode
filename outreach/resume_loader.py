"""
Loads the appropriate resume based on job type.

  consulting.pdf   → technical consulting roles
  softwareai.pdf   → SWE / software engineering / AI roles
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

_ROOT = Path(__file__).parent.parent

CONSULTING_KEYWORDS = re.compile(
    r"\b(consult|strategy|advisory|management consultant|mckinsey|bcg|deloitte|accenture|pwc|kpmg|ey\b|ernst)\b",
    re.I,
)

_cache: dict[str, str] = {}


def _read_pdf(path: Path) -> str:
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages).strip()


def _load(filename: str) -> str:
    if filename in _cache:
        return _cache[filename]

    path = _ROOT / filename
    if not path.exists():
        logger.warning("Resume file not found: %s", path)
        return ""

    if path.suffix == ".pdf":
        text = _read_pdf(path)
    else:
        text = path.read_text(encoding="utf-8").strip()

    logger.info("Loaded resume: %s (%d chars)", filename, len(text))
    _cache[filename] = text
    return text


def load_resume_for_posting(posting: dict) -> tuple[str, str]:
    """
    Returns (resume_text, resume_label) for the posting.
    Uses consulting.pdf for consulting roles, softwareai.pdf for everything else.
    """
    role = posting.get("role", "")
    company = posting.get("company", "")
    description = posting.get("description", "") or ""

    blob = f"{role} {company} {description[:500]}"

    if CONSULTING_KEYWORDS.search(blob):
        return _load("consulting.pdf"), "consulting"
    else:
        return _load("softwareai.pdf"), "software/AI"
