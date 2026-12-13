"""Минимальный локальный mock-приёмник контракта v3 для проверки кода 1С."""

import hashlib
import os
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictInt

EXPECTED_TOKEN = os.getenv("MOCK_BEARER_TOKEN", "local-dev-token")

app = FastAPI(title="1C FBS Stock Gateway Mock Receiver", version="3.0.0")
_seen_keys: dict[str, str] = {}
_batches: dict[str, dict[str, object]] = {}


class StockItem(BaseModel):
    sku_1c: str = Field(min_length=1, max_length=128)
    qty: StrictInt = Field(ge=0)


class StockIngestRequest(BaseModel):
    mode: Literal["snapshot", "delta"]
    source_updated_at: datetime
    warehouse_1c_code: str = Field(min_length=1, max_length=64)
    items: list[StockItem] = Field(min_length=1)


def _check_auth(authorization: str | None) -> None:
    if authorization != f"Bearer {EXPECTED_TOKEN}":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


@app.post("/api/v1/ingest/stocks", status_code=status.HTTP_202_ACCEPTED)
async def ingest_stocks(
    payload: StockIngestRequest,
    authorization: str | None = Header(default=None),
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
) -> JSONResponse:
    _check_auth(authorization)

    idem_key = x_idempotency_key.strip() if x_idempotency_key else None
    if idem_key == "":
        idem_key = None
    if idem_key is not None and len(idem_key) > 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Idempotency-Key exceeds maximum length of 128 characters.",
        )

    if idem_key is not None and idem_key in _seen_keys:
        existing_id = _seen_keys[idem_key]
        existing_status = str(_batches[existing_id]["status"])
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={
                "batch_id": existing_id,
                "status": existing_status,
                "duplicate": True,
            },
        )

    batch_id = str(uuid.uuid4())
    payload_hash = hashlib.sha256(payload.model_dump_json().encode("utf-8")).hexdigest()
    now_iso = datetime.now(UTC).isoformat()

    _batches[batch_id] = {
        "batch_id": batch_id,
        "source": "1c_webhook",
        "mode": payload.mode,
        "status": "accepted",
        "warehouse_1c_code": payload.warehouse_1c_code,
        "idempotency_key": idem_key,
        "total_items": len(payload.items),
        "payload_hash": payload_hash,
        "source_updated_at": payload.source_updated_at.isoformat(),
        "received_at": now_iso,
    }
    if idem_key is not None:
        _seen_keys[idem_key] = batch_id

    print(
        f"[MOCK ACCEPTED] batch={batch_id} mode={payload.mode} "
        f"wh={payload.warehouse_1c_code} items={len(payload.items)} idem={idem_key}"
    )
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            "batch_id": batch_id,
            "status": "accepted",
            "duplicate": False,
        },
    )


@app.get("/api/v1/ingest/batches/{batch_id}")
async def get_ingest_batch(
    batch_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, object]:
    _check_auth(authorization)
    record = _batches.get(batch_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ingest batch not found.",
        )
    return record
