"""Offline synthetic example for the historical core excerpts. No live API calls."""
from unittest.mock import patch
from fetch_arxiv import Paper
from sources import dedupe_papers
from analyzer import PaperAnalysis
from report import render_report

def demo():
    a = Paper("Synthetic example: grain boundaries", "https://example.org/a", "Illustrative abstract, not a real research paper.", [], "", doi="10.0000/synthetic")
    b = Paper("Synthetic example: grain boundaries", "https://example.org/b", "Duplicate example.", [], "", doi="10.0000/synthetic")
    papers = dedupe_papers([a,b])
    assert len(papers)==1
    result=PaperAnalysis(title=papers[0].title,link=papers[0].link,doi=papers[0].doi,
        one_sentence_summary="这是用于演示报告格式的虚构样本，并非真实研究结论。",
        research_problem="如何把论文研究问题与基础概念关联？",core_mechanism="合成示例：晶界与原子扩散。",
        materials_knowledge="晶界",key_terms=["晶界"],score=0)
    nodes={"晶界":{"definition":"相邻晶粒的界面。","aliases":["grain boundary"],"chapter":"晶体缺陷","related":[],"children":[]}}
    with patch("term_enhancer.load_stable_knowledge",return_value=nodes), patch("term_enhancer.load_term_definitions",return_value=nodes), patch("term_enhancer.load_frontier_knowledge",return_value={}), patch("term_enhancer.load_pending_terms",return_value={"terms":{}}), patch("term_enhancer.save_json_object",side_effect=AssertionError("offline demo must not write")), patch("term_enhancer.save_unknown_terms",side_effect=AssertionError("offline demo must not write")):
        return render_report([result])
if __name__=="__main__":
    print(demo())
