from __future__ import annotations

import unittest

from term_enhancer import extract_terms_from_text, load_stable_knowledge, load_term_definitions, map_frontier_to_stable, render_frontier_blocks, render_stable_node, term_stats


class TermEnhancerTests(unittest.TestCase):
    def test_term_library_loaded(self) -> None:
        terms = load_term_definitions()
        self.assertGreaterEqual(len(terms), 100)
        self.assertIn("刃型位错", terms)
        self.assertIn("柏氏矢量", terms)
        self.assertIn("菲克第一定律", terms)

    def test_alias_mapping(self) -> None:
        found, unknown = extract_terms_from_text(
            "Edge Dislocation is related to Burgers vector and Fick's first law.",
            key_terms=[],
        )
        self.assertIn("刃型位错", found)
        self.assertIn("柏氏矢量", found)
        self.assertIn("菲克第一定律", found)
        self.assertEqual(unknown, [])

    def test_hall_petch_relation_alias(self) -> None:
        found, unknown = extract_terms_from_text(
            "",
            key_terms=["Hall-Petch relation (Hall-Petch关系) — grain size strengthening"],
        )
        self.assertIn("霍尔-佩奇关系", found)
        self.assertEqual(unknown, [])

    def test_unknown_keeps_hyphenated_english_term(self) -> None:
        found, unknown = extract_terms_from_text(
            "Lomer-Cottrell Lock",
            key_terms=["Lomer-Cottrell Lock — 未收录术语"],
        )
        self.assertEqual(found, [])
        self.assertIn("Lomer-Cottrell Lock", unknown)

    def test_stats(self) -> None:
        stats = term_stats()
        self.assertGreaterEqual(stats["terms"], 100)
        self.assertGreaterEqual(stats["chapters"], 10)
        self.assertGreaterEqual(stats["stable_nodes"], 100)

    def test_stable_knowledge_expansion_node(self) -> None:
        stable = load_stable_knowledge()
        self.assertIn("位错", stable)
        self.assertIn("刃型位错", stable["位错"]["children"])
        self.assertTrue(stable["位错"]["exam_points"])

    def test_frontier_mapping_seed(self) -> None:
        mapped = map_frontier_to_stable("Lomer-Cottrell Lock")
        self.assertIn("晶体缺陷", mapped)
        self.assertIn("位错", mapped)

    def test_hide_study_only_knowledge_fields(self) -> None:
        nodes = {
            "知识": {"definition": "定义内容", "chapter": "章节内容", "importance": 5,
                     "memorization": "背诵内容", "exam_points": ["隐藏考点"],
                     "children": ["子节点"], "related": ["子节点"]},
            "子节点": {"definition": "子节点定义"},
        }
        rendered = "\n".join(render_stable_node("知识", 1, nodes))
        for hidden in ("★", "☆", "重要程度", "考研", "关键概念", "常考内容", "背诵内容", "隐藏考点"):
            self.assertNotIn(hidden, rendered)
        for visible in ("定义内容", "章节内容", "关联知识", "知识树展开", "子节点"):
            self.assertIn(visible, rendered)
        frontier = "\n".join(render_frontier_blocks([{"name": "前沿术语", "mapped_stable": ["知识"]}]))
        self.assertIn("对应教材知识", frontier)
        self.assertNotIn("考研", frontier)
        self.assertNotIn("★", frontier)


if __name__ == "__main__":
    unittest.main()
