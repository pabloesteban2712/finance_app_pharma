"""Human review, ticket workflow, and management API."""

import hmac
import os
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from psycopg.errors import UniqueViolation

from cases import database, workflow


class TicketSeed(BaseModel):
    transactionId: int = Field(gt=0)
    evaluationId: int = Field(gt=0)


class Referral(BaseModel):
    targetDepartment: Literal["CUSTOMER_CARE", "COMPLIANCE"]
    question: str = Field(min_length=3, max_length=2000)


class Answer(BaseModel):
    answer: str = Field(min_length=3, max_length=2000)
    targetDepartment: Literal["CUSTOMER_CARE", "COMPLIANCE"] | None = None
    question: str | None = Field(default=None, max_length=2000)


class Resolution(BaseModel):
    resolution: Literal["CONFIRMED_FRAUD", "FALSE_ALARM"]
    note: str = Field(min_length=3, max_length=2000)


app = FastAPI(title="INSUD PHARMA — Cases API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173").split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Actor-Id"],
)


@app.exception_handler(workflow.WorkflowError)
async def handleWorkflowError(request: Request, error: workflow.WorkflowError):
    return JSONResponse(status_code=error.statusCode, content={"detail": str(error)})


@app.get("/health")
def getHealth():
    return {"status": "ok", "service": "cases"}


@app.get("/actors")
def getActors():
    return database.listActors()


@app.get("/tickets")
def listTickets(limit: int = 100):
    return database.listTickets(max(1, min(limit, 200)))


@app.get("/tickets/{ticketId}")
def getTicket(ticketId: int):
    ticket = database.getTicket(ticketId)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket


@app.get("/dashboard")
def getDashboard():
    return database.getDashboard()


@app.post("/internal/tickets", status_code=201)
def createInternalTicket(body: TicketSeed, internalToken: str = Header(alias="X-Internal-Token")):
    expectedToken = os.environ.get("INTERNAL_SERVICE_TOKEN", "dev-internal-token-change-me")
    if not hmac.compare_digest(internalToken, expectedToken):
        raise HTTPException(status_code=403, detail="Token interno incorrecto")
    try:
        ticketId = workflow.createTicket(body.transactionId, body.evaluationId)
    except UniqueViolation as error:
        raise HTTPException(status_code=409, detail="Ticket duplicado; reintentar sincronización") from error
    return {"ticketId": ticketId}


@app.post("/tickets/{ticketId}/claim")
def claimTicket(ticketId: int, actorId: int = Header(alias="X-Actor-Id")):
    return workflow.claimTicket(ticketId, actorId)


@app.post("/tickets/{ticketId}/refer")
def referTicket(ticketId: int, body: Referral, actorId: int = Header(alias="X-Actor-Id")):
    return workflow.referTicket(ticketId, actorId, body.targetDepartment, body.question)


@app.post("/tickets/{ticketId}/respond")
def respondTicket(ticketId: int, body: Answer, actorId: int = Header(alias="X-Actor-Id")):
    return workflow.respondTicket(
        ticketId, actorId, body.answer, body.targetDepartment, body.question
    )


@app.post("/tickets/{ticketId}/resolve")
def resolveTicket(ticketId: int, body: Resolution, actorId: int = Header(alias="X-Actor-Id")):
    return workflow.resolveTicket(ticketId, actorId, body.resolution, body.note)
