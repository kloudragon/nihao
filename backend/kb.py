from typing import Dict
from fastapi import APIRouter, HTTPException, UploadFile, File, Form

from .schemas import KbCreateRequest, KbUpsertRequest, KbSearchRequest
from .storage import load_session, list_sessions
from .vector import upsert, search, KB_DIR, list_items, update_item, delete_item
import json
import shutil


router = APIRouter(prefix="/kb", tags=["kb"])


@router.post("/create")
def create_kb(req: KbCreateRequest) -> Dict:
    p = KB_DIR / req.kb_id
    p.mkdir(parents=True, exist_ok=True)
    # 同时创建一个空JSON文件以统一数据来源
    json_path = KB_DIR / f"{req.kb_id}.json"
    if not json_path.exists():
        json_path.write_text("[]", encoding="utf-8")
    return {"kb_id": req.kb_id}


@router.get("/list")
def list_kb() -> Dict:
    names = set()
    for d in KB_DIR.glob("*"):
        if d.is_dir():
            names.add(d.name)
    for f in KB_DIR.glob("*.json"):
        names.add(f.stem)
    return {"kbs": sorted(names)}


@router.post("/upsert")
def upsert_kb(req: KbUpsertRequest) -> Dict:
    docs = []
    if req.items:
        for it in req.items:
            docs.append(it.model_dump())
    if req.session_id and req.message_ids:
        history = load_session(req.session_id)
        for m in history:
            if m.id in req.message_ids:
                docs.append({
                    "source_id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "importance": m.importance,
                })
    if not docs:
        raise HTTPException(status_code=400, detail="无可嵌入内容")
    count = upsert(req.kb_id, docs, mode=req.mode)
    return {"upserted": count}


@router.post("/search")
def search_kb(req: KbSearchRequest) -> Dict:
    docs = search(
        req.kb_id,
        req.query,
        top_k=req.top_k,
        min_importance=req.min_importance,
        max_importance=req.max_importance,
    )
    return {
        "results": [
            {
                "source_id": d.get("source_id"),
                "role": d.get("role"),
                "content": d.get("content"),
                "importance": d.get("importance"),
                "score": d.get("score", 0),
            }
            for d in docs
        ]
    }


@router.post("/build")
def build_kb(req: KbCreateRequest) -> Dict:
    p = KB_DIR / req.kb_id
    p.mkdir(parents=True, exist_ok=True)
    items = []
    for s in list_sessions():
        ms = load_session(s["session_id"])
        for m in ms:
            items.append({
                "source_id": m.id,
                "role": m.role,
                "content": m.content,
                "importance": m.importance,
            })
    if not items:
        return {"kb_id": req.kb_id, "upserted": 0}
    count = upsert(req.kb_id, items, mode="overwrite")
    return {"kb_id": req.kb_id, "upserted": count}


@router.delete("/delete")
def delete_kb(kb_id: str) -> Dict:
    # 删除 JSON 文件
    json_path = KB_DIR / f"{kb_id}.json"
    json_deleted = False
    if json_path.exists():
        json_path.unlink()
        json_deleted = True
    # 删除目录（若存在）
    dir_path = KB_DIR / kb_id
    dir_deleted = False
    if dir_path.exists() and dir_path.is_dir():
        try:
            shutil.rmtree(dir_path)
            dir_deleted = True
        except Exception:
            dir_deleted = False
    return {"deleted": (json_deleted or dir_deleted)}


@router.get("/items")
def kb_items(kb_id: str) -> Dict:
    return {"items": list_items(kb_id)}


@router.patch("/item/{item_id}")
def kb_item_update(item_id: str, kb_id: str, content: str | None = None, importance: int | None = None) -> Dict:
    ok = update_item(kb_id, item_id, content=content, importance=importance)
    if not ok:
        raise HTTPException(status_code=404, detail="项不存在")
    return {"updated": True}


