from decimal import Decimal


def historySignal(context):
    if context["historyCount"] < 5:
        return {
            "code": "INSUFFICIENT_HISTORY",
            "description": "El cliente tiene menos de cinco pedidos históricos comparables.",
            "observed": context["historyCount"],
            "baseline": 5,
        }


def countrySignal(order, context):
    if context["historyCount"] >= 5 and order["countryCode"] not in context["countries"]:
        return {
            "code": "NEW_COUNTRY",
            "description": "El país del pedido no aparece en el historial del cliente.",
            "observed": order["countryCode"],
            "baseline": context["countries"],
        }


def deviceSignal(order, context):
    if not order["deviceId"]:
        return {
            "code": "MISSING_DEVICE",
            "description": "No se dispone de identificador de dispositivo para comparar.",
            "observed": None,
            "baseline": "Se requiere dispositivo para esta comprobación",
        }
    if context["historyCount"] >= 5 and order["deviceId"] not in context["devices"]:
        return {
            "code": "NEW_DEVICE",
            "description": "El dispositivo no aparece en el historial del cliente.",
            "observed": order["deviceId"],
            "baseline": context["devices"],
        }


def amountSignal(order, context):
    medianAmount = Decimal(str(context["medianAmount"]))
    if context["historyCount"] >= 5 and medianAmount > 0 and order["amount"] > medianAmount * 3:
        return {
            "code": "UNUSUAL_AMOUNT",
            "description": "El importe supera tres veces la mediana histórica del cliente.",
            "observed": str(order["amount"]),
            "baseline": str(medianAmount),
        }


def companyAmountSignal(order, context):
    medianAmount = Decimal(str(context.get("companyMedianAmount", 0)))
    if context.get("companyHistoryCount", 0) >= 5 and medianAmount > 0 and order["amount"] > medianAmount * 3:
        return {
            "code": "UNUSUAL_COMPANY_AMOUNT",
            "description": "El importe supera tres veces la mediana histórica de la empresa.",
            "observed": str(order["amount"]),
            "baseline": str(medianAmount),
        }


def burstSignal(context):
    if context["recentCount"] >= 2:
        return {
            "code": "ORDER_BURST",
            "description": "El cliente ha intentado al menos dos pedidos en los últimos diez minutos.",
            "observed": context["recentCount"],
            "baseline": 2,
        }


def categorySignal(order, context):
    newCategories = sorted(set(order["categories"]) - set(context["categories"]))
    if context["historyCount"] >= 5 and newCategories:
        return {
            "code": "NEW_CATEGORY",
            "description": "El pedido incluye categorías que el cliente no había comprado.",
            "observed": newCategories,
            "baseline": context["categories"],
        }


def industrySignal(order, context):
    industryCategories = context.get("industryCategories", [])
    if not industryCategories:
        return {
            "code": "UNKNOWN_INDUSTRY_PROFILE",
            "description": "No hay categorías de referencia para el sector de la empresa.",
            "observed": order["categories"],
            "baseline": [],
        }
    unexpectedCategories = sorted(set(order["categories"]) - set(industryCategories))
    if unexpectedCategories:
        return {
            "code": "INDUSTRY_MISMATCH",
            "description": "El pedido contiene categorías fuera del perfil del sector de la empresa.",
            "observed": unexpectedCategories,
            "baseline": industryCategories,
        }


def recentClientSignal(order, context):
    if (
        context["clientAgeDays"] < 30
        and order["amount"] > Decimal("1000")
        and order["paymentMethod"] == "BANK_TRANSFER"
    ):
        return {
            "code": "RECENT_CLIENT_HIGH_VALUE",
            "description": "Cliente reciente con pedido alto y pago por transferencia.",
            "observed": str(order["amount"]),
            "baseline": "Cliente de menos de 30 días; importe superior a 1000 EUR",
        }


def buildSignals(order, context):
    candidates = (
        historySignal(context), countrySignal(order, context), deviceSignal(order, context),
        amountSignal(order, context), companyAmountSignal(order, context), burstSignal(context), categorySignal(order, context),
        industrySignal(order, context), recentClientSignal(order, context),
    )
    return [signal for signal in candidates if signal is not None]


def normalExplanation(context):
    return (
        "Sin señales de riesgo en las comprobaciones: país, dispositivo, importe, "
        "frecuencia y categorías son habituales para este cliente, con "
        f"{context['historyCount']} pedidos históricos comparables."
    )
