"""Pure signal detection used before the LLM decision."""

from decimal import Decimal


def buildSignals(order, context):
    signals = []
    historyCount = context["historyCount"]

    if historyCount < 5:
        signals.append({
            "code": "INSUFFICIENT_HISTORY",
            "description": "El cliente tiene menos de cinco pedidos históricos comparables.",
            "observed": historyCount,
            "baseline": 5,
        })
    if historyCount >= 5 and order["countryCode"] not in context["countries"]:
        signals.append({
            "code": "NEW_COUNTRY",
            "description": "El país del pedido no aparece en el historial del cliente.",
            "observed": order["countryCode"],
            "baseline": context["countries"],
        })

    if not order["deviceId"]:
        signals.append({
            "code": "MISSING_DEVICE",
            "description": "No se dispone de identificador de dispositivo para comparar.",
            "observed": None,
            "baseline": "Se requiere dispositivo para esta comprobación",
        })
    elif historyCount >= 5 and order["deviceId"] not in context["devices"]:
        signals.append({
            "code": "NEW_DEVICE",
            "description": "El dispositivo no aparece en el historial del cliente.",
            "observed": order["deviceId"],
            "baseline": context["devices"],
        })

    medianAmount = Decimal(str(context["medianAmount"]))
    if historyCount >= 5 and medianAmount > 0 and order["amount"] > medianAmount * 3:
        signals.append({
            "code": "UNUSUAL_AMOUNT",
            "description": "El importe supera tres veces la mediana histórica del cliente.",
            "observed": str(order["amount"]),
            "baseline": str(medianAmount),
        })

    if context["recentCount"] >= 2:
        signals.append({
            "code": "ORDER_BURST",
            "description": "El cliente ha intentado al menos dos pedidos en los últimos diez minutos.",
            "observed": context["recentCount"],
            "baseline": 2,
        })

    newCategories = sorted(set(order["categories"]) - set(context["categories"]))
    if historyCount >= 5 and newCategories:
        signals.append({
            "code": "NEW_CATEGORY",
            "description": "El pedido incluye categorías que el cliente no había comprado.",
            "observed": newCategories,
            "baseline": context["categories"],
        })

    industryCategories = context.get("industryCategories", [])
    if not industryCategories:
        signals.append({
            "code": "UNKNOWN_INDUSTRY_PROFILE",
            "description": "No hay categorías de referencia para el sector de la empresa.",
            "observed": order["categories"],
            "baseline": [],
        })
    else:
        unexpectedCategories = sorted(set(order["categories"]) - set(industryCategories))
        if unexpectedCategories:
            signals.append({
                "code": "INDUSTRY_MISMATCH",
                "description": "El pedido contiene categorías fuera del perfil del sector de la empresa.",
                "observed": unexpectedCategories,
                "baseline": industryCategories,
            })

    if (
        context["clientAgeDays"] < 30
        and order["amount"] > Decimal("1000")
        and order["paymentMethod"] == "BANK_TRANSFER"
    ):
        signals.append({
            "code": "RECENT_CLIENT_HIGH_VALUE",
            "description": "Cliente reciente con pedido alto y pago por transferencia.",
            "observed": str(order["amount"]),
            "baseline": "Cliente de menos de 30 días; importe superior a 1000 EUR",
        })

    return signals


def normalExplanation(context):
    return (
        "Sin señales de riesgo en las comprobaciones: país, dispositivo, importe, "
        "frecuencia y categorías son habituales para este cliente, con "
        f"{context['historyCount']} pedidos históricos comparables."
    )
