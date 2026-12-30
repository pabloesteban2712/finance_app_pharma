import os
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg import sql


def createTestDatabase(monkeypatch):
    baseUrl = os.environ.get("TEST_DATABASE_URL")
    if not baseUrl:
        pytest.skip("Set TEST_DATABASE_URL to run the PostgreSQL integration test")
    schemaName = f"insud_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(baseUrl) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schemaName)))
    testUrl = psycopg.conninfo.make_conninfo(baseUrl, options=f"-c search_path={schemaName}")
    monkeypatch.setenv("DATABASE_URL", testUrl)
    monkeypatch.setenv("DEMO_LLM_MODE", "mock")
    schemaText = Path(__file__).resolve().parents[1].joinpath("schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(testUrl) as connection:
        for statement in schemaText.split(";"):
            if statement.strip():
                connection.execute(statement)
    from backend.seed import main as seedHistory
    seedHistory()
    seedHistory()
    return baseUrl, schemaName, testUrl


def deleteTestDatabase(baseUrl, schemaName):
    with psycopg.connect(baseUrl) as connection:
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schemaName)))


def loadClients(monkeypatch, testUrl):
    from backend.cases import workflow
    from backend.cases.main import app as casesApp
    from backend.screening import main as screeningModule
    from backend.screening.main import app as screeningApp

    def createLocalTicket(order):
        if order["decision"] == "FRAUD" and not order["ticketId"]:
            workflow.createTicket(order["id"], order["evaluationId"])
        return True

    monkeypatch.setattr(screeningModule, "syncFraudTicket", createLocalTicket)
    casesClient = TestClient(casesApp)
    screeningClient = TestClient(screeningApp)
    actors = casesClient.get("/actors").json()
    actorIds = {actor["role"]: actor["id"] for actor in actors}
    with psycopg.connect(testUrl) as connection:
        legacyReviewerId = connection.execute(
            "INSERT INTO internal_users (display_name, role, department) "
            "VALUES ('Antiguo revisor', 'REVIEWER', 'CUSTOMER_CARE') RETURNING id"
        ).fetchone()[0]
    headers = {
        "admin": {"X-Actor-Id": str(actorIds["ADMIN"])},
        "reviewer": {"X-Actor-Id": str(actorIds["REVIEWER"])},
        "reader": {"X-Actor-Id": str(actorIds["READER"])},
        "client": {"X-Actor-Id": "0"},
        "legacy": {"X-Actor-Id": str(legacyReviewerId)},
    }
    return screeningClient, casesClient, headers, screeningModule


def loadOrderData(screeningClient):
    catalog = screeningClient.get("/catalog").json()
    company = catalog["companies"][0]
    client = next(item for item in catalog["clients"] if item["companyId"] == company["id"])
    product = next(item for item in catalog["products"] if item["category"] == "MEDICAL" and float(item["unitPrice"]) == 100)
    order = {
        "externalId": str(uuid.uuid4()), "companyId": company["id"], "clientId": client["id"],
        "channel": "WEB", "paymentMethod": "CARD", "countryCode": "ES",
        "deviceId": f"seed-{client['id']}-device-1",
        "items": [{"productId": product["id"], "quantity": 3}],
    }
    return order, company, product


