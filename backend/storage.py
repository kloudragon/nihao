from typing import List, Optional
from pathlib import Path
import json
import uuid
import time

from .schemas import Message


DATA_DIR = Path("data/sessions")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _session_path(session_id: str) -> Path:
    return DATA_DIR / f"{session_id}.json"


def load_session(session_id: str) -> List[Message]:
    p = _session_path(session_id)
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return [Message(**m) for m in raw]


def save_session(session_id: str, messages: List[Message]) -> None:
    p = _session_path(session_id)
    with p.open("w", encoding="utf-8") as f:
        json.dump([m.model_dump() for m in messages], f, ensure_ascii=False, indent=2)


def add_message(session_id: str, role: str, content: str, importance: int = 1) -> Message:
    messages = load_session(session_id)
    msg = Message(id=str(uuid.uuid4()), role=role, content=content, importance=importance)
    messages.append(msg)
    save_session(session_id, messages)
    return msg


def get_message(session_id: str, message_id: str) -> Optional[Message]:
    for m in load_session(session_id):
        if m.id == message_id:
            return m
    return None


def edit_message(session_id: str, message_id: str, content: Optional[str], importance: Optional[int]) -> Optional[Message]:
    messages = load_session(session_id)
    updated: Optional[Message] = None
    for i, m in enumerate(messages):
        if m.id == message_id:
            if content is not None:
                m.content = content
            if importance is not None:
                m.importance = importance
            m.edited = True
            messages[i] = m
            updated = m
            break
    if updated:
        save_session(session_id, messages)
    return updated


def list_sessions() -> List[dict]:
    out: List[dict] = []
    for p in DATA_DIR.glob("*.json"):
        sid = p.stem
        ms = load_session(sid)
        updated_at = 0.0
        title = "空会话"
        if ms:
            last = ms[-1]
            updated_at = last.created_at
            title = last.content[:40] if last.content else title
        else:
            try:
                updated_at = p.stat().st_mtime
            except Exception:
                updated_at = time.time()
        out.append({"session_id": sid, "updated_at": updated_at, "title": title})
    out.sort(key=lambda x: x["updated_at"], reverse=True)
    return out


def create_session() -> str:
    sid = str(uuid.uuid4())
    save_session(sid, [])
    return sid


def delete_session(session_id: str) -> bool:
    p = _session_path(session_id)
    if p.exists():
        p.unlink()
        return True
    return False
