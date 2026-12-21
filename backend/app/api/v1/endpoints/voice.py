"""Voice enquiries.

POST /voice/query takes the text of a spoken question (already transcribed) and
returns an answer grounded in database records. Audio endpoints need a
speech-to-text / text-to-speech provider, which is not configured yet.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.dependencies import DbDep, SettingsDep, client_ip
from app.core.rate_limit import limiter
from app.services import voice_service

router = APIRouter(prefix="/voice", tags=["voice"])


class VoiceQuery(BaseModel):
    text: str = Field(min_length=2, max_length=300, examples=["ಇವತ್ತು ಕೋಲಾರ ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಟೊಮೇಟೊ ಬೆಲೆ ಎಷ್ಟು?"])
    language: Literal["en", "kn", "hi"] | None = None


class VoiceAnswerOut(BaseModel):
    answer: str
    language: str
    intent: str
    commodity_id: int | None
    market_id: int | None
    price_date: date | None
    grounded: bool


@router.post("/query", response_model=VoiceAnswerOut)
def query(body: VoiceQuery, request: Request, db: DbDep, settings: SettingsDep) -> VoiceAnswerOut:
    limiter.check(f"voice:{client_ip(request)}", limit=60, window_seconds=600)
    result = voice_service.answer(db, settings, body.text, body.language)
    return VoiceAnswerOut(
        answer=result.text,
        language=result.language,
        intent=result.intent,
        commodity_id=result.commodity_id,
        market_id=result.market_id,
        price_date=result.price_date,
        grounded=result.grounded,
    )
