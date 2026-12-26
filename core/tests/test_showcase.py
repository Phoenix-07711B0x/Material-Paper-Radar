import unittest
from unittest.mock import patch
from demo import demo
from analyzer import KnowledgeMapping, PaperAnalysis
from fetch_arxiv import Paper
from sources import dedupe_papers
from term_enhancer import build_alias_index

class ShowcaseTests(unittest.TestCase):
    def test_doi_dedup(self):
        p=Paper("Synthetic title","https://example.org/one","",[],"",doi="10.0000/synthetic")
        q=Paper("Synthetic title","https://example.org/two","",[],"",doi="10.0000/synthetic")
        self.assertEqual(len(dedupe_papers([p,q])),1)
    def test_schema(self):
        self.assertEqual(KnowledgeMapping(chapter_name="invalid").chapter_name,"无对应基础知识点")
        self.assertIsInstance(PaperAnalysis(exam_points=["one","two"]).exam_points,str)
    def test_alias(self):
        self.assertEqual(build_alias_index({"晶界":{"aliases":["Grain Boundary"]}})["grain boundary"],"晶界")
    def test_offline_report(self):
        with patch("socket.getaddrinfo",side_effect=AssertionError("network forbidden")):
            text=demo()
        self.assertIn("Synthetic example",text)
        self.assertIn("虚构样本",text)
        self.assertIn("晶界",text)
