"""Enumerations stored as plain strings (portable, easy to extend without DB enum migrations)."""

from enum import StrEnum


class UserRole(StrEnum):
    FARMER = "farmer"
    ADMIN = "admin"


class Language(StrEnum):
    ENGLISH = "en"
    KANNADA = "kn"
    HINDI = "hi"


class CommodityCategory(StrEnum):
    VEGETABLE = "vegetable"
    FRUIT = "fruit"
    GRAIN = "grain"
    PULSE = "pulse"
    OILSEED = "oilseed"
    SPICE = "spice"
    OTHER = "other"


class NotificationFrequency(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    ON_CHANGE = "on_change"


class SmsDirection(StrEnum):
    OUTBOUND = "outbound"
    INBOUND = "inbound"


class SmsType(StrEnum):
    DAILY_ALERT = "daily_alert"
    OTP = "otp"
    COMMAND_REPLY = "command_reply"
    SYSTEM = "system"
    INBOUND = "inbound"


class DeliveryStatus(StrEnum):
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    REJECTED = "rejected"
    RECEIVED = "received"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    REVIEWED = "reviewed"
    DISMISSED = "dismissed"
    ACTIONED = "actioned"


class IngestionStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
