from __future__ import annotations

from fastapi import APIRouter, status

from app.core.dependencies import DbDep, FarmerDep, SettingsDep
from app.schemas.farmer import (
    FarmerProfileOut,
    FarmerProfileUpdate,
    PreferencesOut,
    PreferencesUpdate,
)
from app.services import farmer_service

router = APIRouter(prefix="/farmers", tags=["farmers"])


@router.get("/profile", response_model=FarmerProfileOut)
def get_profile(user: FarmerDep) -> FarmerProfileOut:
    return farmer_service.profile_out(user)


@router.patch("/profile", response_model=FarmerProfileOut)
def update_profile(
    body: FarmerProfileUpdate, user: FarmerDep, db: DbDep, settings: SettingsDep
) -> FarmerProfileOut:
    return farmer_service.update_profile(db, settings, user, body)


@router.get("/preferences", response_model=PreferencesOut)
def get_preferences(user: FarmerDep, db: DbDep, settings: SettingsDep) -> PreferencesOut:
    return farmer_service.get_preferences(db, settings, user)


@router.patch("/preferences", response_model=PreferencesOut)
def update_preferences(
    body: PreferencesUpdate, user: FarmerDep, db: DbDep, settings: SettingsDep
) -> PreferencesOut:
    return farmer_service.update_preferences(db, settings, user, body)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(user: FarmerDep, db: DbDep) -> None:
    """Permanently delete the account and personal data (SMS logs are scrubbed)."""
    farmer_service.delete_account(db, user)
