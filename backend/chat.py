from typing import List, Dict
from fastapi import APIRouter, HTTPException
import os
import json
import urllib.request
import urllib.error

from .schemas import ChatRequest, ChatResponse, AddMessageRequest, EditMessageRequest, RegenerateRequest
from .storage import add_message, load_session, edit_message, get_message, list_sessions, create_session, delete_session
from .vector import search as kb_search


router = APIRouter(prefix="/chat", tags=["chat"])


def _combine_context(kb_ids: List[str], query: str, k: int, min_imp: int = 1, max_imp: int = 30) -> List[Dict]:
    collected = []
    for kb in kb_ids:
        res = kb_search(kb, query, top_k=k, min_importance=min_imp, max_importance=max_imp)
        for it in res:
            collected.append({
                "content": it.get("content"),
                "source_id": it.get("source_id"),
                "importance": it.get("importance", 1),
                "score": it.get("score", 0),
            })
    collected.sort(key=lambda x: (x.get("score", 0), x.get("importance", 1)), reverse=True)
    seen = set()
    unique = []
    for item in collected:
        sid = item.get("source_id") or item["content"][:128]
        if sid in seen:
            continue
        seen.add(sid)
        unique.append(item)
        if len(unique) >= k:
            break
    return unique


def _deepseek_chat(base_url: str, api_key: str, model: str, messages: List[Dict], temperature: float) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {"model": model, "messages": messages, "temperature": temperature}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"))
    req.add_header("Authorization", f"Bearer {api_key}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8") if e.fp else str(e)
        raise HTTPException(status_code=502, detail=detail)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
    return data["choices"][0]["message"]["content"]


@router.post("/invoke", response_model=ChatResponse)
def invoke(req: ChatRequest) -> ChatResponse:
    kb_ids = req.kb_ids or []
    context_items = _combine_context(kb_ids, req.input, req.top_k, req.min_importance, req.max_importance) if kb_ids else []
    system_prompt = "你必须严格遵循历史上下文及其重要性，优先采用高重要性内容作为依据。"
    messages = [{"role": "system", "content": system_prompt}]
    if context_items:
        ctx = "\n\n".join([i["content"] for i in context_items])
        messages.append({"role": "system", "content": f"上下文:\n{ctx}"})
    history = load_session(req.session_id)
    for m in history[-10:]:
        messages.append({"role": m.role, "content": m.content})
    messages.append({"role": "user", "content": req.input})
    base_url = req.model_base_url or os.getenv("DEEPSEEK_API_BASE")
    api_key = req.api_key or os.getenv("DEEPSEEK_API_KEY")
    if not base_url or not api_key:
        raise HTTPException(status_code=400, detail="缺少模型地址或密钥")
    reply = _deepseek_chat(base_url, api_key, req.model, messages, req.temperature)
    user_msg = add_message(req.session_id, "user", req.input, importance=1)
    assistant_msg = add_message(req.session_id, "assistant", reply, importance=1)
    used_ids = [i.get("source_id") for i in context_items if i.get("source_id")]
    return ChatResponse(reply=reply, used_context_ids=used_ids, message_id=assistant_msg.id)


@router.post("/message")
def add(req: AddMessageRequest) -> Dict:
    m = add_message(req.session_id, req.role, req.content, importance=req.importance)
    return {"id": m.id}


@router.patch("/{session_id}/messages/{message_id}")
def edit(session_id: str, message_id: str, body: EditMessageRequest) -> Dict:
    m = edit_message(session_id, message_id, body.content, body.importance)
    if not m:
        raise HTTPException(status_code=404, detail="消息不存在")
    return {"id": m.id, "importance": m.importance}


@router.post("/regenerate")
def regenerate(req: RegenerateRequest) -> Dict:
    target = get_message(req.session_id, req.message_id)
    if not target or target.role != "user":
        raise HTTPException(status_code=400, detail="仅支持针对用户消息重新生成")
    kb_ids = req.kb_ids or []
    context_items = _combine_context(kb_ids, target.content, req.top_k, req.min_importance, req.max_importance) if kb_ids else []
    system_prompt = "你必须严格遵循历史上下文及其重要性，优先采用高重要性内容作为依据。"
    messages = [{"role": "system", "content": system_prompt}]
    if context_items:
        ctx = "\n\n".join([i["content"] for i in context_items])
        messages.append({"role": "system", "content": f"上下文:\n{ctx}"})
    history = load_session(req.session_id)
    for m in history:
        messages.append({"role": m.role, "content": m.content})
        if m.id == req.message_id:
            break
    messages.append({"role": "user", "content": target.content})
    base_url = req.model_base_url or os.getenv("DEEPSEEK_API_BASE")
    api_key = req.api_key or os.getenv("DEEPSEEK_API_KEY")
    if not base_url or not api_key:
        raise HTTPException(status_code=400, detail="缺少模型地址或密钥")
    reply = _deepseek_chat(base_url, api_key, req.model, messages, req.temperature)
    assistant_msg = add_message(req.session_id, "assistant", reply, importance=1)
    used_ids = [i.get("source_id") for i in context_items if i.get("source_id")]
    return {"reply": reply, "message_id": assistant_msg.id, "used_context_ids": used_ids}


@router.get("/{session_id}/messages")
def list_messages(session_id: str) -> Dict:
    ms = load_session(session_id)
    return {"messages": [m.model_dump() for m in ms]}


@router.get("/sessions")
def sessions() -> Dict:
    return {"sessions": list_sessions()}


@router.post("/session")
def new_session() -> Dict:
    sid = create_session()
    return {"session_id": sid}


@router.delete("/session/{session_id}")
def remove_session(session_id: str) -> Dict:
    ok = delete_session(session_id)
    return {"deleted": ok}
