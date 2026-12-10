"""Centralized API v1 router."""

from fastapi import APIRouter

from app.api.routes import health, recordings, workflows

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(recordings.router)
api_v1_router.include_router(workflows.router)
