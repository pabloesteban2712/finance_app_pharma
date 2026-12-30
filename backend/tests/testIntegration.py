"""Optional PostgreSQL test. Set TEST_DATABASE_URL to an isolated test database."""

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

        from seed import main as seedHistory
        seedHistory()
        seedHistory()

        from cases import workflow
        from cases.main import app as casesApp
        from screening import main as screeningModule
        from screening.main import app as screeningApp

        def createLocalTicket(order):
            if order["decision"] == "FRAUD" and not order["ticketId"]:
                workflow.createTicket(order["id"], order["evaluationId"])
            return True

        monkeypatch.setattr(screeningModule, "syncFraudTicket", createLocalTicket)
        screeningClient = TestClient(screeningApp)
        casesClient = TestClient(casesApp)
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
        normalResponse = screeningClient.post("/transactions", json=normalOrder)
        assert normalResponse.status_code == 201
        assert normalResponse.json()["decision"] == "NO_FRAUD"
        assert normalResponse.json()["decisionSource"] == "RULES"
        assert normalResponse.json()["ruleVersion"] == "rules-v1"
        assert normalResponse.json()["ticketId"] is None
        repeatedNormal = screeningClient.post("/transactions", json=normalOrder)
        assert repeatedNormal.json()["id"] == normalResponse.json()["id"]

        fraudOrder = {
            **normalOrder,
            "externalId": str(uuid.uuid4()),
            "countryCode": "GB",
            "items": [{"productId": product["id"], "quantity": 94}],
        }
        fraudResponse = screeningClient.post("/transactions", json=fraudOrder)
        assert fraudResponse.status_code == 201
        fraud = fraudResponse.json()
        assert fraud["decision"] == "FRAUD"
        assert fraud["decisionSource"] == "LLM"
        assert fraud["promptVersion"] == "screen-v1"
        assert "UNUSUAL_AMOUNT" in fraud["evidenceCodes"]
        assert float(fraud["amount"]) == 9400
        assert fraud["ticketId"] is not None

        ticketId = fraud["ticketId"]
        fraudHeaders = {"X-Actor-Id": "1"}
        careHeaders = {"X-Actor-Id": "2"}
        readerHeaders = {"X-Actor-Id": "4"}
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=readerHeaders).status_code == 403
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=fraudHeaders).status_code == 200
        assert casesClient.post(
            f"/tickets/{ticketId}/refer", headers=fraudHeaders,
            json={"targetDepartment": "CUSTOMER_CARE", "question": "¿Reconoce el pedido?"},
        ).status_code == 200
        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=careHeaders).status_code == 200
        assert casesClient.post(
            f"/tickets/{ticketId}/respond", headers=careHeaders,
            json={"answer": "El cliente no reconoce el pedido."},
        ).status_code == 200
        resolved = casesClient.post(
            f"/tickets/{ticketId}/resolve", headers=fraudHeaders,
            json={"resolution": "CONFIRMED_FRAUD", "note": "Cliente no reconoce el pedido."},
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "RESOLVED"
        assert screeningClient.get(f"/transactions/{fraud['id']}").json()["orderStatus"] == "BLOCKED"
        dashboard = casesClient.get("/dashboard").json()
        assert dashboard["flaggedCount"] == 1
        assert float(dashboard["blockedAmount"]) == 9400
        assert dashboard["byCompany"][0]["companyId"] == company["id"]
        assert dashboard["byProduct"][0]["productId"] == product["id"]

        from screening.gateway import GatewayError
        workingEvaluator = screeningModule.evaluateWithLlm

        def unavailableGateway(order, signals):
            raise GatewayError("Proveedor no disponible")

        monkeypatch.setattr(screeningModule, "evaluateWithLlm", unavailableGateway)
        pendingOrder = {
            **normalOrder,
            "externalId": str(uuid.uuid4()),
            "countryCode": "GB",
        }
        pending = screeningClient.post("/transactions", json=pendingOrder).json()
        assert pending["evaluationStatus"] == "PENDING_RETRY"
        assert pending["orderStatus"] == "HELD_FOR_REVIEW"
        assert pending["decision"] is None
        assert pending["ticketId"] is None

        monkeypatch.setattr(screeningModule, "evaluateWithLlm", workingEvaluator)
        retried = screeningClient.post(f"/transactions/{pending['id']}/retry").json()
        assert retried["decision"] == "FRAUD"
        assert retried["ticketId"] is not None
        repeatedFraud = screeningClient.post("/transactions", json=pendingOrder).json()
        assert repeatedFraud["ticketId"] == retried["ticketId"]
    finally:
        with psycopg.connect(baseUrl) as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schemaName)))