@router.delete("/item/{item_id}")
def kb_item_delete(item_id: str, kb_id: str) -> Dict:
    ok = delete_item(kb_id, item_id)
    return {"deleted": ok}


def _read_docx_bytes(data: bytes) -> str:
    try:
        import zipfile
        import io
        import re
        buf = io.BytesIO(data)
        with zipfile.ZipFile(buf) as z:
            names = z.namelist()
            text = ""
            # 1) 优先使用主文档
            if "word/document.xml" in names:
                xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
                xml = xml.replace("</w:p>", "\n").replace("<w:tab/>", "\t")
                text = re.sub(r"<[^>]+>", "", xml)
            # 2) 回退：遍历所有 word/*.xml 提取 w:t 文本
            if not text.strip():
                chunks: list[str] = []
                for n in names:
                    if n.startswith("word/") and n.endswith(".xml"):
                        xml = z.read(n).decode("utf-8", errors="ignore")
                        ts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", xml)
                        if ts:
                            chunks.extend(ts)
                        if "</w:p>" in xml:
                            chunks.append("\n")
                text = "".join(chunks)
            return text
    except Exception:
        return ""


def _read_pdf_bytes(data: bytes) -> str:
    try:
        import PyPDF2
    except Exception:
        return ""
    import io
    reader = PyPDF2.PdfReader(io.BytesIO(data))
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)


 


@router.post("/upload_b64")
def kb_upload_b64(payload: Dict) -> Dict:
    kb_id = payload.get("kb_id")
    importance = int(payload.get("importance", 1))
    name = payload.get("filename") or ""
    data_b64 = payload.get("data_base64") or ""
    if not kb_id or not data_b64:
        raise HTTPException(status_code=400, detail="缺少参数")
    import base64
    data = base64.b64decode(data_b64)
    ext = name.split(".")[-1].lower()
    error = None
    if ext == "docx":
        content = _read_docx_bytes(data)
        if not content:
            error = "DOCX解析失败"
    elif ext == "pdf":
        content = _read_pdf_bytes(data)
        if not content:
            error = "PDF解析失败或未安装解析库"
    elif ext in ("txt", "md"):
        content = data.decode("utf-8", errors="ignore")
    else:
        content = ""
        error = "不支持的文件类型"
    chunks = []
    step = 1000
    run_id = str(uuid.uuid4())
    for i in range(0, len(content), step):
        part = content[i:i+step].strip()
        if part:
            chunks.append({
                "item_id": f"{run_id}:{i}",
                "source_id": f"{name}:{i}",
                "role": "system",
                "content": part,
                "importance": int(importance),
            })
    count = upsert(kb_id, chunks, mode="overwrite")
    return {"added": count}


@router.post("/parse_b64")
def kb_parse_b64(payload: Dict) -> Dict:
    kb_id = payload.get("kb_id")
    importance = int(payload.get("importance", 1))
    name = payload.get("filename") or ""
    data_b64 = payload.get("data_base64") or ""
    if not kb_id or not data_b64:
        raise HTTPException(status_code=400, detail="缺少参数")
    import base64
    data = base64.b64decode(data_b64)
    ext = name.split(".")[-1].lower()
    if ext == "docx":
        content = _read_docx_bytes(data)
    elif ext == "pdf":
        content = _read_pdf_bytes(data)
        if not content:
            raise HTTPException(status_code=400, detail="PDF解析失败或未安装解析库")
    elif ext in ("txt", "md"):
        content = data.decode("utf-8", errors="ignore")
    else:
        raise HTTPException(status_code=400, detail="不支持的文件类型")
    chunks = []
    step = 1000
    run_id = str(uuid.uuid4())
    for i in range(0, len(content), step):
        part = content[i:i+step].strip()
        if part:
            chunks.append({
                "item_id": f"{run_id}:{i}",
                "source_id": f"{name}:{i}",
                "role": "system",
                "content": part,
                "importance": int(importance),
            })
    return {"items": chunks, "error": error}
