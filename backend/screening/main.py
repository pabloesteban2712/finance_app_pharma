import hashlib
import json
import os
from typing import Literal

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from psycopg.errors import UniqueViolation

from backend.screening import database
from backend.screening.gateway import GatewayError, evaluateWithLlm
from backend.screening.logic import buildSignals, normalExplanation


class OrderItem(BaseModel):
    productId: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000)


class NewOrder(BaseModel):
    externalId: str = Field(min_length=8, max_length=100)
    companyId: int = Field(gt=0)
    clientId: int = Field(gt=0)
    channel: Literal["WEB", "MOBILE", "POS", "API"]
    paymentMethod: Literal["CARD", "BANK_TRANSFER", "WALLET"]
    countryCode: str = Field(min_length=2, max_length=2)
    deviceId: str | None = Field(default=None, max_length=150)
    items: list[OrderItem] = Field(min_length=1, max_length=30)


app = FastAPI(title="INSUD PHARMA — Screening API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173").split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Actor-Id"],
)


def requireAdmin(actorId):
    role = database.getActorRole(actorId)
    if role is None:
        raise HTTPException(status_code=401, detail="Usuario de demostración no encontrado")
    if role != "ADMIN":
        raise HTTPException(status_code=403, detail="Solo el administrador puede gestionar pedidos y reintentos")


def requireOrderCreator(actorId):
    if actorId != 0:
        requireAdmin(actorId)


def syncFraudTicket(order):
    if order["decision"] != "FRAUD" or order["ticketId"]:
        return True
    casesUrl = os.environ.get("CASES_URL", "http://localhost:8001")
    token = os.environ.get("INTERNAL_SERVICE_TOKEN", "dev-internal-token-change-me")
    try:
        response = httpx.post(
            f"{casesUrl}/internal/tickets",
            headers={"X-Internal-Token": token},
            json={"transactionId": order["id"], "evaluationId": order["evaluationId"]},
            timeout=5,
        )
        response.raise_for_status()
        return True
    except httpx.HTTPError:
        return False


def requireLiveOrder(transactionId):
    order = database.getOrder(transactionId)
    if not order:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")
    if order["source"] != "LIVE":
        raise HTTPException(status_code=409, detail="El historial sintético no se reevalúa")
    return order


def completeRuleEvaluation(transactionId, context):
    database.completeEvaluation(
        transactionId, "NO_FRAUD", "RULES", [], normalExplanation(context), None
    )


def completeLlmEvaluation(transactionId, order, signals):
    try:
        result = evaluateWithLlm(order, signals)
    except GatewayError as error:
        database.markEvaluationRetry(transactionId, signals, str(error))
        return
    database.completeEvaluation(
        transactionId, result["decision"], "LLM", signals,
        result["explanation"], result["modelName"], result["evidenceCodes"],
    )
    syncFraudTicket(database.getOrder(transactionId))


def screenOrder(transactionId):
    order = requireLiveOrder(transactionId)
    if order["evaluationStatus"] == "COMPLETED":
        syncFraudTicket(order)
        return database.getOrder(transactionId)
    if not database.claimEvaluation(transactionId):
        return database.getOrder(transactionId)

    context = database.getContext(order)
    signals = buildSignals(order, context)
    if signals:
        completeLlmEvaluation(transactionId, order, signals)
    else:
        completeRuleEvaluation(transactionId, context)
    return database.getOrder(transactionId)


@app.get("/health")
def getHealth():
    return {"status": "ok", "service": "screening"}


@app.get("/catalog")
def getCatalog():
    return database.getCatalog()


@app.get("/transactions")
def listTransactions(limit: int = 50):
    return database.listOrders(max(1, min(limit, 200)))


@app.get("/transactions/{transactionId}")
def getTransaction(transactionId: int):
    order = database.getOrder(transactionId)
    if not order:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")
    return order


@app.post("/transactions", status_code=201)
def createTransaction(order: NewOrder, actorId: int = Header(alias="X-Actor-Id")):
    requireOrderCreator(actorId)
    requestText = json.dumps(order.model_dump(), sort_keys=True, ensure_ascii=False)
    requestHash = hashlib.sha256(requestText.encode("utf-8")).hexdigest()
    try:
        transactionId = database.createOrder(order, requestHash)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except UniqueViolation as error:
        raise HTTPException(status_code=409, detail="Identificador de pedido duplicado") from error
    return screenOrder(transactionId)


@app.post("/transactions/{transactionId}/retry")
def retryTransaction(transactionId: int, actorId: int = Header(alias="X-Actor-Id")):
    requireAdmin(actorId)
    order = database.getOrder(transactionId)
    if not order:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")
    if order["evaluationStatus"] not in ("PENDING_RETRY", "IN_PROGRESS"):
        raise HTTPException(status_code=409, detail="Esta evaluación no está pendiente de reintento")
    return screenOrder(transactionId)


@app.post("/transactions/{transactionId}/sync-ticket")
def retryTicketSync(transactionId: int, actorId: int = Header(alias="X-Actor-Id")):
    requireAdmin(actorId)
    order = database.getOrder(transactionId)
    if not order:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")
    if order["decision"] != "FRAUD":
        raise HTTPException(status_code=409, detail="Solo una alerta FRAUD crea ticket")
    if not syncFraudTicket(order):
        raise HTTPException(status_code=503, detail="El servicio de tickets no responde")
    return database.getOrder(transactionId)
