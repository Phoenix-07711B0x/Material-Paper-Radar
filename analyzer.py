from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Union

from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from fetch_arxiv import Paper

LOGGER = logging.getLogger(__name__)

TextValue = Union[str, List[str]]

SCORE_KEYS = (
    "材料基础价值",
    "微观机理深度",
    "工程应用价值",
    "基础理论相关度",
    "前沿学术价值",
)

DEFAULT_SCORE_BREAKDOWN = {key: 0 for key in SCORE_KEYS}

DEFAULT_MAPPING = {
    "chapter_name": "无对应基础知识点",
    "specific_concept": "无对应基础知识点",
    "academic_reason": "论文内容无法与给定两校融合标准知识点列表建立可靠对应，故不进行强行映射。",
}

ALLOWED_CHAPTERS = {
    "无对应基础知识点",
    "固体结构与点阵缺陷",
    "线缺陷与面缺陷（位错与界面理论）",
    "固体中的扩散",
    "熔体凝固、相图与材料制备基础",
    "材料的塑性变形、力学性能与再结晶",
    "固态相变与前沿物理基础",
}

STANDARD_KNOWLEDGE_LIST = """
1. 固体结构与点阵缺陷：空间点阵、晶胞、晶面指数、晶向指数、倒易点阵、固溶体、金属化合物、空位、间隙原子、Schottky缺陷、Frenkel缺陷。
2. 线缺陷与面缺陷（位错与界面理论）：刃型位错、螺型位错、柏氏矢量、滑移、攀移、交滑移、派纳尔力、F-R源、Frank准则、晶界、相界、共格/半共格/非共格界面。
3. 固体中的扩散：菲克第一定律、菲克第二定律、间隙扩散、空位扩散、Kirkendall效应、扩散激活能、Arrhenius公式、温度/缺陷/成分对扩散的影响。
4. 熔体凝固、相图与材料制备基础：过冷度、均匀形核、非均匀形核、临界晶核半径、形核功、晶体长大、匀晶/共晶/包晶相图、杠杆定律、成分过冷、三元相图。
5. 材料的塑性变形、力学性能与再结晶：滑移、孪生、多晶体变形、晶界强化、Hall-Petch关系、固溶强化、Orowan强化、加工硬化、形变织构、回复、再结晶、Zener钉扎。
6. 固态相变与前沿物理基础：形核与长大、应变能、脱溶分解、G-P区、调幅分解、共析转变、珠光体、马氏体相变、贝氏体、能带理论、介电与磁学性质。
""".strip()

SYSTEM_PROMPT = "你是一个严格的材料科学论文分类与学术解析器，只输出可解析 JSON。"

OUTPUT_FORMAT_WARNING = """
【OUTPUT FORMAT WARNING】:
The value of the "exam_points" (or your knowledge mapping field) MUST be a pure string. Do NOT wrap the standard knowledge points in a JSON array/list (do not use brackets like ['point1', 'point2']). Even if multiple points are relevant, concatenate them into a single string separated by commas.
""".strip()


class ScreeningResult(BaseModel):
    title: str = ""
    link: str = ""
    keep: bool = False
    screening_score: int = Field(default=0, ge=0, le=100)
    reason: str = ""


class KnowledgeMapping(BaseModel):
    chapter_name: TextValue = Field(default="无对应基础知识点")
    specific_concept: TextValue = Field(default="无对应基础知识点")
    academic_reason: TextValue = Field(default="")

    @field_validator("chapter_name", "specific_concept", "academic_reason", mode="before")
    @classmethod
    def normalize_mapping_text_fields(cls, value: Any) -> str:
        return normalize_text(value)

    @model_validator(mode="after")
    def lock_to_allowed_chapters(self) -> "KnowledgeMapping":
        self.chapter_name = normalize_text(self.chapter_name)
        self.specific_concept = normalize_text(self.specific_concept)
        self.academic_reason = normalize_text(self.academic_reason)

        if self.chapter_name not in ALLOWED_CHAPTERS:
            self.chapter_name = "无对应基础知识点"
            self.specific_concept = "无对应基础知识点"
            self.academic_reason = "模型输出的章节不在标准知识点列表中，已按规则判定为无对应基础知识点。"

        if self.chapter_name == "无对应基础知识点":
            self.specific_concept = "无对应基础知识点"
            if not self.academic_reason:
                self.academic_reason = DEFAULT_MAPPING["academic_reason"]
        return self


