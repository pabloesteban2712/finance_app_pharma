import os
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql


def testFullFraudFlowWithPostgres(monkeypatch):
    baseUrl = os.environ.get("TEST_DATABASE_URL")
    if not baseUrl:
        pytest.skip("Set TEST_DATABASE_URL to run the PostgreSQL integration test")

    schemaName = f"insud_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(baseUrl) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schemaName)))

    testUrl = psycopg.conninfo.make_conninfo(baseUrl, options=f"-c search_path={schemaName}")
    monkeypatch.setenv("DATABASE_URL", testUrl)
    monkeypatch.setenv("DEMO_LLM_MODE", "mock")
    try:
        schemaText = Path(__file__).resolve().parents[1].joinpath("schema.sql").read_text(encoding="utf-8")
        with psycopg.connect(testUrl) as connection:
            for statement in schemaText.split(";"):
                if statement.strip():
                    connection.execute(statement)

        from backend.seed import main as seedHistory
        seedHistory()
        seedHistory()
        with psycopg.connect(testUrl) as connection:
            legacyReviewerId = connection.execute(
                "INSERT INTO internal_users (display_name, role, department) "
                "VALUES ('Antiguo revisor', 'REVIEWER', 'CUSTOMER_CARE') RETURNING id"
            ).fetchone()[0]

        from backend.cases import workflow
        from backend.cases.main import app as casesApp
        from backend.screening import main as screeningModule
        from backend.screening.main import app as screeningApp

        def createLocalTicket(order):
            if order["decision"] == "FRAUD" and not order["ticketId"]:
                workflow.createTicket(order["id"], order["evaluationId"])
            return True

        monkeypatch.setattr(screeningModule, "syncFraudTicket", createLocalTicket)
        screeningClient = TestClient(screeningApp)
        casesClient = TestClient(casesApp)
        actors = casesClient.get("/actors").json()
        assert [actor["displayName"] for actor in actors] == ["Cliente", "Lector", "Revisor", "Administrador"]
        adminHeaders = {"X-Actor-Id": str(next(actor["id"] for actor in actors if actor["role"] == "ADMIN"))}
        reviewerHeaders = {"X-Actor-Id": str(next(actor["id"] for actor in actors if actor["role"] == "REVIEWER"))}
        readerHeaders = {"X-Actor-Id": str(next(actor["id"] for actor in actors if actor["role"] == "READER"))}
        clientHeaders = {"X-Actor-Id": "0"}
        legacyHeaders = {"X-Actor-Id": str(legacyReviewerId)}
        catalog = screeningClient.get("/catalog").json()
        company = catalog["companies"][0]
        client = next(item for item in catalog["clients"] if item["companyId"] == company["id"])
        product = next(item for item in catalog["products"] if item["category"] == "MEDICAL" and float(item["unitPrice"]) == 100)
        normalOrder = {
            "externalId": str(uuid.uuid4()),
            "companyId": company["id"],
            "clientId": client["id"],
            "channel": "WEB",
            "paymentMethod": "CARD",
            "countryCode": "ES",
            "deviceId": f"seed-{client['id']}-device-1",
            "items": [{"productId": product["id"], "quantity": 3}],
        }
        assert screeningClient.post("/transactions", json=normalOrder, headers=readerHeaders).status_code == 403
        assert screeningClient.post("/transactions", json=normalOrder, headers=reviewerHeaders).status_code == 403
        assert screeningClient.post("/transactions", json=normalOrder, headers=legacyHeaders).status_code == 401
        normalResponse = screeningClient.post("/transactions", json=normalOrder, headers=clientHeaders)
        assert normalResponse.status_code == 201
        assert normalResponse.json()["decision"] == "NO_FRAUD"
        assert normalResponse.json()["decisionSource"] == "LLM"
        assert normalResponse.json()["modelName"] == "demo-mock"
        assert normalResponse.json()["promptVersion"] == "screen-v3"
        assert normalResponse.json()["ticketId"] is None
        repeatedNormal = screeningClient.post("/transactions", json=normalOrder, headers=adminHeaders)
        assert repeatedNormal.json()["id"] == normalResponse.json()["id"]

        fraudOrder = {
            **normalOrder,
            "externalId": str(uuid.uuid4()),
            "countryCode": "GB",
        }
        fraudResponse = screeningClient.post("/transactions", json=fraudOrder, headers=clientHeaders)
        assert fraudResponse.status_code == 201
        fraud = fraudResponse.json()
        assert fraud["decision"] == "FRAUD"
        assert fraud["decisionSource"] == "LLM"
        assert fraud["promptVersion"] == "screen-v3"
        assert "NEW_COUNTRY" in fraud["evidenceCodes"]
        assert "UNUSUAL_AMOUNT" not in fraud["evidenceCodes"]
        assert float(fraud["amount"]) == 300
        assert fraud["ticketId"] is not None

        ticketId = fraud["ticketId"]
        listedTicket = next(ticket for ticket in casesClient.get("/tickets").json() if ticket["id"] == ticketId)
        assert listedTicket["transactionId"] == fraud["id"]
        assert casesClient.get(f"/tickets/{ticketId}").json()["transactionId"] == fraud["id"]
        assert casesClient.get(f"/tickets/{ticketId}", headers=readerHeaders).status_code == 200
        assert screeningClient.post(f"/transactions/{fraud['id']}/sync-ticket", headers=readerHeaders).status_code == 403
        assert screeningClient.post(f"/transactions/{fraud['id']}/sync-ticket", headers=reviewerHeaders).status_code == 403
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=readerHeaders).status_code == 403
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=legacyHeaders).status_code == 401
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=reviewerHeaders).status_code == 200
        assert casesClient.post(
            f"/tickets/{ticketId}/refer", headers=reviewerHeaders,
            json={"targetDepartment": "CUSTOMER_CARE", "question": "¿Reconoce el pedido?"},
        ).status_code == 200
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=reviewerHeaders).status_code == 200
        assert casesClient.post(
            f"/tickets/{ticketId}/respond", headers=reviewerHeaders,
            json={"answer": "El cliente no reconoce el pedido."},
        ).status_code == 200
        resolved = casesClient.post(
            f"/tickets/{ticketId}/resolve", headers=reviewerHeaders,
            json={"resolution": "CONFIRMED_FRAUD", "note": "Cliente no reconoce el pedido."},
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "RESOLVED"
        assert {event["actorName"] for event in resolved.json()["events"] if event["actorId"]} == {"Revisor"}
        assert screeningClient.get(f"/transactions/{fraud['id']}").json()["orderStatus"] == "BLOCKED"
        dashboard = casesClient.get("/dashboard").json()
        assert dashboard["flaggedCount"] == 1
        assert float(dashboard["blockedAmount"]) == 300
        assert dashboard["byCompany"][0]["companyId"] == company["id"]
        assert dashboard["byProduct"][0]["productId"] == product["id"]

        from fastapi import HTTPException
        workingEvaluator = screeningModule.evaluateWithLlm

        def unavailableGateway(order, signals, context=None):
            raise HTTPException(status_code=502, detail="Proveedor no disponible")

        monkeypatch.setattr(screeningModule, "evaluateWithLlm", unavailableGateway)
        pendingOrder = {
            **normalOrder,
            "externalId": str(uuid.uuid4()),
            "countryCode": "GB",
        }
        pending = screeningClient.post("/transactions", json=pendingOrder, headers=clientHeaders).json()
        assert pending["evaluationStatus"] == "PENDING_RETRY"
        assert pending["orderStatus"] == "HELD_FOR_REVIEW"
        assert pending["decision"] is None
        assert pending["ticketId"] is None
        assert screeningClient.post(f"/transactions/{pending['id']}/retry", headers=readerHeaders).status_code == 403
        assert screeningClient.post(f"/transactions/{pending['id']}/retry", headers=reviewerHeaders).status_code == 403

        monkeypatch.setattr(screeningModule, "evaluateWithLlm", workingEvaluator)
        retried = screeningClient.post(f"/transactions/{pending['id']}/retry", headers=adminHeaders).json()
        assert retried["decision"] == "FRAUD"
        assert retried["ticketId"] is not None
        repeatedFraud = screeningClient.post("/transactions", json=pendingOrder, headers=clientHeaders).json()
        assert repeatedFraud["ticketId"] == retried["ticketId"]
        assert casesClient.post(f"/tickets/{retried['ticketId']}/claim", headers=adminHeaders).status_code == 200
        assert casesClient.post(
            f"/tickets/{retried['ticketId']}/resolve", headers=reviewerHeaders,
            json={"resolution": "FALSE_ALARM", "note": "El cliente confirma este pedido."},
        ).status_code == 403
        adminResolution = casesClient.post(
            f"/tickets/{retried['ticketId']}/resolve", headers=adminHeaders,
            json={"resolution": "FALSE_ALARM", "note": "El cliente confirma este pedido."},
        )
        assert adminResolution.status_code == 200
        assert {event["actorName"] for event in adminResolution.json()["events"] if event["actorId"]} == {"Administrador"}
        assert screeningClient.get(f"/transactions/{retried['id']}").json()["orderStatus"] == "RELEASED"
        def dismissSignals(order, signals, context=None):
            assert signals
            return {
                "decision": "NO_FRAUD", "explanation": "Los indicios no justifican una alerta.",
                "modelName": "test-model", "evidenceCodes": [signal["code"] for signal in signals],
            }

        monkeypatch.setattr(screeningModule, "evaluateWithLlm", dismissSignals)
        dismissedResponse = screeningClient.post(
            "/transactions", headers=clientHeaders,
            json={**pendingOrder, "externalId": str(uuid.uuid4())},
        )
        assert dismissedResponse.status_code == 201
        dismissed = dismissedResponse.json()
        assert dismissed["decision"] == "NO_FRAUD"
        assert dismissed["decisionSource"] == "LLM"
        assert dismissed["ticketId"] is None
    finally:
        with psycopg.connect(baseUrl) as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schemaName)))