def testFullFraudFlowWithPostgres(monkeypatch):
    baseUrl, schemaName, testUrl = createTestDatabase(monkeypatch)
    try:
        screeningClient, casesClient, headers, screeningModule = loadClients(monkeypatch, testUrl)
        normalOrder, company, product = loadOrderData(screeningClient)
        assert [actor["displayName"] for actor in casesClient.get("/actors").json()] == ["Cliente", "Lector", "Revisor", "Administrador"]
        assert screeningClient.post("/transactions", json=normalOrder, headers=headers["reader"]).status_code == 403
        assert screeningClient.post("/transactions", json=normalOrder, headers=headers["reviewer"]).status_code == 403
        assert screeningClient.post("/transactions", json=normalOrder, headers=headers["legacy"]).status_code == 401
        normal = screeningClient.post("/transactions", json=normalOrder, headers=headers["client"]).json()
        assert (normal["decision"], normal["decisionSource"], normal["modelName"]) == ("NO_FRAUD", "LLM", "demo-mock")
        assert normal["promptVersion"] == "screen-v3" and normal["ticketId"] is None
        assert screeningClient.post("/transactions", json=normalOrder, headers=headers["admin"]).json()["id"] == normal["id"]

        fraud = screeningClient.post("/transactions", json={**normalOrder, "externalId": str(uuid.uuid4()), "countryCode": "GB"}, headers=headers["client"]).json()
        assert fraud["decision"] == "FRAUD" and fraud["decisionSource"] == "LLM"
        assert fraud["promptVersion"] == "screen-v3" and "NEW_COUNTRY" in fraud["evidenceCodes"]
        assert "UNUSUAL_AMOUNT" not in fraud["evidenceCodes"] and float(fraud["amount"]) == 300
        ticketId = fraud["ticketId"]
        assert ticketId is not None
        assert next(ticket for ticket in casesClient.get("/tickets").json() if ticket["id"] == ticketId)["transactionId"] == fraud["id"]
        assert casesClient.get(f"/tickets/{ticketId}").json()["transactionId"] == fraud["id"]
        assert casesClient.get(f"/tickets/{ticketId}", headers=headers["reader"]).status_code == 200
        assert screeningClient.post(f"/transactions/{fraud['id']}/sync-ticket", headers=headers["reader"]).status_code == 403
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=headers["reader"]).status_code == 403
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=headers["legacy"]).status_code == 401
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=headers["reviewer"]).status_code == 200
        assert casesClient.post(f"/tickets/{ticketId}/refer", headers=headers["reviewer"], json={"targetDepartment": "CUSTOMER_CARE", "question": "¿Reconoce el pedido?"}).status_code == 200
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=headers["reviewer"]).status_code == 200
        assert casesClient.post(f"/tickets/{ticketId}/respond", headers=headers["reviewer"], json={"answer": "El cliente no reconoce el pedido."}).status_code == 200
        resolved = casesClient.post(f"/tickets/{ticketId}/resolve", headers=headers["reviewer"], json={"resolution": "CONFIRMED_FRAUD", "note": "Cliente no reconoce el pedido."})
        assert resolved.status_code == 200 and resolved.json()["status"] == "RESOLVED"
        assert {event["actorName"] for event in resolved.json()["events"] if event["actorId"]} == {"Revisor"}
        assert screeningClient.get(f"/transactions/{fraud['id']}").json()["orderStatus"] == "BLOCKED"
        dashboard = casesClient.get("/dashboard").json()
        assert dashboard["flaggedCount"] == 1 and float(dashboard["blockedAmount"]) == 300
        assert dashboard["byCompany"][0]["companyId"] == company["id"] and dashboard["byProduct"][0]["productId"] == product["id"]

        workingEvaluator = screeningModule.evaluateWithLlm
        def unavailableGateway(order, signals, context=None):
            raise HTTPException(status_code=502, detail="Proveedor no disponible")
        monkeypatch.setattr(screeningModule, "evaluateWithLlm", unavailableGateway)
        pending = screeningClient.post("/transactions", json={**normalOrder, "externalId": str(uuid.uuid4()), "countryCode": "GB"}, headers=headers["client"]).json()
        assert (pending["evaluationStatus"], pending["orderStatus"], pending["decision"], pending["ticketId"]) == ("PENDING_RETRY", "HELD_FOR_REVIEW", None, None)
        assert screeningClient.post(f"/transactions/{pending['id']}/retry", headers=headers["reader"]).status_code == 403
        assert screeningClient.post(f"/transactions/{pending['id']}/retry", headers=headers["reviewer"]).status_code == 403
        monkeypatch.setattr(screeningModule, "evaluateWithLlm", workingEvaluator)
        retried = screeningClient.post(f"/transactions/{pending['id']}/retry", headers=headers["admin"]).json()
        assert retried["decision"] == "FRAUD" and retried["ticketId"] is not None
        assert screeningClient.post("/transactions", json={**normalOrder, "externalId": pending["externalId"], "countryCode": "GB"}, headers=headers["client"]).json()["ticketId"] == retried["ticketId"]
        assert casesClient.post(f"/tickets/{retried['ticketId']}/claim", headers=headers["admin"]).status_code == 200
        assert casesClient.post(f"/tickets/{retried['ticketId']}/resolve", headers=headers["reviewer"], json={"resolution": "FALSE_ALARM", "note": "El cliente confirma este pedido."}).status_code == 403
        adminResolution = casesClient.post(f"/tickets/{retried['ticketId']}/resolve", headers=headers["admin"], json={"resolution": "FALSE_ALARM", "note": "El cliente confirma este pedido."})
        assert adminResolution.status_code == 200 and {event["actorName"] for event in adminResolution.json()["events"] if event["actorId"]} == {"Administrador"}
        assert screeningClient.get(f"/transactions/{retried['id']}").json()["orderStatus"] == "RELEASED"

        def dismissSignals(order, signals, context=None):
            return {"decision": "NO_FRAUD", "explanation": "Los indicios no justifican una alerta.", "modelName": "test-model", "evidenceCodes": [signal["code"] for signal in signals]}
        monkeypatch.setattr(screeningModule, "evaluateWithLlm", dismissSignals)
        dismissed = screeningClient.post("/transactions", json={**normalOrder, "externalId": str(uuid.uuid4()), "countryCode": "GB"}, headers=headers["client"]).json()
        assert dismissed["decision"] == "NO_FRAUD" and dismissed["decisionSource"] == "LLM" and dismissed["ticketId"] is None
    finally:
        deleteTestDatabase(baseUrl, schemaName)
