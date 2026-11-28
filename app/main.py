import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .memory import Memory, router as memory_router
from .practice import PracticeStore, router as practice_router
from .tts import router as tts_router
from .voice import router as voice_router

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
DB_PATH = DATA_DIR / "app.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'demo',
    pattern_tag TEXT NOT NULL,
    original TEXT,
    correction TEXT,
    explanation TEXT,
    count INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'identified',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with closing(get_db()) as conn, conn:
        conn.executescript(SCHEMA)


def key_is_set() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.memory = Memory(DB_PATH)
    app.state.memory.initialize()
    app.state.practice = PracticeStore(app.state.memory)
    app.state.practice.initialize()
    if not key_is_set():
        print("WARNING: GEMINI_API_KEY is not set. App will run, AI features are off.")
    yield


app = FastAPI(title="Vaani Coach", lifespan=lifespan)
app.include_router(voice_router)
app.include_router(tts_router)
app.include_router(memory_router)
app.include_router(practice_router)


@app.get("/health")
def health():
    return {"status": "ok", "gemini_key_set": key_is_set(), "db": DB_PATH.exists()}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
