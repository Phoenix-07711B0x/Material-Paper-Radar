from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent
TERM_FILE = PROJECT_ROOT / "config" / "term_definitions_sjtu.json"
UNKNOWN_FILE = PROJECT_ROOT / "config" / "unknown_terms.json"
STABLE_FILE = PROJECT_ROOT / "config" / "stable_knowledge.json"
FRONTIER_FILE = PROJECT_ROOT / "config" / "frontier_knowledge.json"
PENDING_FILE = PROJECT_ROOT / "config" / "pending_terms.json"

FRONTIER_SEEDS = {
    "lomer-cottrell lock": {
        "name": "Lomer-Cottrell Lock",
        "definition": "由位错反应形成的不可动位错锁，常阻碍后续位错运动。",
        "related": ["位错", "柏氏矢量", "滑移", "加工硬化"],
        "mapped_stable": ["晶体缺陷", "位错"],
        "confidence": "medium",
    },
    "suzuki segregation": {
        "name": "Suzuki Segregation",
        "definition": "溶质原子在层错等缺陷区域发生偏聚并改变局部能量状态的现象。",
        "related": ["层错", "层错能", "固溶体"],
        "mapped_stable": ["晶体缺陷", "层错"],
        "confidence": "medium",
    },
    "stacking fault tetrahedron": {
        "name": "Stacking Fault Tetrahedron",
        "definition": "由层错面围成的四面体形缺陷结构，常见于辐照或淬火后含大量空位的晶体中。",
        "related": ["层错", "空位", "晶体缺陷"],
        "mapped_stable": ["晶体缺陷", "层错", "空位"],
        "confidence": "medium",
    },
}


def load_term_definitions(path: Path = TERM_FILE) -> Dict[str, dict]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {}


def load_json_object(path: Path, default: Dict[str, Any]) -> Dict[str, Any]:
    if not path.exists():
        return default
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return default
    return data if isinstance(data, dict) else default


