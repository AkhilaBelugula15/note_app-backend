Notes API (minimal)

Run the app (from repository root):

```bash
python -m pip install -r backend_app/requirements.txt
uvicorn backend_app.main:app --reload --port 8000
```

Endpoints:
- POST /notes  -> create note (json body: title, content)
- GET /notes   -> list notes (sorted by updated_at desc)
- PUT /notes/{id} -> partial update; returns `{'detail': 'No changes detected', 'note': ...}` when nothing changed
- GET /notes/search?q=... -> search title and content (case-insensitive, substring match)

Rate limiting:
- Max 5 note creations per minute (global, in-memory)
