"""Centralized API v1 router."""

from fastapi import APIRouter

from app.api.routes import executions, generations, health, recordings, runs, workflows

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(recordings.router)
api_v1_router.include_router(generations.router)
api_v1_router.include_router(workflows.router)
api_v1_router.include_router(executions.router)
api_v1_router.include_router(runs.router)
