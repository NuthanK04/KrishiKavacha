"""Aggregates all /api/v1 endpoint routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    commodities,
    farmers,
    intelligence,
    markets,
    notifications,
    prices,
    reports,
    subscriptions,
    voice,
    webhooks,
)

api_router = APIRouter()
for module in (
    auth,
    farmers,
    markets,
    commodities,
    prices,
    subscriptions,
    intelligence,
    reports,
    notifications,
    webhooks,
    admin,
    voice,
):
    api_router.include_router(module.router)
