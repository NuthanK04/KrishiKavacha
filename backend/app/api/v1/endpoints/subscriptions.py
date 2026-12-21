from __future__ import annotations

from fastapi import APIRouter, status

from app.core.dependencies import DbDep, FarmerDep
from app.schemas.farmer import SubscriptionCreate, SubscriptionOut, SubscriptionUpdate
from app.services import farmer_service

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


@router.get("", response_model=list[SubscriptionOut])
def list_subscriptions(user: FarmerDep, db: DbDep) -> list[SubscriptionOut]:
    return farmer_service.list_subscriptions(db, user)


@router.post("", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED)
def create_subscription(body: SubscriptionCreate, user: FarmerDep, db: DbDep) -> SubscriptionOut:
    return farmer_service.create_subscription(db, user, body.commodity_id, body.market_id)


@router.patch("/{subscription_id}", response_model=SubscriptionOut)
def update_subscription(
    subscription_id: int, body: SubscriptionUpdate, user: FarmerDep, db: DbDep
) -> SubscriptionOut:
    return farmer_service.update_subscription(db, user, subscription_id, body.is_active)


@router.delete("/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(subscription_id: int, user: FarmerDep, db: DbDep) -> None:
    farmer_service.delete_subscription(db, user, subscription_id)
