"""Run with:  uvicorn app.main:app --reload --port 8001"""
from .factory import create_app

app = create_app()
