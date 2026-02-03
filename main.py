from fastapi import FastAPI
import uvicorn
from routes.notes import router as notes_router

app = FastAPI(title='Notes API (minimal)')

app.include_router(notes_router)


if __name__ == '__main__':
    # Run with: python backend_app/main.py
    uvicorn.run('main:app', host='0.0.0.0', port=8000, reload=True)
