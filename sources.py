from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable, List

import feedparser
import requests

from fetch_arxiv import Paper, clean_text

LOGGER = logging.getLogger(__name__)

LEVEL_PRIORITY = {
    "Level 1：教材层": 10,
    "Level 2：综述层": 20,
    "Level 3：Acta层": 30,
    "Level 4：专业领域层": 50,
    "Level 5：预印本层": 90,
}


@dataclass
class SourceConfig:
    source_name: str
    publisher: str
    rss_url: str
    homepage: str
    category: str
    priority: int
    enabled: bool = True


def load_sources(config_path: Path) -> List[SourceConfig]:
    data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    raw_sources = data.get("sources", [])
    sources: List[SourceConfig] = []
    for item in raw_sources:
        source = SourceConfig(
            source_name=str(item.get("source_name", "")).strip(),
            publisher=str(item.get("publisher", "")).strip(),
            rss_url=str(item.get("rss_url", "")).strip(),
            homepage=str(item.get("homepage", "")).strip(),
            category=str(item.get("category", "")).strip(),
            priority=int(item.get("priority", 100)),
            enabled=bool(item.get("enabled", True)),
        )
        if source.source_name and source.rss_url:
            sources.append(source)
    return sources


def enabled_journal_sources(sources: Iterable[SourceConfig]) -> List[SourceConfig]:
    return [
        source for source in sources
        if source.enabled and source.source_name.lower() != "arxiv"
    ]


def source_level_rank(category: str, priority: int) -> int:
    return LEVEL_PRIORITY.get(category, priority)


def extract_doi(entry: Any) -> str:
    candidates = [
        getattr(entry, "prism_doi", ""),
        getattr(entry, "dc_identifier", ""),
        getattr(entry, "id", ""),
        getattr(entry, "link", ""),
    ]
    for candidate in candidates:
        text = str(candidate or "")
        match = re.search(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", text, flags=re.IGNORECASE)
        if match:
            return match.group(0).rstrip(".").lower()
    return ""


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def titles_are_similar(left: str, right: str, threshold: float = 0.92) -> bool:
    left_norm = normalize_title(left)
    right_norm = normalize_title(right)
    if not left_norm or not right_norm:
        return False
    if left_norm == right_norm:
        return True
    return SequenceMatcher(None, left_norm, right_norm).ratio() >= threshold


def fetch_rss_source(source: SourceConfig, max_results: int = 5, timeout: int = 25) -> List[Paper]:
    if not source.enabled:
        return []
    try:
        response = requests.get(
            source.rss_url,
            timeout=timeout,
            headers={"User-Agent": "MaterialPaperRadarMVP/1.1"},
        )
        response.raise_for_status()
        feed = feedparser.parse(response.text)
        if getattr(feed, "bozo", False) and not getattr(feed, "entries", []):
            raise ValueError(f"RSS parse failed: {getattr(feed, 'bozo_exception', '')}")

        papers: List[Paper] = []
        seen_links = set()
        for entry in feed.entries[: max(1, int(max_results))]:
            title = clean_text(getattr(entry, "title", ""))
            link = getattr(entry, "link", "") or getattr(entry, "id", "") or source.homepage
            summary = clean_text(
                getattr(entry, "summary", "")
                or getattr(entry, "description", "")
                or getattr(entry, "subtitle", "")
            )
            authors = [
                clean_text(author.get("name", ""))
                for author in getattr(entry, "authors", [])
                if isinstance(author, dict)
            ]
            published = (
                getattr(entry, "published", "")
                or getattr(entry, "updated", "")
                or ""
            )
            doi = extract_doi(entry)
            if title and link and link not in seen_links:
                seen_links.add(link)
                papers.append(
                    Paper(
                        title=title,
                        link=link,
                        summary=summary,
                        authors=authors,
                        published=published,
                        source=source.source_name,
                        doi=doi,
                        publisher=source.publisher,
                        category=source.category,
                        priority=source.priority,
                        homepage=source.homepage,
                    )
                )
        LOGGER.info("RSS source fetched source=%s count=%d", source.source_name, len(papers))
        return papers
    except Exception as exc:
        LOGGER.warning("RSS source skipped source=%s error=%s", source.source_name, exc)
        return []


def fetch_journal_papers(
    config_path: Path,
    max_results_per_source: int = 3,
    timeout: int = 25,
) -> List[Paper]:
    papers: List[Paper] = []
    for source in sorted(enabled_journal_sources(load_sources(config_path)), key=lambda item: item.priority):
        papers.extend(fetch_rss_source(source, max_results=max_results_per_source, timeout=timeout))
    return dedupe_papers(papers)


def dedupe_papers(papers: Iterable[Paper], title_threshold: float = 0.92) -> List[Paper]:
    deduped: List[Paper] = []
    seen_dois = set()
    seen_links = set()
    for paper in sorted(
        papers,
        key=lambda item: (getattr(item, "priority", 100), source_level_rank(getattr(item, "category", ""), 100)),
    ):
        doi = (getattr(paper, "doi", "") or "").lower().strip()
        link = (getattr(paper, "link", "") or "").strip()
        if doi and doi in seen_dois:
            continue
        if link and link in seen_links:
            continue
        if any(titles_are_similar(paper.title, existing.title, threshold=title_threshold) for existing in deduped):
            continue
        deduped.append(paper)
        if doi:
            seen_dois.add(doi)
        if link:
            seen_links.add(link)
    return deduped
