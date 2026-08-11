from __future__ import annotations

import csv
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Set

from dotenv import load_dotenv

from analyzer import analyze_papers
from fetch_arxiv import Paper, fetch_recent_papers
from report import write_report
from sources import dedupe_papers, fetch_journal_papers

PROJECT_ROOT = Path(__file__).resolve().parent
LOG_DIR = PROJECT_ROOT / "logs"
REPORT_DIR = PROJECT_ROOT / "reports"
CONFIG_DIR = PROJECT_ROOT / "config"
SOURCES_FILE = CONFIG_DIR / "sources.json"
SEEN_FILE = REPORT_DIR / "seen_papers.json"
INDEX_FILE = REPORT_DIR / "index.csv"


def setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / "run.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def require_key() -> None:
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not key or key == "your_deepseek_api_key_here":
        raise RuntimeError("请先在项目 .env 文件中填写 DEEPSEEK_API_KEY。")


def analysis_to_dict(item: Any) -> dict:
    if hasattr(item, "model_dump"):
        return item.model_dump()
    if hasattr(item, "dict"):
        return item.dict()
    return dict(item)


def load_seen_links(path: Path) -> Set[str]:
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return set()
    if isinstance(data, list):
        return {str(item) for item in data}
    if isinstance(data, dict):
        return {str(item) for item in data.get("links", [])}
    return set()


def normalize_title_for_seen(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def load_seen_state(path: Path) -> Dict[str, Set[str]]:
    if not path.exists():
        return {"links": set(), "dois": set(), "titles": set()}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {"links": set(), "dois": set(), "titles": set()}
    if isinstance(data, list):
        return {"links": {str(item) for item in data}, "dois": set(), "titles": set()}
    if isinstance(data, dict):
        return {
            "links": {str(item) for item in data.get("links", [])},
            "dois": {str(item).lower() for item in data.get("dois", [])},
            "titles": {str(item) for item in data.get("titles", [])},
        }
    return {"links": set(), "dois": set(), "titles": set()}


def save_seen_links(path: Path, links: Iterable[str], dois: Iterable[str] | None = None, titles: Iterable[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "links": sorted(set(links)),
        "dois": sorted({str(item).lower() for item in (dois or []) if str(item).strip()}),
        "titles": sorted({normalize_title_for_seen(str(item)) for item in (titles or []) if str(item).strip()}),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8-sig")


def filter_new_papers(papers: list[Paper], seen_state: Dict[str, Set[str]] | Set[str], limit: int) -> list[Paper]:
    if isinstance(seen_state, set):
        seen_links = seen_state
        seen_dois: Set[str] = set()
        seen_titles: Set[str] = set()
    else:
        seen_links = seen_state.get("links", set())
        seen_dois = seen_state.get("dois", set())
        seen_titles = seen_state.get("titles", set())
    new_papers = [
        paper for paper in papers
        if paper.link not in seen_links
        and not (getattr(paper, "doi", "") and getattr(paper, "doi", "").lower() in seen_dois)
        and normalize_title_for_seen(paper.title) not in seen_titles
    ]
    if new_papers:
        return new_papers[:limit]
    logging.warning("No unseen papers found; using current fetched papers as fallback.")
    return papers[:limit]


def save_analysis_json(analyses: list[Any], reports_dir: Path, timestamp: str) -> Path:
    reports_dir.mkdir(parents=True, exist_ok=True)
    output_path = reports_dir / f"{timestamp}_analysis.json"
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "count": len(analyses),
        "papers": [analysis_to_dict(item) for item in analyses],
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    return output_path


def append_index(analyses: list[Any], index_path: Path, timestamp: str) -> None:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    exists = index_path.exists()
    with index_path.open("a", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "timestamp",
                "title",
                "score",
                "link",
                "chapter",
                "concept",
                "key_terms",
            ],
        )
        if not exists:
            writer.writeheader()
        for item in analyses:
            mapping = getattr(item, "target_knowledge_mapping", None)
            writer.writerow(
                {
                    "timestamp": timestamp,
                    "title": item.title,
                    "score": item.score,
                    "link": item.link,
                    "chapter": getattr(mapping, "chapter_name", ""),
                    "concept": getattr(mapping, "specific_concept", ""),
                    "key_terms": " | ".join(getattr(item, "key_terms", []) or []),
                }
            )


def env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name, "").strip().lower()
    if not value:
        return default
    return value in {"1", "true", "yes", "y", "on"}


def main() -> int:
    setup_logging()
    load_dotenv(PROJECT_ROOT / ".env")
    require_key()

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    max_results = env_int("ARXIV_MAX_RESULTS", 8)
    top_n = env_int("REPORT_TOP_N", 5)
    journal_enabled = env_bool("JOURNAL_SOURCES_ENABLED", True)
    journal_per_source = env_int("JOURNAL_MAX_RESULTS_PER_SOURCE", 2)
    fetch_count = max(max_results * 3, top_n * 3)

    logging.info("Material Paper Radar MVP started timestamp=%s", timestamp)
    seen_state = load_seen_state(SEEN_FILE)
    try:
        arxiv_papers = fetch_recent_papers(max_results=fetch_count)
    except Exception as exc:
        logging.warning("arXiv fetch crashed, skipping: %s", exc)
        arxiv_papers = []
    journal_papers: list[Paper] = []
    if journal_enabled and SOURCES_FILE.exists():
        journal_papers = fetch_journal_papers(SOURCES_FILE, max_results_per_source=journal_per_source)
    raw_papers = dedupe_papers(journal_papers + arxiv_papers)
    if not raw_papers:
        raise RuntimeError("所有信源均未返回论文，请稍后重试或检查网络。")

    papers = filter_new_papers(raw_papers, seen_state, max_results)
    logging.info(
        "Fetched papers total=%d journal=%d arxiv=%d; selected=%d unseen/fallback papers",
        len(raw_papers),
        len(journal_papers),
        len(arxiv_papers),
        len(papers),
    )

    analyses = analyze_papers(papers, top_n=top_n)
    historical_report, latest_report = write_report(analyses, REPORT_DIR, timestamp)
    analysis_json = save_analysis_json(analyses, REPORT_DIR, timestamp)
    append_index(analyses, INDEX_FILE, timestamp)

    analyzed_links = {item.link for item in analyses if getattr(item, "link", "")}
    analyzed_dois = {getattr(item, "doi", "") for item in analyses if getattr(item, "doi", "")}
    analyzed_titles = {getattr(item, "title", "") for item in analyses if getattr(item, "title", "")}
    save_seen_links(
        SEEN_FILE,
        seen_state.get("links", set()) | analyzed_links,
        seen_state.get("dois", set()) | analyzed_dois,
        seen_state.get("titles", set()) | analyzed_titles,
    )

    logging.info("Historical report generated: %s", historical_report)
    logging.info("Latest report generated: %s", latest_report)
    logging.info("Analysis JSON generated: %s", analysis_json)
    logging.info("Index updated: %s", INDEX_FILE)
    logging.info("Seen links updated: %s", SEEN_FILE)

    print(f"历史日报已生成：{historical_report}")
    print(f"最新日报已更新：{latest_report}")
    print(f"分析 JSON 已生成：{analysis_json}")
    print(f"历史索引已更新：{INDEX_FILE}")
    print(f"去重记录已更新：{SEEN_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
