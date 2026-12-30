import os
from datetime import timedelta
from decimal import Decimal
from statistics import median

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def connectDb():
    dbUrl = os.environ.get("DATABASE_URL", "postgresql://insud:insud@localhost:5432/insud")
    return psycopg.connect(dbUrl, row_factory=dict_row)


def getActorRole(actorId):
    with connectDb() as connection:
        actor = connection.execute(
            "SELECT u.role FROM internal_users u WHERE u.id = %s AND u.is_active = TRUE "
            "AND u.id = (SELECT min(id) FROM internal_users WHERE role = u.role AND is_active = TRUE)",
            (actorId,),
        ).fetchone()
    return actor["role"] if actor else None


def getCatalog():
    with connectDb() as connection:
        companies = connection.execute(
            'SELECT id, name, country_code AS "countryCode", industry FROM companies ORDER BY id'
        ).fetchall()
        clients = connection.execute(
            'SELECT id, company_id AS "companyId", full_name AS "fullName", '
            'country_code AS "countryCode", created_at AS "createdAt" '
            'FROM clients ORDER BY id'
        ).fetchall()
        products = connection.execute(
            'SELECT id, name, category, unit_price AS "unitPrice" '
            'FROM products WHERE is_active = TRUE ORDER BY id'
        ).fetchall()
    return {"companies": companies, "clients": clients, "products": products}


def findExistingOrder(connection, externalId, requestHash):
    existing = connection.execute(
        'SELECT id, request_hash AS "requestHash" FROM transactions WHERE external_id = %s',
        (externalId,),
    ).fetchone()
    if not existing:
        return None
    if existing["requestHash"] != requestHash:
        raise HTTPException(status_code=409, detail="El identificador ya se usó para otro pedido")
    return existing["id"]


def requireClientCompany(connection, order):
    client = connection.execute(
        'SELECT company_id AS "companyId" FROM clients WHERE id = %s',
        (order.clientId,),
    ).fetchone()
    if not client or client["companyId"] != order.companyId:
        raise HTTPException(status_code=422, detail="El cliente no pertenece a la empresa indicada")


def loadOrderProducts(connection, items):
    requestedIds = [item.productId for item in items]
    if len(set(requestedIds)) != len(requestedIds):
        raise HTTPException(status_code=422, detail="Un producto no puede repetirse en el mismo pedido")
    products = connection.execute(
        'SELECT id, category, unit_price AS "unitPrice", currency '
        'FROM products WHERE id = ANY(%s) AND is_active = TRUE',
        (requestedIds,),
    ).fetchall()
    productById = {product["id"]: product for product in products}
    if len(productById) != len(requestedIds):
        raise HTTPException(status_code=422, detail="El pedido contiene productos inexistentes o inactivos")
    if any(product["currency"] != "EUR" for product in products):
        raise HTTPException(status_code=422, detail="La demo solo admite productos en EUR")
    return productById


def calculateOrderAmount(items, productById):
    amount = sum(
        (Decimal(productById[item.productId]["unitPrice"]) * item.quantity for item in items),
        Decimal("0.00"),
    )
    if amount <= 0:
        raise HTTPException(status_code=422, detail="El pedido debe tener un importe positivo")
    return amount


def insertTransaction(connection, order, requestHash, amount):
    return connection.execute(
        """INSERT INTO transactions
             (client_id, amount, channel, payment_method, country_code, device_id,
              occurred_at, external_id, request_hash)
           VALUES (%s, %s, %s, %s, %s, %s, now(), %s, %s) RETURNING id""",
        (
            order.clientId, amount, order.channel, order.paymentMethod,
            order.countryCode.upper(), order.deviceId, order.externalId, requestHash,
        ),
    ).fetchone()["id"]


def insertTransactionItems(connection, transactionId, items, productById):
    for item in items:
        product = productById[item.productId]
        connection.execute(
            """INSERT INTO transaction_items (transaction_id, product_id, quantity, unit_price)
               VALUES (%s, %s, %s, %s)""",
            (transactionId, item.productId, item.quantity, product["unitPrice"]),
        )


