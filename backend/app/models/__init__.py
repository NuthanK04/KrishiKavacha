"""Import every model so SQLAlchemy and Alembic see the complete schema."""

from app.models.auth import AuditLog, OtpChallenge, RefreshToken, WebhookEvent
from app.models.commodity import Commodity, CommodityAlias
from app.models.farmer import FarmerProfile
from app.models.forecast import PriceForecast
from app.models.ingestion_log import IngestionLog
from app.models.location import District, State
from app.models.market import Market
from app.models.market_price import MarketPrice
from app.models.notification import NotificationPreference
from app.models.offer_check import TraderOfferCheck
from app.models.price_report import PriceReport
from app.models.sms_log import SmsLog
from app.models.subscription import Subscription
from app.models.user import User

__all__ = [
    "AuditLog",
    "Commodity",
    "CommodityAlias",
    "District",
    "FarmerProfile",
    "IngestionLog",
    "Market",
    "MarketPrice",
    "NotificationPreference",
    "OtpChallenge",
    "PriceForecast",
    "PriceReport",
    "RefreshToken",
    "SmsLog",
    "State",
    "Subscription",
    "TraderOfferCheck",
    "User",
    "WebhookEvent",
]
