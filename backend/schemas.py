from typing import List, Optional, Literal
from pydantic import BaseModel, Field
import time


class Message(BaseModel):
    id: str
    role: Literal["user", "assistant", "system"]
    content: str
    importance: int = Field(default=1, ge=1, le=30)
    edited: bool = False
    created_at: float = Field(default_factory=lambda: time.time())


class ChatRequest(BaseModel):
    session_id: str
    input: str
    kb_ids: Optional[List[str]] = None
    model_base_url: Optional[str] = None
    api_key: Optional[str] = None
    model: str = "deepseek-chat"
    temperature: float = 0.2
    top_k: int = 6
    min_importance: int = 1
    max_importance: int = 30


class ChatResponse(BaseModel):
    reply: str
    used_context_ids: List[str] = []
    message_id: str


class EditMessageRequest(BaseModel):
    content: Optional[str] = None
    importance: Optional[int] = Field(default=None, ge=1, le=30)


class AddMessageRequest(BaseModel):
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    importance: int = Field(default=1, ge=1, le=30)


class RegenerateRequest(BaseModel):
    session_id: str
    message_id: str
    kb_ids: Optional[List[str]] = None
    model_base_url: str
    api_key: str
    model: str = "deepseek-chat"
    temperature: float = 0.2
    top_k: int = 6
    min_importance: int = 1
    max_importance: int = 30


class KbCreateRequest(BaseModel):
    kb_id: str
    name: Optional[str] = None


class KbUpsertItem(BaseModel):
    source_id: Optional[str] = None
    role: Optional[str] = None
    content: str
    importance: int = Field(default=1, ge=1, le=30)


class KbUpsertRequest(BaseModel):
    kb_id: str
    session_id: Optional[str] = None
    message_ids: Optional[List[str]] = None
    items: Optional[List[KbUpsertItem]] = None
    mode: Literal["add", "overwrite"] = "add"


class KbSearchRequest(BaseModel):
    kb_id: str
    query: str
    min_importance: Optional[int] = 1
    max_importance: Optional[int] = 30
    top_k: int = 10
