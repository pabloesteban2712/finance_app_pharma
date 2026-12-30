import os
import uuid
from pathlib import Path

import psycopg
import pytest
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
    return baseUrl, schemaName


def deleteTestDatabase(baseUrl, schemaName):
    with psycopg.connect(baseUrl) as connection:
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schemaName)))


def createClients(monkeypatch):
    from backend.cases import workflow
    from backend.cases.main import app as casesApp
    from backend.screening import main as screeningModule
    from backend.screening.main import app as screeningApp

    def createLocalTicket(order):
        if order["decision"] == "FRAUD" and not order["ticketId"]:
            workflow.createTicket(order["id"], order["evaluationId"])
        return True

    monkeypatch.setattr(screeningModule, "syncFraudTicket", createLocalTicket)
    return TestClient(screeningApp), TestClient(casesApp)


def createOrder(screeningClient):
    catalog = screeningClient.get("/catalog").json()
    company = catalog["companies"][0]
    client = next(item for item in catalog["clients"] if item["companyId"] == company["id"])
    product = next(item for item in catalog["products"] if item["category"] == "MEDICAL" and float(item["unitPrice"]) == 100)
    order = {
        "externalId": str(uuid.uuid4()),
        "companyId": company["id"],
        "clientId": client["id"],
        "channel": "WEB",
        "paymentMethod": "CARD",
        "countryCode": "ES",
        "deviceId": f"seed-{client['id']}-device-1",
        "items": [{"productId": product["id"], "quantity": 3}],
    }
    return order, company, product


def testFullFraudFlowWithPostgres(monkeypatch):
    baseUrl, schemaName = createTestDatabase(monkeypatch)
    try:
        screeningClient, casesClient = createClients(monkeypatch)
        order, company, product = createOrder(screeningClient)
        clientHeaders = {"X-Actor-Id": "0"}
        reviewer = next(actor for actor in casesClient.get("/actors").json() if actor["role"] == "REVIEWER")
        reviewerHeaders = {"X-Actor-Id": str(reviewer["id"])}

        normal = screeningClient.post("/transactions", json=order, headers=clientHeaders)
        assert normal.status_code == 201
        assert normal.json()["decision"] == "NO_FRAUD"
        assert normal.json()["decisionSource"] == "LLM"
        assert normal.json()["ticketId"] is None

        fraud = screeningClient.post(
            "/transactions",
            json={**order, "externalId": str(uuid.uuid4()), "countryCode": "GB"},
            headers=clientHeaders,
        )
        assert fraud.status_code == 201
        fraudData = fraud.json()
        assert fraudData["decision"] == "FRAUD"
        assert "NEW_COUNTRY" in fraudData["evidenceCodes"]
        assert fraudData["ticketId"] is not None

        ticketId = fraudData["ticketId"]
        ticket = casesClient.get(f"/tickets/{ticketId}").json()
        assert ticket["transactionId"] == fraudData["id"]
        assert ticket["status"] != "RESOLVED"

        assert casesClient.post(f"/tickets/{ticketId}/claim", headers=reviewerHeaders).status_code == 200
        resolved = casesClient.post(
            f"/tickets/{ticketId}/resolve",
            headers=reviewerHeaders,
            json={"resolution": "CONFIRMED_FRAUD", "note": "El cliente no reconoce el pedido."},
        )
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "RESOLVED"
        assert screeningClient.get(f"/transactions/{fraudData['id']}").json()["orderStatus"] == "BLOCKED"

        dashboard = casesClient.get("/dashboard").json()
        assert dashboard["flaggedCount"] == 1
        assert float(dashboard["blockedAmount"]) == 300
        assert dashboard["byCompany"][0]["companyId"] == company["id"]
        assert dashboard["byProduct"][0]["productId"] == product["id"]
    finally:
        deleteTestDatabase(baseUrl, schemaName)
