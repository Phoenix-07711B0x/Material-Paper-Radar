from __future__ import annotations

import unittest
from unittest.mock import patch

from analyzer import PaperAnalysis
from report import render_report


class ReportTests(unittest.TestCase):
    def test_legacy_score_and_knowledge_display(self) -> None:
        analysis = PaperAnalysis(title="Dislocation study", materials_knowledge="位错",
                                 score_breakdown={"考研大纲相关度": 80})
        self.assertEqual(analysis.score_breakdown["基础理论相关度"], 80)
        with patch("term_enhancer.upsert_frontier_term", return_value=None), \
             patch("term_enhancer.upsert_pending_term"):
            rendered = render_report([analysis])
        for hidden in ("★", "☆", "考研", "重要程度：", "关键概念：", "常考内容："):
            self.assertNotIn(hidden, rendered)
        for visible in ("材料基础知识树", "教材定义", "基础理论相关度: 80/100"):
            self.assertIn(visible, rendered)


if __name__ == "__main__":
    unittest.main()
