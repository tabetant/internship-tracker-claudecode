"""Shared utilities for all scrapers."""
from __future__ import annotations

import re
import time
import random
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import date

logger = logging.getLogger(__name__)


@dataclass
class RawPosting:
    company: str
    role: str
    url: str
    source: str
    location: str = ""
    description: str = ""
    date_posted: Optional[str] = None  # ISO date string or None
    priority_source: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        # Ensure date_posted is a valid ISO string or None
        if d["date_posted"]:
            try:
                date.fromisoformat(d["date_posted"])
            except ValueError:
                d["date_posted"] = None
        # priority_source is always emitted (default false) so writers can rely on it.
        return {k: v for k, v in d.items() if v is not None}


def random_delay(min_s: float = 1.0, max_s: float = 3.5) -> None:
    time.sleep(random.uniform(min_s, max_s))


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
