from __future__ import annotations

import html
import logging
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List
from urllib.parse import urlencode

import feedparser
import requests

LOGGER = logging.getLogger(__name__)

ARXIV_API = "https://export.arxiv.org/api/query"
CATEGORY_QUERY = (
    "cat:cond-mat.mtrl-sci OR "
    "cat:physics.chem-ph OR "
    "cat:cond-mat.mes-hall OR "
    "cat:cond-mat.soft"
)

MATERIAL_KEYWORDS = [
    "dislocation",
    "grain boundary",
    "phase transformation",
    "diffusion",
    "recrystallization",
    "alloy",
    "deformation",
    "microstructure",
]


@dataclass
class Paper:
    title: str
    link: str
    summary: str
    authors: List[str]
    published: str
    source: str = "arXiv"
    doi: str = ""
    publisher: str = "arXiv"
    category: str = "Level 5：预印本层"
    priority: int = 90
    homepage: str = "https://arxiv.org/"


def clean_text(value: str) -> str:
    return " ".join(html.unescape(value or "").replace("\n", " ").split())


def build_query() -> tuple[str, str, int]:
    keyword = random.choice(MATERIAL_KEYWORDS)
    result_offset = random.randint(0, 30)
    query = f"({CATEGORY_QUERY}) AND all:{keyword}"
    return query, keyword, result_offset


def fetch_recent_papers(max_results: int = 8, timeout: int = 60, retries: int = 2) -> List[Paper]:
    query, keyword, result_offset = build_query()
    params = {
        "search_query": query,
        "start": result_offset,
        "max_results": max(1, min(int(max_results), 30)),
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = f"{ARXIV_API}?{urlencode(params)}"
    LOGGER.info("Fetching arXiv keyword=%s start=%s", keyword, result_offset)
    LOGGER.info("arXiv URL: %s", url)

    last_err = None
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(
                url,
                timeout=timeout,
                headers={"User-Agent": "MaterialPaperRadarMVP/1.0"},
            )
            response.raise_for_status()
            break
        except (requests.exceptions.RequestException, Exception) as exc:
            last_err = exc
            LOGGER.warning("arXiv fetch attempt %d/%d failed: %s", attempt, retries, exc)
    else:
        LOGGER.error("arXiv fetch failed after %d retries: %s", retries, last_err)
        return []
    feed = feedparser.parse(response.text)

    papers: List[Paper] = []
    seen_links = set()
    for entry in feed.entries:
        title = clean_text(getattr(entry, "title", ""))
        link = getattr(entry, "link", "") or ""
        summary = clean_text(getattr(entry, "summary", ""))
        authors = [clean_text(author.get("name", "")) for author in getattr(entry, "authors", [])]
        published = getattr(entry, "published", "") or datetime.now(timezone.utc).date().isoformat()
        if title and link and link not in seen_links:
            seen_links.add(link)
            papers.append(
                Paper(
                    title=title,
                    link=link,
                    summary=summary,
                    authors=authors,
                    published=published,
                )
            )

    LOGGER.info("Fetched %d papers", len(papers))
    return papers
