from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .chat import router as chat_router
from .kb import router as kb_router


app = FastAPI(title="AI对话增强服务")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/")
def root():
    return RedirectResponse(url="/ui/chat.html")

app.include_router(chat_router)
app.include_router(kb_router)

app.mount("/ui", StaticFiles(directory="frontend", html=True), name="ui")