def createOrder(order, requestHash):
    with connectDb() as connection:
        existingId = findExistingOrder(connection, order.externalId, requestHash)
        if existingId is not None:
            return existingId
        requireClientCompany(connection, order)
        productById = loadOrderProducts(connection, order.items)
        amount = calculateOrderAmount(order.items, productById)
        transactionId = insertTransaction(connection, order, requestHash, amount)
        insertTransactionItems(connection, transactionId, order.items, productById)
        connection.execute(
            "INSERT INTO fraud_evaluations (transaction_id, status) VALUES (%s, 'PENDING')",
            (transactionId,),
        )
    return transactionId


def getOrder(transactionId):
    with connectDb() as connection:
        order = connection.execute(
            """SELECT t.id, t.client_id AS "clientId", c.company_id AS "companyId",
                      c.full_name AS "clientName", co.name AS "companyName",
                      t.amount, t.currency, t.channel, t.payment_method AS "paymentMethod",
                      t.country_code AS "countryCode", t.device_id AS "deviceId",
                      t.occurred_at AS "occurredAt", t.order_status AS "orderStatus",
                      t.source, e.id AS "evaluationId", e.status AS "evaluationStatus",
                      e.decision, e.decision_source AS "decisionSource", e.signals,
                      e.explanation, e.evidence_codes AS "evidenceCodes",
                      e.model_name AS "modelName", e.rule_version AS "ruleVersion",
                      e.prompt_version AS "promptVersion", e.error_message AS "errorMessage",
                      e.updated_at AS "evaluationUpdatedAt",
                      tk.id AS "ticketId"
               FROM transactions t
               JOIN clients c ON c.id = t.client_id
               JOIN companies co ON co.id = c.company_id
               LEFT JOIN fraud_evaluations e ON e.transaction_id = t.id
               LEFT JOIN tickets tk ON tk.transaction_id = t.id
               WHERE t.id = %s""",
            (transactionId,),
        ).fetchone()
        if not order:
            return None
        items = connection.execute(
            """SELECT ti.product_id AS "productId", p.name, p.category,
                      ti.quantity, ti.unit_price AS "unitPrice"
               FROM transaction_items ti JOIN products p ON p.id = ti.product_id
               WHERE ti.transaction_id = %s ORDER BY ti.id""",
            (transactionId,),
        ).fetchall()
    order["items"] = items
    order["categories"] = sorted({item["category"] for item in items})
    return order


def listOrders(limit):
    with connectDb() as connection:
        return connection.execute(
            """SELECT t.id, co.name AS "companyName", c.full_name AS "clientName",
                      t.amount, t.currency, t.country_code AS "countryCode",
                      t.order_status AS "orderStatus", t.occurred_at AS "occurredAt",
                      e.decision, e.decision_source AS "decisionSource", tk.id AS "ticketId"
               FROM transactions t
               JOIN clients c ON c.id = t.client_id
               JOIN companies co ON co.id = c.company_id
               LEFT JOIN fraud_evaluations e ON e.transaction_id = t.id
               LEFT JOIN tickets tk ON tk.transaction_id = t.id
               WHERE t.source = 'LIVE'
               ORDER BY t.id DESC LIMIT %s""",
            (limit,),
        ).fetchall()


def loadHistoricalContext(connection, order):
    history = connection.execute(
        """SELECT amount, country_code AS "countryCode", device_id AS "deviceId"
           FROM transactions
           WHERE client_id = %s AND source = 'HISTORICAL' AND occurred_at < %s""",
        (order["clientId"], order["occurredAt"]),
    ).fetchall()
    categories = connection.execute(
        """SELECT DISTINCT p.category
           FROM transactions t
           JOIN transaction_items ti ON ti.transaction_id = t.id
           JOIN products p ON p.id = ti.product_id
           WHERE t.client_id = %s AND t.source = 'HISTORICAL' AND t.occurred_at < %s""",
        (order["clientId"], order["occurredAt"]),
    ).fetchall()
    amounts = [row["amount"] for row in history]
    companyHistory = connection.execute(
        """SELECT t.amount, t.country_code AS "countryCode"
           FROM transactions t JOIN clients c ON c.id = t.client_id
           WHERE c.company_id = %s AND t.source = 'HISTORICAL'
             AND t.occurred_at < %s""",
        (order["companyId"], order["occurredAt"]),
    ).fetchall()
    companyAmounts = [row["amount"] for row in companyHistory]
    return {
        "historyCount": len(history),
        "medianAmount": median(amounts) if amounts else Decimal("0.00"),
        "countries": sorted({row["countryCode"] for row in history}),
        "devices": sorted({row["deviceId"] for row in history if row["deviceId"]}),
        "categories": sorted({row["category"] for row in categories}),
        "companyHistoryCount": len(companyHistory),
        "companyMedianAmount": median(companyAmounts) if companyAmounts else Decimal("0.00"),
        "companyCountries": sorted({row["countryCode"] for row in companyHistory}),
    }


