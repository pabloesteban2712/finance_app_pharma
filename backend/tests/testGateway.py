from decimal import Decimal
import json as jsonModule

import httpx
import pytest
from fastapi import HTTPException

from backend.screening.gateway import evaluateWithLlm


def sampleOrder():
    return {
        "amount": Decimal("300.00"),
        "channel": "WEB",
        "paymentMethod": "CARD",
        "countryCode": "GB",
        "categories": ["MEDICAL"],
    }


def testMockEscalationReturnsFraud(monkeypatch):
    monkeypatch.setenv("DEMO_LLM_MODE", "mock")
    signals = [{"code": "NEW_COUNTRY", "description": "País nuevo"}]
    result = evaluateWithLlm(sampleOrder(), signals)
    assert result["decision"] == "FRAUD"
    assert result["evidenceCodes"] == ["NEW_COUNTRY"]
    assert result["modelName"] == "demo-mock"


def testNoKeyIsNotNoFraud(monkeypatch):
    monkeypatch.setenv("DEMO_LLM_MODE", "live")
    monkeypatch.delenv("AI_GATEWAY_API_KEY", raising=False)
    with pytest.raises(HTTPException, match="AI_GATEWAY_API_KEY"):
        evaluateWithLlm(sampleOrder(), [{"code": "NEW_COUNTRY"}])


@pytest.mark.parametrize("decision", ["FRAUD", "NO_FRAUD"])
def testGatewayValidatesEvidence(monkeypatch, decision):
    monkeypatch.setenv("DEMO_LLM_MODE", "live")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test-only-key ")

    def fakePost(url, headers, json, timeout):
        assert headers["Authorization"] == "Bearer test-only-key"
        assert json["response_format"]["type"] == "json_schema"
        content = {"decision": decision, "explanation": "El país es nuevo.", "evidenceCodes": ["NEW_COUNTRY"]}
        return httpx.Response(200, json={"choices": [{"message": {"content": jsonModule.dumps(content)}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fakePost)
    result = evaluateWithLlm(sampleOrder(), [{"code": "NEW_COUNTRY"}])
    assert result["decision"] == decision


def testGatewayRejectsInventedEvidence(monkeypatch):
    monkeypatch.setenv("DEMO_LLM_MODE", "live")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test-only-key")

    def fakePost(url, headers, json, timeout):
        content = {"decision": "FRAUD", "explanation": "Algo extraño.", "evidenceCodes": ["NOT_OBSERVED"]}
        return httpx.Response(200, json={"choices": [{"message": {"content": jsonModule.dumps(content)}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fakePost)
    with pytest.raises(HTTPException, match="señales inexistentes"):
        evaluateWithLlm(sampleOrder(), [{"code": "NEW_COUNTRY"}])


def testGatewayAllowsNoEvidenceWhenNoSignals(monkeypatch):
    monkeypatch.setenv("DEMO_LLM_MODE", "live")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test-only-key")

    def fakePost(url, headers, json, timeout):
        content = {"decision": "NO_FRAUD", "explanation": "No hay desviaciones.", "evidenceCodes": []}
        return httpx.Response(200, json={"choices": [{"message": {"content": jsonModule.dumps(content)}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fakePost)
    assert evaluateWithLlm(sampleOrder(), [])['evidenceCodes'] == []
