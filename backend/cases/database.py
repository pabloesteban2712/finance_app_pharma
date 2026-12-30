import os

import psycopg
from psycopg.rows import dict_row


def connectDb():
    dbUrl = os.environ.get("DATABASE_URL", "postgresql://insud:insud@localhost:5432/insud")
    return psycopg.connect(dbUrl, row_factory=dict_row)


def listActors():
    with connectDb() as connection:
        actors = connection.execute(
            "SELECT DISTINCT ON (role) id, role, department "
            "FROM internal_users WHERE is_active = TRUE ORDER BY role, id"
        ).fetchall()
    actorsByRole = {actor["role"]: actor for actor in actors}
    roleNames = {"READER": "Lector", "REVIEWER": "Revisor", "ADMIN": "Administrador"}
    internalActors = [
        {**actorsByRole[role], "displayName": roleNames[role]}
        for role in ("READER", "REVIEWER", "ADMIN") if role in actorsByRole
    ]
    return [{"id": 0, "role": "CLIENT", "department": None, "displayName": "Cliente"}, *internalActors]


def getActor(connection, actorId):
    return connection.execute(
        'SELECT u.id, u.display_name AS "displayName", u.role, u.department '
        'FROM internal_users u WHERE u.id = %s AND u.is_active = TRUE '
        'AND u.id = (SELECT min(id) FROM internal_users WHERE role = u.role AND is_active = TRUE)',
        (actorId,),
    ).fetchone()


def getTicketForUpdate(connection, ticketId):
    return connection.execute(
        'SELECT id, transaction_id AS "transactionId", evaluation_id AS "evaluationId", '
        'status, current_department AS "currentDepartment", '
        'current_assignee_id AS "currentAssigneeId", fraud_owner_id AS "fraudOwnerId", '
        'resolution FROM tickets WHERE id = %s FOR UPDATE',
        (ticketId,),
    ).fetchone()


def getOpenRequest(connection, ticketId):
    return connection.execute(
        'SELECT id, from_department AS "fromDepartment", to_department AS "toDepartment", '
        'question FROM ticket_requests WHERE ticket_id = %s AND answer IS NULL FOR UPDATE',
        (ticketId,),
    ).fetchone()