def save_json_object(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8-sig")


def load_stable_knowledge(path: Path = STABLE_FILE) -> Dict[str, dict]:
    data = load_json_object(path, {"nodes": {}})
    nodes = data.get("nodes", {})
    return nodes if isinstance(nodes, dict) else {}


def load_frontier_knowledge(path: Path = FRONTIER_FILE) -> Dict[str, dict]:
    data = load_json_object(path, {"nodes": {}})
    nodes = data.get("nodes", {})
    return nodes if isinstance(nodes, dict) else {}


def load_unknown_terms(path: Path = UNKNOWN_FILE) -> Dict[str, Any]:
    if not path.exists():
        return {"terms": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {"terms": {}}
    if not isinstance(data, dict):
        return {"terms": {}}
    data.setdefault("terms", {})
    return data


def save_unknown_terms(data: Dict[str, Any], path: Path = UNKNOWN_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8-sig")


def build_alias_index(terms: Dict[str, dict]) -> Dict[str, str]:
    index: Dict[str, str] = {}
    for term, meta in terms.items():
        index[term.lower()] = term
        for alias in meta.get("aliases", []) or []:
            if str(alias).strip():
                index[str(alias).lower()] = term
    return index


def build_stable_alias_index() -> Dict[str, str]:
    stable = load_stable_knowledge()
    if stable:
        return build_alias_index(stable)
    return build_alias_index(load_term_definitions())


def split_key_term(raw: str) -> List[str]:
    text = str(raw or "").strip()
    if not text:
        return []
    before_dash = re.split(r"\s+[—–-]\s+", text, maxsplit=1)[0].strip()
    candidates = [before_dash, text]
    match = re.match(r"(.+?)\s*[（(](.+?)[）)]", before_dash)
    if match:
        candidates.extend([match.group(1).strip(), match.group(2).strip()])
    return [item for item in candidates if item]


def extract_terms_from_text(text: str, key_terms: Iterable[str] | None = None) -> Tuple[List[str], List[str]]:
    alias_index = build_stable_alias_index()
    found: List[str] = []
    unknown: List[str] = []
    raw_text = str(text or "")

    for alias, standard in alias_index.items():
        if not alias:
            continue
        if re.search(re.escape(alias), raw_text, flags=re.IGNORECASE):
            if standard not in found:
                found.append(standard)

    for raw in key_terms or []:
        matched = False
        for candidate in split_key_term(raw):
            standard = alias_index.get(candidate.lower())
            if standard:
                matched = True
                if standard not in found:
                    found.append(standard)
        if not matched:
            candidate = split_key_term(raw)[0] if split_key_term(raw) else str(raw).strip()
            if candidate and candidate not in unknown:
                unknown.append(candidate)

    return found, unknown


def record_unknown_terms(unknown_terms: Iterable[str], paper_title: str, paper_link: str) -> None:
    data = load_unknown_terms()
    now = datetime.now().isoformat(timespec="seconds")
    for term in unknown_terms:
        term = str(term or "").strip()
        if not term:
            continue
        item = data["terms"].setdefault(
            term,
            {
                "term": term,
                "first_seen_at": now,
                "sources": [],
                "status": "待补充",
            },
        )
        source = {"title": paper_title, "link": paper_link}
        if source not in item["sources"]:
            item["sources"].append(source)
    save_unknown_terms(data)


def normalize_key(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def map_frontier_to_stable(term: str, context: str = "") -> List[str]:
    seed = FRONTIER_SEEDS.get(normalize_key(term))
    if seed:
        return seed.get("mapped_stable", [])

    stable = load_stable_knowledge()
    context_lower = f"{term} {context}".lower()
    mappings = []
    for name, meta in stable.items():
        aliases = [name] + list(meta.get("aliases", []) or [])
        if any(str(alias).lower() in context_lower for alias in aliases):
            mappings.append(name)
    return mappings[:3]


def load_pending_terms() -> Dict[str, Any]:
    data = load_json_object(PENDING_FILE, {"terms": {}})
    data.setdefault("terms", {})
    return data


def save_pending_terms(data: Dict[str, Any]) -> None:
    save_json_object(PENDING_FILE, data)


def upsert_pending_term(term: str, paper_title: str, paper_link: str, journal: str) -> None:
    data = load_pending_terms()
    now = datetime.now().isoformat(timespec="seconds")
    item = data["terms"].setdefault(
        term,
        {
            "term": term,
            "source_papers": [],
            "journals": [],
            "count": 0,
            "first_seen": now,
            "status": "pending_definition",
        },
    )
    item["count"] = int(item.get("count", 0)) + 1
    paper = {"title": paper_title, "link": paper_link}
    if paper_title and paper not in item["source_papers"]:
        item["source_papers"].append(paper)
    if journal and journal not in item["journals"]:
        item["journals"].append(journal)
    save_pending_terms(data)


def upsert_frontier_term(term: str, paper_title: str, paper_link: str, journal: str, context: str = "") -> dict | None:
    seed = FRONTIER_SEEDS.get(normalize_key(term))
    if not seed:
        upsert_pending_term(term, paper_title, paper_link, journal)
        return None

    data = load_json_object(FRONTIER_FILE, {"nodes": {}})
    data.setdefault("nodes", {})
    now = datetime.now().isoformat(timespec="seconds")
    node = data["nodes"].setdefault(
        seed["name"],
        {
            "name": seed["name"],
            "definition": seed["definition"],
            "source_papers": [],
            "journals": [],
            "first_seen": now,
            "last_seen": now,
            "related": seed.get("related", []),
            "mapped_stable": seed.get("mapped_stable", []),
            "status": "pending_review",
            "confidence": seed.get("confidence", "medium"),
            "count": 0,
        },
    )
    node["count"] = int(node.get("count", 0)) + 1
    node["last_seen"] = now
    paper = {"title": paper_title, "link": paper_link}
    if paper_title and paper not in node["source_papers"]:
        node["source_papers"].append(paper)
    if journal and journal not in node["journals"]:
        node["journals"].append(journal)
    if not node.get("mapped_stable"):
        node["mapped_stable"] = map_frontier_to_stable(term, context=context)
    save_json_object(FRONTIER_FILE, data)
    return node


def stars(importance: int) -> str:
    value = max(1, min(int(importance or 1), 5))
    return "★" * value + "☆" * (5 - value)


def render_tree_lines(root: str, nodes: Dict[str, dict], depth: int = 0, max_depth: int = 2) -> List[str]:
    if depth > max_depth or root not in nodes:
        return []
    prefix = "│  " * max(0, depth - 1) + ("├─ " if depth else "")
    lines = [f"{prefix}{root}"] if depth else [root]
    children = nodes[root].get("children", []) or []
    for child in children[:8]:
        if child in nodes:
            lines.extend(render_tree_lines(child, nodes, depth + 1, max_depth=max_depth))
        else:
            child_prefix = "│  " * depth + "├─ "
            lines.append(f"{child_prefix}{child}")
    return lines


def render_stable_node(term: str, index: int, nodes: Dict[str, dict]) -> List[str]:
    meta = nodes.get(term, {})
    importance = int(meta.get("importance", 1))
    lines = [
        f"{index}. {term} {stars(importance)}",
        "",
        "教材定义：",
        meta.get("definition", "待复核。"),
        "",
        "所属章节：",
        meta.get("chapter", "待复核"),
        "",
    ]

    if importance <= 3:
        lines.extend(
            [
                "一句说明：",
                meta.get("memorization", "待复核。"),
                "",
                "--------------------------------",
                "",
            ]
        )
        return lines

    lines.extend(
        [
            "考研背诵版：",
            meta.get("memorization", "待复核。"),
            "",
        ]
    )
    if importance >= 5:
        lines.extend(
            [
        "重要程度：",
                stars(importance),
        "",
            ]
        )

    children = meta.get("children", []) or []
    if children:
        limit = 10 if importance >= 5 else 5
        lines.extend(["核心分类/子知识点：", *[f"- {child}" for child in children[:limit]], ""])
    key_concepts = [item for item in (meta.get("related", []) or []) if item in nodes]
    if key_concepts and importance >= 5:
        lines.extend(["关键概念：", *[f"- {item}" for item in key_concepts[:8]], ""])
    exam = meta.get("exam_points", []) or []
    if exam:
        limit = 8 if importance >= 5 else 3
        lines.extend(["常考内容：", *[f"- {item}" for item in exam[:limit]], ""])
    related = meta.get("related", []) or []
    if related:
        lines.extend(["关联知识：", "、".join(related), ""])
    tree_lines = render_tree_lines(term, nodes)
    if len(tree_lines) > 1 and importance >= 5:
        lines.extend(["知识树展开：", "```text", *tree_lines, "```", ""])
    lines.extend(["--------------------------------", ""])
    return lines


def render_frontier_blocks(nodes: List[dict]) -> List[str]:
    if not nodes:
        return []
    lines: List[str] = []
    for node in nodes:
        mapped = node.get("mapped_stable", []) or []
        lines.extend(
            [
                node.get("name", "未命名术语"),
                "",
                "定义：",
                node.get("definition", "待复核。"),
                "",
                "对应教材知识：",
                " → ".join(mapped) if mapped else "待映射",
                "",
                "考研关联：",
                "★★★★★" if mapped else "★★☆☆☆",
                "",
                "审核状态：",
                node.get("status", "pending_review"),
                "",
            ]
        )
    return lines


def sorted_stable_terms(found: Iterable[str], nodes: Dict[str, dict]) -> List[str]:
    unique = list(dict.fromkeys(term for term in found if term in nodes))
    return sorted(
        unique,
        key=lambda term: (
            -int(nodes.get(term, {}).get("importance", 1)),
            nodes.get(term, {}).get("chapter", ""),
            term,
        ),
    )


def render_unified_knowledge_sections(
    text: str,
    key_terms: Iterable[str] | None = None,
    paper_title: str = "",
    paper_link: str = "",
    journal: str = "",
) -> Dict[str, List[str]]:
    stable = load_stable_knowledge()
    nodes = stable or load_term_definitions()
    found, unknown = extract_terms_from_text(text, key_terms=key_terms)
    stable_terms = sorted_stable_terms(found, nodes)

    knowledge_lines: List[str] = []
    for index, term in enumerate(stable_terms, start=1):
        knowledge_lines.extend(render_stable_node(term, index, nodes))

    frontier_nodes: List[dict] = []
    pending_terms: List[str] = []
    for term in unknown:
        node = upsert_frontier_term(term, paper_title, paper_link, journal, context=text)
        if node:
            frontier_nodes.append(node)
        else:
            pending_terms.append(term)

    pending_lines: List[str] = []
    if pending_terms:
        pending_lines.extend([f"- {term}" for term in pending_terms])
        pending_lines.append("")

    return {
        "knowledge": knowledge_lines,
        "frontier": render_frontier_blocks(frontier_nodes),
        "pending": pending_lines,
        "stable_terms": stable_terms,
    }


def render_term_blocks(
    text: str,
    key_terms: Iterable[str] | None = None,
    paper_title: str = "",
    paper_link: str = "",
    journal: str = "",
) -> List[str]:
    stable = load_stable_knowledge()
    terms = stable or load_term_definitions()
    found, unknown = extract_terms_from_text(text, key_terms=key_terms)

    lines: List[str] = []
    frontier_nodes: List[dict] = []
    pending_terms: List[str] = []
    for index, term in enumerate(found, start=1):
        lines.extend(render_stable_node(term, index, terms))

    if unknown:
        for term in unknown:
            node = upsert_frontier_term(term, paper_title, paper_link, journal, context=text)
            if node:
                frontier_nodes.append(node)
            else:
                pending_terms.append(term)

    lines.extend(render_frontier_blocks(frontier_nodes))
    if pending_terms:
        lines.extend(["待补充术语", ""])
        lines.extend([f"- {term}" for term in pending_terms])
        lines.append("")

    return lines


def render_material_tree_for_text(text: str, key_terms: Iterable[str] | None = None) -> List[str]:
    stable = load_stable_knowledge()
    found, _ = extract_terms_from_text(text, key_terms=key_terms)
    roots = []
    for term in found:
        chapter = stable.get(term, {}).get("chapter", "")
        if "晶体缺陷" in chapter and "晶体缺陷" not in roots:
            roots.append("晶体缺陷")
        elif "固体结构" in chapter and "晶体结构" not in roots:
            roots.append("晶体结构")
        elif "原子及分子" in chapter and "扩散" not in roots:
            roots.append("扩散")
        elif "凝固" in chapter and "凝固" not in roots:
            roots.append("凝固")
        elif "相图" in chapter and "相图" not in roots:
            roots.append("相图")
        elif "亚稳态" in chapter and "固态相变" not in roots:
            roots.append("固态相变")
        elif "变形和再结晶" in chapter:
            for root in ["强化机制", "回复", "再结晶"]:
                if root in stable and root not in roots:
                    roots.append(root)
    if not roots:
        return []
    lines = ["### 材料基础知识树", "", "```text"]
    for root in roots[:4]:
        lines.extend(render_tree_lines(root, stable, max_depth=3))
        lines.append("")
    lines.extend(["```", ""])
    return lines


def term_stats() -> Dict[str, int]:
    terms = load_term_definitions()
    chapters = {meta.get("chapter", "") for meta in terms.values() if meta.get("chapter")}
    unknown = load_unknown_terms()
    stable = load_stable_knowledge()
    frontier = load_frontier_knowledge()
    pending = load_pending_terms()
    return {
        "terms": len(terms),
        "chapters": len(chapters),
        "unknown_terms": len(unknown.get("terms", {})),
        "stable_nodes": len(stable),
        "frontier_nodes": len(frontier),
        "pending_terms": len(pending.get("terms", {})),
    }
