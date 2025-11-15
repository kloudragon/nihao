from typing import List, Dict, Optional
from pathlib import Path
import json
import re
import uuid


KB_DIR = Path("data/kb")
KB_DIR.mkdir(parents=True, exist_ok=True)


def _kb_path(kb_id: str) -> Path:
    return KB_DIR / f"{kb_id}.json"


def _load(kb_id: str) -> List[Dict]:
    p = _kb_path(kb_id)
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def _save(kb_id: str, items: List[Dict]) -> None:
    p = _kb_path(kb_id)
    with p.open("w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


def upsert(kb_id: str, docs: List[Dict[str, str]], mode: str = "add") -> int:
    items = _load(kb_id)
    if mode == "overwrite":
        ids = {d.get("source_id") for d in docs if d.get("source_id")}
        items = [it for it in items if it.get("source_id") not in ids]
    for d in docs:
        items.append({
            "item_id": d.get("item_id") or str(uuid.uuid4()),
            "source_id": d.get("source_id"),
            "role": d.get("role"),
            "content": d.get("content"),
            "importance": int(d.get("importance", 1)),
        })
    _save(kb_id, items)
    return len(docs)


def _tokenize(s: str) -> List[str]:
    text = (s or "").lower()
    # 提取英文/数字词
    words = re.findall(r"[a-z0-9]+", text)
    # 提取中文字符（CJK Unified Ideographs）
    chars = re.findall(r"[\u4e00-\u9fff]", text)
    return words + chars


def _jaccard(a: List[str], b: List[str]) -> float:
    sa, sb = set(a), set(b)
    inter = len(sa & sb)
    union = len(sa | sb)
    return (inter / union) if union else 0.0


def search(kb_id: str, query: str, top_k: int = 10, min_importance: Optional[int] = 1, max_importance: Optional[int] = 30) -> List[Dict]:
    items = _load(kb_id)
    qt = _tokenize(query)
    q_plain = (query or "").strip().lower()
    scored: List[Dict] = []
    for it in items:
        imp = int(it.get("importance", 1))
        if min_importance is not None and imp < min_importance:
            continue
        if max_importance is not None and imp > max_importance:
            continue
        content = it.get("content", "")
        tokens = _tokenize(content)
        sim = _jaccard(qt, tokens)
        # 子串匹配加权（适配中文无空格场景）
        c = content.lower()
        substr_bonus = 1.0 if q_plain and q_plain in c else 0.0
        score = (sim * 0.6 + substr_bonus * 0.4) * 0.7 + (imp / 30.0) * 0.3
        it_with_score = dict(it)
        it_with_score["score"] = float(score)
        scored.append(it_with_score)
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


def list_items(kb_id: str) -> List[Dict]:
    items = _load(kb_id)
    changed = False
    for it in items:
        if not it.get("item_id"):
            it["item_id"] = str(uuid.uuid4())
            changed = True
    if changed:
        _save(kb_id, items)
    return items


def update_item(kb_id: str, item_id: str, content: Optional[str] = None, importance: Optional[int] = None) -> bool:
    items = _load(kb_id)
    changed = False
    for it in items:
        if it.get("item_id") == item_id:
            if content is not None:
                it["content"] = content
            if importance is not None:
                it["importance"] = int(importance)
            changed = True
            break
    if changed:
        _save(kb_id, items)
    return changed


def delete_item(kb_id: str, item_id: str) -> bool:
    items = _load(kb_id)
    before = len(items)
    items = [it for it in items if it.get("item_id") != item_id]
    if len(items) != before:
        _save(kb_id, items)
        return True
    return False
