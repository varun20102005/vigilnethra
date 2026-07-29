"""
VigilNetra Automotive Black Box System Entrypoint.
Initializes FastAPI, mounts dashboard frontend templates/static assets, and runs Uvicorn server.
"""

import uvicorn
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from app.config.settings import settings
from app.api.router import api_router
from app.utils.logger import logger

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Edge AI Automotive Black Box & Telematics System"
)

# Mount Dashboard static assets and templates
app.mount("/static", StaticFiles(directory="app/dashboard/static"), name="static")
templates = Jinja2Templates(directory="app/dashboard/templates")

# Include API endpoints
app.include_router(api_router)


@app.get("/", response_class=HTMLResponse)
def render_dashboard(request: Request):
    """Renders the main VigilNetra Bootstrap 5 web telemetry dashboard."""
    return templates.TemplateResponse(request=request, name="index.html", context={"settings": settings})


if __name__ == "__main__":
    logger.info(f"Starting {settings.PROJECT_NAME} on http://{settings.HOST}:{settings.PORT}")
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