def addEvent(connection, ticketId, actorId, eventType, comment, fromStatus, toStatus):
    connection.execute(
        """INSERT INTO ticket_events
             (ticket_id, actor_id, event_type, comment, from_status, to_status)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (ticketId, actorId, eventType, comment, fromStatus, toStatus),
    )


def getTicket(ticketId):
    with connectDb() as connection:
        ticket = connection.execute(
            """SELECT tk.id, tk.transaction_id AS "transactionId", tk.status,
                      tk.current_department AS "currentDepartment",
                      tk.current_assignee_id AS "currentAssigneeId",
                      tk.fraud_owner_id AS "fraudOwnerId", tk.resolution,
                      tk.resolution_note AS "resolutionNote",
                      tk.created_at AS "createdAt", tk.updated_at AS "updatedAt",
                      tk.resolved_at AS "resolvedAt", t.amount, t.currency,
                      t.order_status AS "orderStatus", t.country_code AS "countryCode",
                      t.channel, t.payment_method AS "paymentMethod",
                      c.full_name AS "clientName", co.name AS "companyName",
                      e.signals, e.evidence_codes AS "evidenceCodes", e.explanation,
                      e.decision, e.decision_source AS "decisionSource",
                      e.rule_version AS "ruleVersion", e.prompt_version AS "promptVersion"
               FROM tickets tk
               JOIN transactions t ON t.id = tk.transaction_id
               JOIN clients c ON c.id = t.client_id
               JOIN companies co ON co.id = c.company_id
               JOIN fraud_evaluations e ON e.id = tk.evaluation_id
               WHERE tk.id = %s""",
            (ticketId,),
        ).fetchone()
        if not ticket:
            return None
        requests = connection.execute(
            """SELECT id, from_department AS "fromDepartment",
                      to_department AS "toDepartment", question, answer,
                      asked_by AS "askedBy", answered_by AS "answeredBy",
                      created_at AS "createdAt", answered_at AS "answeredAt"
               FROM ticket_requests WHERE ticket_id = %s ORDER BY id""",
            (ticketId,),
        ).fetchall()
        events = connection.execute(
            """SELECT ev.id, ev.actor_id AS "actorId",
                      CASE u.role WHEN 'READER' THEN 'Lector'
                                  WHEN 'REVIEWER' THEN 'Revisor'
                                  WHEN 'ADMIN' THEN 'Administrador' END AS "actorName",
                      ev.event_type AS "eventType", ev.comment,
                      ev.from_status AS "fromStatus", ev.to_status AS "toStatus",
                      ev.created_at AS "createdAt"
               FROM ticket_events ev LEFT JOIN internal_users u ON u.id = ev.actor_id
               WHERE ev.ticket_id = %s ORDER BY ev.id""",
            (ticketId,),
        ).fetchall()
    ticket["requests"] = requests
    ticket["events"] = events
    return ticket


def listTickets(limit):
    with connectDb() as connection:
        return connection.execute(
            """SELECT tk.id, tk.transaction_id AS "transactionId", tk.status,
                      tk.current_department AS "currentDepartment",
                      tk.current_assignee_id AS "currentAssigneeId", tk.resolution,
                      tk.created_at AS "createdAt", t.amount, t.currency,
                      c.full_name AS "clientName", co.name AS "companyName"
               FROM tickets tk
               JOIN transactions t ON t.id = tk.transaction_id
               JOIN clients c ON c.id = t.client_id
               JOIN companies co ON co.id = c.company_id
               ORDER BY CASE WHEN tk.status = 'RESOLVED' THEN 1 ELSE 0 END,
                        tk.created_at DESC LIMIT %s""",
            (limit,),
        ).fetchall()


def getDashboard():
    with connectDb() as connection:
        totals = connection.execute(
            """SELECT count(*) AS "transactionCount",
                      count(*) FILTER (WHERE decision IS NOT NULL) AS "evaluatedCount",
                      coalesce(sum(amount), 0) AS "transactionAmount",
                      count(*) FILTER (WHERE decision = 'FRAUD') AS "flaggedCount",
                      coalesce(sum(amount) FILTER (WHERE order_status = 'BLOCKED'), 0) AS "blockedAmount",
                      coalesce(sum(amount) FILTER (WHERE order_status = 'HELD_FOR_REVIEW'), 0) AS "heldAmount"
               FROM live_transaction_facts"""
        ).fetchone()
        ticketTotals = connection.execute(
            """SELECT count(*) FILTER (WHERE status <> 'RESOLVED') AS "openTickets",
                      count(*) FILTER (WHERE resolution = 'CONFIRMED_FRAUD') AS "confirmedFraud",
                      count(*) FILTER (WHERE resolution = 'FALSE_ALARM') AS "falseAlarms",
                      count(*) FILTER (WHERE status = 'RESOLVED') AS "resolvedTickets",
                      count(*) FILTER (WHERE status = 'RESOLVED'
                        AND resolved_at <= created_at + interval '24 hours') AS "resolvedWithin24Hours",
                      round(max(extract(epoch FROM now() - created_at) / 3600)
                        FILTER (WHERE status <> 'RESOLVED')::numeric, 2) AS "oldestOpenHours",
                      round(avg(extract(epoch FROM resolved_at - created_at) / 3600)
                        FILTER (WHERE resolved_at IS NOT NULL)::numeric, 2) AS "averageResolutionHours"
               FROM tickets"""
        ).fetchone()
        byDepartment = connection.execute(
            """SELECT current_department AS department, count(*) AS total
               FROM tickets WHERE status <> 'RESOLVED'
               GROUP BY current_department ORDER BY current_department"""
        ).fetchall()
        byDay = connection.execute(
            """SELECT (occurred_at AT TIME ZONE 'UTC')::date AS day,
                      count(*) AS transactions,
                      coalesce(sum(amount), 0) AS amount,
                      count(*) FILTER (WHERE decision = 'FRAUD') AS flagged
               FROM live_transaction_facts
               GROUP BY day ORDER BY day DESC LIMIT 14"""
        ).fetchall()
        byCountry = connection.execute(
            """SELECT country_code AS "countryCode", count(*) AS transactions,
                      count(*) FILTER (WHERE decision = 'FRAUD') AS flagged
               FROM live_transaction_facts
               GROUP BY country_code ORDER BY flagged DESC, transactions DESC LIMIT 10"""
        ).fetchall()
        byChannel = connection.execute(
            """SELECT channel, count(*) AS transactions,
                      count(*) FILTER (WHERE decision = 'FRAUD') AS flagged
               FROM live_transaction_facts
               GROUP BY channel ORDER BY flagged DESC, transactions DESC"""
        ).fetchall()
        byCompany = connection.execute(
            """SELECT company_id AS "companyId", company_name AS "companyName",
                      count(*) AS transactions, coalesce(sum(amount), 0) AS amount,
                      count(*) FILTER (WHERE decision = 'FRAUD') AS flagged
               FROM live_transaction_facts
               GROUP BY company_id, company_name
               ORDER BY transactions DESC, company_name LIMIT 20"""
        ).fetchall()
        byClient = connection.execute(
            """SELECT client_id AS "clientId", client_name AS "clientName",
                      company_name AS "companyName", count(*) AS transactions,
                      coalesce(sum(amount), 0) AS amount,
                      count(*) FILTER (WHERE decision = 'FRAUD') AS flagged
               FROM live_transaction_facts
               GROUP BY client_id, client_name, company_name
               ORDER BY transactions DESC, client_name LIMIT 20"""
        ).fetchall()
        byCategory = connection.execute(
            """SELECT p.category, count(DISTINCT f.transaction_id) AS transactions,
                      coalesce(sum(ti.quantity * ti.unit_price), 0) AS amount,
                      count(DISTINCT f.transaction_id) FILTER (WHERE f.decision = 'FRAUD') AS flagged
               FROM live_transaction_facts f
               JOIN transaction_items ti ON ti.transaction_id = f.transaction_id
               JOIN products p ON p.id = ti.product_id
               GROUP BY p.category ORDER BY flagged DESC, transactions DESC"""
        ).fetchall()
        byProduct = connection.execute(
            """SELECT p.id AS "productId", p.name AS "productName", p.category,
                      count(DISTINCT f.transaction_id) AS transactions,
                      coalesce(sum(ti.quantity * ti.unit_price), 0) AS amount,
                      count(DISTINCT f.transaction_id) FILTER (WHERE f.decision = 'FRAUD') AS flagged
               FROM live_transaction_facts f
               JOIN transaction_items ti ON ti.transaction_id = f.transaction_id
               JOIN products p ON p.id = ti.product_id
               GROUP BY p.id, p.name, p.category
               ORDER BY transactions DESC, p.name LIMIT 20"""
        ).fetchall()
    flaggedCount = totals["flaggedCount"] or 0
    resolvedCount = (ticketTotals["confirmedFraud"] or 0) + (ticketTotals["falseAlarms"] or 0)
    resolvedTickets = ticketTotals["resolvedTickets"] or 0
    return {
        **totals,
        **ticketTotals,
        "flaggedShare": round(flaggedCount / totals["evaluatedCount"] * 100, 2)
        if totals["evaluatedCount"] else 0,
        "falseAlarmShare": round((ticketTotals["falseAlarms"] or 0) / resolvedCount * 100, 2)
        if resolvedCount else 0,
        "resolutionWithin24Share": round((ticketTotals["resolvedWithin24Hours"] or 0) / resolvedTickets * 100, 2)
        if resolvedTickets else 0,
        "byDepartment": byDepartment,
        "byDay": byDay,
        "byCountry": byCountry,
        "byChannel": byChannel,
        "byCompany": byCompany,
        "byClient": byClient,
        "byCategory": byCategory,
        "byProduct": byProduct,
    }
