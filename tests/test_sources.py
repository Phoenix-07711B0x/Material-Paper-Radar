from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import main
from analyzer import PaperAnalysis
from fetch_arxiv import Paper
from sources import dedupe_papers, fetch_rss_source, load_sources


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCES_FILE = PROJECT_ROOT / "config" / "sources.json"


class FakeResponse:
    def __init__(self, text: str):
        self.text = text

    def raise_for_status(self) -> None:
        return None


class SourceModuleTests(unittest.TestCase):
    def test_source_loading(self) -> None:
        sources = load_sources(SOURCES_FILE)
        names = {source.source_name for source in sources}
        self.assertIn("Acta Materialia", names)
        self.assertIn("Scripta Materialia", names)
        self.assertIn("Materialia", names)
        self.assertIn("arXiv", names)
        self.assertGreaterEqual(len(sources), 14)
        for source in sources:
            self.assertTrue(source.source_name)
            self.assertTrue(source.publisher)
            self.assertTrue(source.rss_url)
            self.assertTrue(source.homepage)
            self.assertTrue(source.category)
            self.assertIsInstance(source.priority, int)

    def test_rss_fetch_success(self) -> None:
        source = next(item for item in load_sources(SOURCES_FILE) if item.source_name == "Acta Materialia")
        rss_text = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>Test</title>
        <item>
          <title>Grain boundary strengthening in alloys</title>
          <link>https://example.com/paper-1</link>
          <description>Abstract text</description>
          <guid>10.1016/j.actamat.2026.001</guid>
          <pubDate>Thu, 18 Jun 2026 00:00:00 GMT</pubDate>
        </item>
        </channel></rss>"""
        with patch("sources.requests.get", return_value=FakeResponse(rss_text)):
            papers = fetch_rss_source(source, max_results=3, timeout=1)
        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0].source, "Acta Materialia")
        self.assertEqual(papers[0].doi, "10.1016/j.actamat.2026.001")
        self.assertEqual(papers[0].category, "Level 3：Acta层")

    def test_rss_fetch_failure_is_downgraded(self) -> None:
        source = next(item for item in load_sources(SOURCES_FILE) if item.source_name == "Acta Materialia")
        with patch("sources.requests.get", side_effect=RuntimeError("network down")):
            papers = fetch_rss_source(source, max_results=3, timeout=1)
        self.assertEqual(papers, [])

    def test_dedupe_by_doi_and_title_similarity(self) -> None:
        papers = [
            Paper("Same DOI A", "https://example.com/a", "", [], "", source="Acta Materialia", doi="10.1/abc"),
            Paper("Same DOI B", "https://example.com/b", "", [], "", source="Scripta Materialia", doi="10.1/abc"),
            Paper("Grain boundary strengthening in magnesium alloys", "https://example.com/c", "", [], "", source="Materialia"),
            Paper("Grain-boundary strengthening in magnesium alloy", "https://example.com/d", "", [], "", source="arXiv"),
        ]
        deduped = dedupe_papers(papers)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0].doi, "10.1/abc")

    def test_file_write_compatibility(self) -> None:
        analysis = PaperAnalysis(
            title="Test paper",
            link="https://example.com/test",
            source="Acta Materialia",
            doi="10.1016/test",
            publisher="Elsevier",
            category="Level 3：Acta层",
            score=80,
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            json_path = main.save_analysis_json([analysis], tmp_path, "2026-06-18_000000")
            main.append_index([analysis], tmp_path / "index.csv", "2026-06-18_000000")
            main.save_seen_links(tmp_path / "seen_papers.json", [analysis.link], [analysis.doi], [analysis.title])
            self.assertTrue(json_path.exists())
            self.assertTrue((tmp_path / "index.csv").exists())
            seen = json.loads((tmp_path / "seen_papers.json").read_text(encoding="utf-8-sig"))
            self.assertIn("links", seen)
            self.assertIn("dois", seen)
            self.assertIn("titles", seen)

    def test_arxiv_compatibility_with_existing_function(self) -> None:
        arxiv_text = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>Diffusion in alloys</title>
            <id>https://arxiv.org/abs/2606.00001v1</id>
            <link href="https://arxiv.org/abs/2606.00001v1"/>
            <summary>Abstract text</summary>
            <published>2026-06-18T00:00:00Z</published>
            <author><name>Tester</name></author>
          </entry>
        </feed>"""
        with patch("fetch_arxiv.requests.get", return_value=FakeResponse(arxiv_text)):
            from fetch_arxiv import fetch_recent_papers

            papers = fetch_recent_papers(max_results=1, timeout=1)
        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0].source, "arXiv")
        self.assertEqual(papers[0].category, "Level 5：预印本层")


if __name__ == "__main__":
    unittest.main()
