from decimal import Decimal

from backend.screening.logic import buildSignals, normalExplanation


def normalContext():
    return {
        "historyCount": 13,
        "medianAmount": Decimal("300.00"),
        "countries": ["ES"],
        "devices": ["seed-1-device-1"],
        "categories": ["MEDICAL"],
        "industryCategories": ["MEDICAL", "LAB"],
        "recentCount": 0,
        "clientAgeDays": 400,
        "companyHistoryCount": 13,
        "companyMedianAmount": Decimal("500.00"),
        "companyCountries": ["ES"],
    }


def normalOrder():
    return {
        "amount": Decimal("300.00"),
        "countryCode": "ES",
        "deviceId": "seed-1-device-1",
        "categories": ["MEDICAL"],
        "paymentMethod": "CARD",
    }


def testNormalOrderHasNoSignal():
    context = normalContext()
    assert buildSignals(normalOrder(), context) == []
    assert "13 pedidos" in normalExplanation(context)


def testEachSingleSignalEscalates():
    changes = [
        ({"countryCode": "GB"}, None, "NEW_COUNTRY"),
        ({"deviceId": "unknown-device"}, None, "NEW_DEVICE"),
        ({"amount": Decimal("1200.00")}, None, "UNUSUAL_AMOUNT"),
        ({"categories": ["LAB"]}, None, "NEW_CATEGORY"),
        ({"categories": ["FOOD"]}, None, "INDUSTRY_MISMATCH"),
        ({}, {"recentCount": 2}, "ORDER_BURST"),
    ]
    for orderChanges, contextChanges, expectedCode in changes:
        order = {**normalOrder(), **orderChanges}
        context = {**normalContext(), **(contextChanges or {})}
        codes = [signal["code"] for signal in buildSignals(order, context)]
        assert expectedCode in codes


def testInsufficientHistoryEscalates():
    context = {**normalContext(), "historyCount": 0, "countries": [], "devices": [], "categories": []}
    codes = [signal["code"] for signal in buildSignals(normalOrder(), context)]
    assert "INSUFFICIENT_HISTORY" in codes


def testMissingDeviceEscalates():
    order = {**normalOrder(), "deviceId": None}
    codes = [signal["code"] for signal in buildSignals(order, normalContext())]
    assert codes == ["MISSING_DEVICE"]


def testCompanyAmountEscalatesAgainstCompanyHistory():
    order = {**normalOrder(), "amount": Decimal("1600.00")}
    codes = [signal["code"] for signal in buildSignals(order, normalContext())]
    assert "UNUSUAL_COMPANY_AMOUNT" in codes
