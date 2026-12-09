"""Production ASGI entry point for Uvicorn / Render / Railway deployment."""

from app import create_app

app = create_app()
application = app
