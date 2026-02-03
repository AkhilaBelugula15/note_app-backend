from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timezone
import threading
import json
import os
import time

router = APIRouter()

ROOT = os.path.dirname(os.path.dirname(__file__))
NOTES_PATH = os.path.join(ROOT, 'db', 'notes.json')

# file lock
_lock = threading.Lock()

# simple global rate limiter (timestamps of creations)
_creation_timestamps: List[float] = []
_RATE_LIMIT = 5
_RATE_WINDOW = 60  # seconds


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _next_id(notes: List[dict]) -> int:
    max_id = 0
    for n in notes:
        try:
            nid = int(n.get('id'))
        except Exception:
            continue
        if nid > max_id:
            max_id = nid
    return max_id + 1


def _ensure_file():
    folder = os.path.join(ROOT, 'db')
    os.makedirs(folder, exist_ok=True)
    if not os.path.exists(NOTES_PATH):
        with open(NOTES_PATH, 'w', encoding='utf-8') as f:
            json.dump([], f)


def _load_notes():
    _ensure_file()
    with _lock:
        with open(NOTES_PATH, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except Exception:
                return []


def _save_notes(notes):
    with _lock:
        with open(NOTES_PATH, 'w', encoding='utf-8') as f:
            json.dump(notes, f, ensure_ascii=False, indent=2)


class NoteCreate(BaseModel):
    title: str = Field(...)
    content: str = Field(...)


class NoteUpdate(BaseModel):
    title: Optional[str]
    content: Optional[str]


class NoteOut(BaseModel):
    id: int
    title: str
    content: str
    created_at: str
    updated_at: str


def _normalize(s: str) -> str:
    return ' '.join(s.split()).lower()


@router.post('/notes', response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteCreate):
    title = payload.title.strip()
    content = payload.content.strip()
    if not title:
        raise HTTPException(status_code=400, detail='`title` is required and cannot be empty')
    if not content:
        raise HTTPException(status_code=400, detail='`content` is required and cannot be empty')

    now = time.time()
    # purge old timestamps
    while _creation_timestamps and _creation_timestamps[0] <= now - _RATE_WINDOW:
        _creation_timestamps.pop(0)
    if len(_creation_timestamps) >= _RATE_LIMIT:
        raise HTTPException(status_code=429, detail='Rate limit exceeded: max 5 note creations per minute')
    _creation_timestamps.append(now)

    notes = _load_notes()
    new_id = _next_id(notes)
    note = {
        'id': new_id,
        'title': title,
        'content': content,
        'created_at': _now_iso(),
        'updated_at': _now_iso(),
    }
    notes.append(note)
    _save_notes(notes)
    return note


@router.get('/notes', response_model=List[NoteOut])
def get_notes():
    notes = _load_notes()
    notes.sort(key=lambda n: n.get('updated_at', ''), reverse=True)
    return notes


@router.put('/notes/{note_id}', response_model=NoteOut)
def update_note(note_id: int, payload: NoteUpdate):
    notes = _load_notes()
    for idx, n in enumerate(notes):
        try:
            nid = int(n.get('id'))
        except Exception:
            nid = None
        if nid == note_id:
            changed = False
            new_title = n.get('title')
            new_content = n.get('content')
            if payload.title is not None:
                t = payload.title.strip()
                if not t:
                    raise HTTPException(status_code=400, detail='`title` cannot be empty')
                if t != n.get('title'):
                    new_title = t
                    changed = True
            if payload.content is not None:
                c = payload.content.strip()
                if not c:
                    raise HTTPException(status_code=400, detail='`content` cannot be empty')
                if c != n.get('content'):
                    new_content = c
                    changed = True
            if not changed:
                return {'detail': 'No changes detected', 'note': n}
            notes[idx]['title'] = new_title
            notes[idx]['content'] = new_content
            notes[idx]['updated_at'] = _now_iso()
            _save_notes(notes)
            return notes[idx]
    raise HTTPException(status_code=404, detail='Note not found')


@router.get('/notes/search', response_model=List[NoteOut])
def search_notes(q: Optional[str] = None):
    if q is None:
        raise HTTPException(status_code=400, detail='Query parameter `q` is required')
    q_norm = _normalize(q)
    if not q_norm:
        raise HTTPException(status_code=400, detail='Query parameter `q` cannot be empty')
    notes = _load_notes()
    results = []
    for n in notes:
        if q_norm in _normalize(n.get('title', '')) or q_norm in _normalize(n.get('content', '')):
            results.append(n)
    results.sort(key=lambda n: n.get('updated_at', ''), reverse=True)
    return results