def loadIndustryCategories(connection, clientId):
    rows = connection.execute(
        """SELECT ic.category FROM industry_categories ic
           JOIN companies co ON co.industry = ic.industry
           JOIN clients c ON c.company_id = co.id
           WHERE c.id = %s""",
        (clientId,),
    ).fetchall()
    return sorted({row["category"] for row in rows})


def countRecentOrders(connection, order):
    return connection.execute(
        """SELECT count(*) AS total FROM transactions
           WHERE client_id = %s AND source = 'LIVE' AND id <> %s
             AND occurred_at >= %s AND occurred_at < %s""",
        (
            order["clientId"], order["id"],
            order["occurredAt"] - timedelta(minutes=10), order["occurredAt"],
        ),
    ).fetchone()["total"]


def getClientAgeDays(connection, order):
    client = connection.execute(
        'SELECT created_at AS "createdAt" FROM clients WHERE id = %s',
        (order["clientId"],),
    ).fetchone()
    return (order["occurredAt"] - client["createdAt"]).days


def getContext(order):
    with connectDb() as connection:
        return {
            **loadHistoricalContext(connection, order),
            "industryCategories": loadIndustryCategories(connection, order["clientId"]),
            "recentCount": countRecentOrders(connection, order),
            "clientAgeDays": getClientAgeDays(connection, order),
        }


def claimEvaluation(transactionId):
    with connectDb() as connection:
        claimed = connection.execute(
            """UPDATE fraud_evaluations SET status = 'IN_PROGRESS', updated_at = now()
               WHERE transaction_id = %s AND (
                 status IN ('PENDING', 'PENDING_RETRY')
                 OR (status = 'IN_PROGRESS' AND updated_at < now() - interval '2 minutes')
               )
               RETURNING id""",
            (transactionId,),
        ).fetchone()
    return claimed is not None


def completeEvaluation(transactionId, decision, source, signals, explanation, modelName, evidenceCodes=None):
    orderStatus = "HELD_FOR_REVIEW" if decision == "FRAUD" else "NORMAL"
    promptVersion = "screen-v3" if source == "LLM" else None
    with connectDb() as connection:
        connection.execute(
            """UPDATE fraud_evaluations
               SET status = 'COMPLETED', decision = %s, decision_source = %s,
                   signals = %s, evidence_codes = %s, explanation = %s, model_name = %s,
                   prompt_version = %s,
                   error_message = NULL, attempt_count = attempt_count + 1, updated_at = now()
               WHERE transaction_id = %s AND status <> 'COMPLETED'""",
            (
                decision, source, Jsonb(signals), Jsonb(evidenceCodes or []),
                explanation, modelName, promptVersion, transactionId,
            ),
        )
        connection.execute(
            "UPDATE transactions SET order_status = %s WHERE id = %s",
            (orderStatus, transactionId),
        )


def markEvaluationRetry(transactionId, signals, errorMessage):
    with connectDb() as connection:
        connection.execute(
            """UPDATE fraud_evaluations
               SET status = 'PENDING_RETRY', signals = %s, error_message = %s,
                   attempt_count = attempt_count + 1, updated_at = now()
               WHERE transaction_id = %s AND status <> 'COMPLETED'""",
            (Jsonb(signals), errorMessage[:300], transactionId),
        )
        connection.execute(
            "UPDATE transactions SET order_status = 'HELD_FOR_REVIEW' WHERE id = %s",
            (transactionId,),
        )
