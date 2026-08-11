from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Tuple

from analyzer import PaperAnalysis
from term_enhancer import render_material_tree_for_text, render_unified_knowledge_sections


def render_report(analyses: List[PaperAnalysis]) -> str:
    lines: List[str] = [
        f"# Material Paper Radar Daily Report ({datetime.now().strftime('%Y-%m-%d')})",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"入选论文数量：{len(analyses)}",
        "",
        "## 今日学习建议",
        "先按评分从高到低阅读。每篇先看“标准知识点映射”，再读“核心机理”，最后回到教材复习对应概念。",
        "",
    ]

    if not analyses:
        lines += ["今日未生成有效论文分析。", ""]

    for idx, item in enumerate(analyses, 1):
        mapping = getattr(item, "target_knowledge_mapping", None)
        score_breakdown = getattr(item, "score_breakdown", {}) or {}
        key_terms = getattr(item, "key_terms", []) or []

        lines += [
            f"## {idx}. {item.title}",
            "",
            f"来源：{getattr(item, 'source', '') or '未知'}",
            "",
            f"层级：{getattr(item, 'category', '') or '未知'}",
            "",
            f"DOI：{getattr(item, 'doi', '') or '无'}",
            "",
            f"链接：{item.link}",
            "",
            f"评分：{item.score}/100",
            "",
            "### 论文摘要",
            item.one_sentence_summary or "未生成。",
            "",
            "### 推荐阅读顺序",
            item.learning_order or "先读摘要，再定位微观机理，最后回到教材复习对应概念。",
            "",
            "### 研究问题",
            item.research_problem or "未生成。",
            "",
            "### 核心结论",
            item.core_mechanism or "未生成。",
            "",
        ]
        combined_knowledge_text = " ".join(
            [
                item.materials_knowledge or "",
                item.exam_points or "",
                item.core_mechanism or "",
            ]
        )
        lines += render_material_tree_for_text(combined_knowledge_text, key_terms=key_terms)
        sections = render_unified_knowledge_sections(
            combined_knowledge_text,
            key_terms=key_terms,
            paper_title=item.title,
            paper_link=item.link,
            journal=getattr(item, "source", "") or "",
        )
        lines += [
            "### 材科基知识点",
            "",
        ]
        lines += sections["knowledge"] or ["未匹配到教材知识点。", ""]
        if sections["frontier"]:
            lines += ["### 前沿术语", ""]
            lines += sections["frontier"]
        if sections["pending"]:
            lines += ["### 未收录术语", ""]
            lines += sections["pending"]
        lines += [
            "### 工程价值",
            item.engineering_value or "未生成。",
            "",
        ]

        if mapping:
            lines += [
                "### 标准知识点映射",
                f"- 章节：{mapping.chapter_name}",
                f"- 概念：{mapping.specific_concept}",
                f"- 理由：{mapping.academic_reason}",
                "",
            ]

        if key_terms:
            lines += ["### 关键术语"]
            lines += [f"- {term}" for term in key_terms]
            lines += [""]

        if score_breakdown:
            lines += ["### 评分拆解"]
            lines += [f"- {key}: {value}/100" for key, value in score_breakdown.items()]
            lines += [""]

        lines += ["---", ""]

    return "\n".join(lines)


def write_report(analyses: List[PaperAnalysis], reports_dir: Path, timestamp: str) -> Tuple[Path, Path]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    content = render_report(analyses)

    historical_path = reports_dir / f"{timestamp}_daily_report.md"
    latest_path = reports_dir / "daily_report.md"

    historical_path.write_text(content, encoding="utf-8-sig")
    latest_path.write_text(content, encoding="utf-8-sig")
    return historical_path, latest_path