class PaperAnalysis(BaseModel):
    title: str = ""
    link: str = ""
    source: str = ""
    doi: str = ""
    publisher: str = ""
    category: str = ""
    priority: int = 100
    one_sentence_summary: TextValue = ""
    research_problem: TextValue = ""
    core_mechanism: TextValue = ""
    materials_knowledge: TextValue = ""
    exam_points: TextValue = ""
    engineering_value: TextValue = ""
    learning_order: TextValue = ""
    score: int = Field(default=0, ge=0, le=100)
    key_terms: List[str] = Field(default_factory=list)
    score_breakdown: Dict[str, int] = Field(default_factory=lambda: dict(DEFAULT_SCORE_BREAKDOWN))
    target_knowledge_mapping: KnowledgeMapping = Field(default_factory=KnowledgeMapping)

    @field_validator(
        "one_sentence_summary",
        "research_problem",
        "core_mechanism",
        "materials_knowledge",
        "exam_points",
        "engineering_value",
        "learning_order",
        mode="before",
    )
    @classmethod
    def normalize_text_fields(cls, value: Any) -> str:
        return normalize_text(value)

    @field_validator("key_terms", mode="before")
    @classmethod
    def validate_key_terms(cls, value: Any) -> List[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            value = [value]
        cleaned = [normalize_text(item).strip() for item in value if normalize_text(item).strip()]
        return cleaned[:5]

    @field_validator("score_breakdown", mode="before")
    @classmethod
    def validate_score_breakdown(cls, value: Any) -> Dict[str, int]:
        if not isinstance(value, dict):
            return dict(DEFAULT_SCORE_BREAKDOWN)
        fixed: Dict[str, int] = {}
        for key in SCORE_KEYS:
            try:
                raw_score = value.get(key, value.get("考研大纲相关度", 0) if key == "基础理论相关度" else 0)
                score = int(raw_score)
            except (TypeError, ValueError):
                score = 0
            fixed[key] = max(0, min(score, 100))
        return fixed

    @model_validator(mode="after")
    def normalize_after_validation(self) -> "PaperAnalysis":
        self.one_sentence_summary = normalize_text(self.one_sentence_summary)
        self.research_problem = normalize_text(self.research_problem)
        self.core_mechanism = normalize_text(self.core_mechanism)
        self.materials_knowledge = normalize_text(self.materials_knowledge)
        self.exam_points = normalize_text(self.exam_points)
        self.engineering_value = normalize_text(self.engineering_value)
        self.learning_order = normalize_text(self.learning_order)

        mapping = self.target_knowledge_mapping
        if not self.materials_knowledge:
            self.materials_knowledge = (
                f"{mapping.chapter_name} / {mapping.specific_concept}：{mapping.academic_reason}"
            )
        if not self.exam_points:
            self.exam_points = "无对应基础知识点。"
        if not self.learning_order:
            self.learning_order = "先读标题和摘要，再定位微观机制，最后回到教材章节复习对应概念。"
        if not self.score:
            values = list(self.score_breakdown.values())
            self.score = round(sum(values) / len(values)) if values else 0
        return self


def normalize_text(value: Any, separator: str = "，") -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        flattened = [normalize_text(item, separator=separator) for item in value]
        return separator.join([item for item in flattened if item])
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            text = normalize_text(item, separator=separator)
            if text:
                parts.append(f"{key}: {text}")
        return separator.join(parts)
    return str(value).strip()


def strip_json_fences(content: str) -> str:
    text = (content or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def make_client() -> OpenAI:
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key or api_key == "your_deepseek_api_key_here":
        raise RuntimeError("DEEPSEEK_API_KEY is missing. Fill the project .env first.")
    return OpenAI(
        api_key=api_key,
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").strip(),
        timeout=120,
    )


def build_screening_prompt(papers: List[Paper], top_n: int) -> str:
    payload = [
        {
            "title": paper.title,
            "link": paper.link,
            "source": getattr(paper, "source", ""),
            "doi": getattr(paper, "doi", ""),
            "category": getattr(paper, "category", ""),
            "summary": paper.summary[:1200],
        }
        for paper in papers
    ]
    return f"""
你是材料科学论文初筛助手。请只根据标题和摘要，挑出最值得进入深度学习日报的论文。

评分倾向：
- 高分给：位错、晶界、扩散、相变、凝固、相图、强化机制、塑性变形、再结晶、微观组织演化。
- 降低分给：纯应用展示、纯电化学、纯传感器、纯催化、仅有算法包装但缺少材料机理的论文。

请返回 JSON：
{{
  "papers": [
    {{"title": "标题", "link": "链接", "keep": true, "screening_score": 80, "reason": "进入深度分析的原因"}}
  ]
}}

最多 keep {top_n} 篇。论文列表：
{json.dumps(payload, ensure_ascii=False)}
""".strip()


def build_deep_prompt(paper: Paper) -> str:
    return f"""
你是一个严格的材料科学论文分类与学术解析器。
请阅读以下论文的标题和摘要：
【标题】：{paper.title}
【来源】：{getattr(paper, "source", "")}
【DOI】：{getattr(paper, "doi", "")}
【摘要】：{paper.summary}

【硬性任务】：
请仔细研读上述论文的微观机理，并将其与下方给出的【两校融合标准知识点列表】进行精准连线。如果论文内容偏向宏观应用、纯电化学、电催化或传感器等教材以外的领域，导致无法与列表匹配，你必须在 target_knowledge_mapping 中输出 "无对应基础知识点"，绝对不允许自己编造任何教材大纲以外的名词或概念。

【两校融合标准知识点列表】：
{STANDARD_KNOWLEDGE_LIST}

必须输出且仅输出一个 JSON object：
{{
  "title": "{paper.title}",
  "link": "{paper.link}",
  "one_sentence_summary": "用本科材料专业学生能理解的话解释论文，不要复述标题",
  "research_problem": "这篇论文试图解决什么问题，为什么重要",
  "core_mechanism": "只用标准材料科学基础语言解释微观机理；不要引入电化学、腐蚀、催化知识映射",
  "materials_knowledge": "围绕 target_knowledge_mapping 写教材知识点对齐说明；如果无对应基础知识点，则说明无法强行映射",
  "exam_points": "兼容旧数据的字段，列出最多3个相关材料基础理论要点；无对应则写无对应基础知识点",
  "engineering_value": "未来应用场景、改进点、距离产业化多远",
  "learning_order": "建议学习顺序：先看什么教材概念，再看论文哪个机制，最后思考什么问题",
  "key_terms": ["英文术语 (中文翻译) — 一句话结合教材概念的解释"],
  "score_breakdown": {{
    "材料基础价值": 0,
    "微观机理深度": 0,
    "工程应用价值": 0,
    "基础理论相关度": 0,
    "前沿学术价值": 0
  }},
  "target_knowledge_mapping": {{
    "chapter_name": "只能从六个章节名或无对应基础知识点中选择",
    "specific_concept": "只能引用上述列表中的具体教材微观机理/定理/公式，或无对应基础知识点",
    "academic_reason": "结合论文摘要，用纯学术语言解释为何匹配该知识点"
  }},
  "score": 0
}}

{OUTPUT_FORMAT_WARNING}
""".strip()


def screen_papers(client: OpenAI, model: str, papers: List[Paper], top_n: int) -> List[Paper]:
    if not papers:
        return []
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是严格的材料科学论文初筛器，只输出可解析 JSON。"},
                {"role": "user", "content": build_screening_prompt(papers, top_n)},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            extra_body={"thinking": {"type": "disabled"}},
        )
        data = json.loads(strip_json_fences(response.choices[0].message.content or "{}"))
        results = [ScreeningResult.model_validate(item) for item in data.get("papers", [])]
        kept_links = [
            item.link for item in sorted(results, key=lambda x: x.screening_score, reverse=True)
            if item.keep
        ][:top_n]
        by_link = {paper.link: paper for paper in papers}
        selected = [by_link[link] for link in kept_links if link in by_link]
        if selected:
            return selected
    except Exception:
        LOGGER.exception("Screening failed; falling back to first papers.")
    return papers[:top_n]


def fallback(paper: Paper, reason: str) -> PaperAnalysis:
    return PaperAnalysis(
        title=paper.title,
        link=paper.link,
        source=getattr(paper, "source", ""),
        doi=getattr(paper, "doi", ""),
        publisher=getattr(paper, "publisher", ""),
        category=getattr(paper, "category", ""),
        priority=getattr(paper, "priority", 100),
        one_sentence_summary="DeepSeek 分析失败，已保留论文基础信息供人工阅读。",
        research_problem=f"暂未生成。失败原因：{reason}",
        core_mechanism="暂未生成。建议人工阅读摘要，优先判断是否涉及点缺陷、位错、扩散、凝固、相图、塑性变形、再结晶或固态相变。",
        materials_knowledge="无对应基础知识点：模型未能给出可靠映射。",
        exam_points="无对应基础知识点。",
        engineering_value="暂未生成。",
        learning_order="先人工阅读摘要，再回到材料科学基础教材寻找对应章节。",
        score=0,
        key_terms=[],
        score_breakdown=dict(DEFAULT_SCORE_BREAKDOWN),
        target_knowledge_mapping=KnowledgeMapping(**DEFAULT_MAPPING),
    )


def analyze_one_paper(client: OpenAI, model: str, paper: Paper) -> PaperAnalysis:
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_deep_prompt(paper)},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            extra_body={"thinking": {"type": "disabled"}},
        )
        data = json.loads(strip_json_fences(response.choices[0].message.content or "{}"))
        if not isinstance(data, dict):
            raise ValueError("DeepSeek returned non-object JSON.")
        data.setdefault("title", paper.title)
        data.setdefault("link", paper.link)
        data.setdefault("source", getattr(paper, "source", ""))
        data.setdefault("doi", getattr(paper, "doi", ""))
        data.setdefault("publisher", getattr(paper, "publisher", ""))
        data.setdefault("category", getattr(paper, "category", ""))
        data.setdefault("priority", getattr(paper, "priority", 100))
        data.setdefault("score_breakdown", dict(DEFAULT_SCORE_BREAKDOWN))
        data.setdefault("target_knowledge_mapping", dict(DEFAULT_MAPPING))
        data.setdefault("key_terms", [])
        return PaperAnalysis.model_validate(data)
    except (json.JSONDecodeError, ValidationError, ValueError, Exception) as exc:
        LOGGER.exception("DeepSeek analysis failed for paper: %s", paper.title)
        return fallback(paper, str(exc))


def analyze_papers(papers: List[Paper], top_n: int = 5) -> List[PaperAnalysis]:
    if not papers:
        return []

    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat"
    client = make_client()

    selected_papers = screen_papers(client, model, papers, top_n=top_n)
    LOGGER.info("Screening selected %d/%d papers for deep analysis", len(selected_papers), len(papers))

    analyses = []
    for index, paper in enumerate(selected_papers, start=1):
        LOGGER.info("Deep analyzing paper %d/%d: %s", index, len(selected_papers), paper.title)
        analyses.append(analyze_one_paper(client, model, paper))

    analyses.sort(key=lambda item: item.score, reverse=True)
    return analyses[:top_n]
