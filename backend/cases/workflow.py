from backend.cases import database


class WorkflowError(Exception):
    def __init__(self, message, statusCode=409):
        super().__init__(message)
        self.statusCode = statusCode


def requireActor(connection, actorId):
    actor = database.getActor(connection, actorId)
    if not actor:
        raise WorkflowError("Usuario de demostración no encontrado", 401)
    if actor["role"] == "READER":
        raise WorkflowError("El rol lector no puede modificar tickets", 403)
    return actor


def requireTicket(connection, ticketId):
    ticket = database.getTicketForUpdate(connection, ticketId)
    if not ticket:
        raise WorkflowError("Ticket no encontrado", 404)
    return ticket


def createTicket(transactionId, evaluationId):
    with database.connectDb() as connection:
        existing = connection.execute(
            "SELECT id FROM tickets WHERE transaction_id = %s",
            (transactionId,),
        ).fetchone()
        if existing:
            return existing["id"]

        evaluation = connection.execute(
            """SELECT e.id, e.decision, e.status,
                      t.order_status AS "orderStatus"
               FROM fraud_evaluations e
               JOIN transactions t ON t.id = e.transaction_id
               WHERE e.id = %s AND e.transaction_id = %s FOR UPDATE""",
            (evaluationId, transactionId),
        ).fetchone()
        if not evaluation or evaluation["decision"] != "FRAUD" or evaluation["status"] != "COMPLETED":
            raise WorkflowError("Solo una evaluación FRAUD completada puede abrir ticket", 422)
        if evaluation["orderStatus"] != "HELD_FOR_REVIEW":
            raise WorkflowError("La transacción no está retenida para revisión", 422)

        ticketId = connection.execute(
            """INSERT INTO tickets
                 (transaction_id, evaluation_id, status, current_department)
               VALUES (%s, %s, 'OPEN', 'FRAUD') RETURNING id""",
            (transactionId, evaluationId),
        ).fetchone()["id"]
        database.addEvent(connection, ticketId, None, "CREATED", "Alerta FRAUD", None, "OPEN")
    return ticketId


def claimTicket(ticketId, actorId):
    with database.connectDb() as connection:
        actor = requireActor(connection, actorId)
        ticket = requireTicket(connection, ticketId)
        if ticket["status"] not in ("OPEN", "WAITING_ON_DEPARTMENT"):
            raise WorkflowError("El ticket no está en una cola disponible")
        if ticket["currentAssigneeId"]:
            raise WorkflowError("El ticket ya tiene una persona asignada")
        if actor["role"] != "ADMIN" and actor["department"] != ticket["currentDepartment"]:
            raise WorkflowError("El ticket pertenece a otro departamento", 403)

        nextStatus = "IN_REVIEW" if ticket["status"] == "OPEN" else "WAITING_ON_DEPARTMENT"
        fraudOwnerId = actorId if ticket["status"] == "OPEN" else ticket["fraudOwnerId"]
        connection.execute(
            """UPDATE tickets SET status = %s, current_assignee_id = %s,
                      fraud_owner_id = %s, version = version + 1, updated_at = now()
               WHERE id = %s""",
            (nextStatus, actorId, fraudOwnerId, ticketId),
        )
        database.addEvent(
            connection, ticketId, actorId, "CLAIMED", None, ticket["status"], nextStatus
        )
    return database.getTicket(ticketId)


def referTicket(ticketId, actorId, targetDepartment, question):
    with database.connectDb() as connection:
        actor = requireActor(connection, actorId)
        ticket = requireTicket(connection, ticketId)
        if ticket["status"] != "IN_REVIEW" or ticket["currentDepartment"] != "FRAUD":
            raise WorkflowError("Solo un ticket en revisión de Fraude puede derivarse")
        if actor["role"] != "ADMIN" and ticket["currentAssigneeId"] != actorId:
            raise WorkflowError("Solo el analista asignado puede derivar", 403)
        if targetDepartment not in ("CUSTOMER_CARE", "COMPLIANCE"):
            raise WorkflowError("Departamento de destino no válido", 422)

        connection.execute(
            """INSERT INTO ticket_requests
                 (ticket_id, from_department, to_department, question, asked_by)
               VALUES (%s, 'FRAUD', %s, %s, %s)""",
            (ticketId, targetDepartment, question, actorId),
        )
        connection.execute(
            """UPDATE tickets SET status = 'WAITING_ON_DEPARTMENT',
                      current_department = %s, current_assignee_id = NULL,
                      version = version + 1, updated_at = now() WHERE id = %s""",
            (targetDepartment, ticketId),
        )
        database.addEvent(
            connection, ticketId, actorId, "REFERRED", question,
            "IN_REVIEW", "WAITING_ON_DEPARTMENT",
        )
    return database.getTicket(ticketId)


def requireRespondableTicket(connection, ticketId, actorId, actor):
    ticket = requireTicket(connection, ticketId)
    if ticket["status"] != "WAITING_ON_DEPARTMENT":
        raise WorkflowError("El ticket no espera una respuesta")
    if actor["role"] != "ADMIN" and (
        actor["department"] != ticket["currentDepartment"]
        or ticket["currentAssigneeId"] != actorId
    ):
        raise WorkflowError("Solo el agente asignado puede responder", 403)
    openRequest = database.getOpenRequest(connection, ticketId)
    if not openRequest:
        raise WorkflowError("No hay una pregunta pendiente")
    return ticket, openRequest


def saveResponse(connection, ticketId, actorId, requestId, answer):
    connection.execute(
        """UPDATE ticket_requests
           SET answer = %s, answered_by = %s, answered_at = now() WHERE id = %s""",
        (answer, actorId, requestId),
    )
    database.addEvent(
        connection, ticketId, actorId, "ANSWERED", answer,
        "WAITING_ON_DEPARTMENT", "WAITING_ON_DEPARTMENT",
    )


def forwardResponse(connection, ticket, actorId, targetDepartment, question):
    if targetDepartment not in ("CUSTOMER_CARE", "COMPLIANCE"):
        raise WorkflowError("Departamento de destino no válido", 422)
    if targetDepartment == ticket["currentDepartment"]:
        raise WorkflowError("El nuevo departamento debe ser distinto", 422)
    if not question or not question.strip():
        raise WorkflowError("Se necesita una pregunta para pasar el ticket", 422)
    connection.execute(
        """INSERT INTO ticket_requests
             (ticket_id, from_department, to_department, question, asked_by)
           VALUES (%s, %s, %s, %s, %s)""",
        (ticket["id"], ticket["currentDepartment"], targetDepartment, question, actorId),
    )
    connection.execute(
        """UPDATE tickets SET current_department = %s, current_assignee_id = NULL,
                  version = version + 1, updated_at = now() WHERE id = %s""",
        (targetDepartment, ticket["id"]),
    )
    database.addEvent(
        connection, ticket["id"], actorId, "REFERRED", question,
        "WAITING_ON_DEPARTMENT", "WAITING_ON_DEPARTMENT",
    )


def returnResponse(connection, ticketId, actorId):
    connection.execute(
        """UPDATE tickets SET status = 'IN_REVIEW', current_department = 'FRAUD',
                  current_assignee_id = fraud_owner_id,
                  version = version + 1, updated_at = now() WHERE id = %s""",
        (ticketId,),
    )
    database.addEvent(
        connection, ticketId, actorId, "RETURNED", None,
        "WAITING_ON_DEPARTMENT", "IN_REVIEW",
    )


def respondTicket(ticketId, actorId, answer, targetDepartment=None, question=None):
    with database.connectDb() as connection:
        actor = requireActor(connection, actorId)
        ticket, openRequest = requireRespondableTicket(connection, ticketId, actorId, actor)
        saveResponse(connection, ticketId, actorId, openRequest["id"], answer)
        if targetDepartment:
            forwardResponse(connection, ticket, actorId, targetDepartment, question)
        else:
            returnResponse(connection, ticketId, actorId)
    return database.getTicket(ticketId)


def resolveTicket(ticketId, actorId, resolution, note):
    with database.connectDb() as connection:
        actor = requireActor(connection, actorId)
        ticket = requireTicket(connection, ticketId)
        if ticket["status"] != "IN_REVIEW" or ticket["currentDepartment"] != "FRAUD":
            raise WorkflowError("Solo un ticket en revisión de Fraude puede resolverse")
        if actor["role"] != "ADMIN" and (
            actor["department"] != "FRAUD" or ticket["currentAssigneeId"] != actorId
        ):
            raise WorkflowError("Solo el analista asignado puede resolver", 403)
        if resolution not in ("CONFIRMED_FRAUD", "FALSE_ALARM"):
            raise WorkflowError("Resolución no válida", 422)

        orderStatus = "BLOCKED" if resolution == "CONFIRMED_FRAUD" else "RELEASED"
        connection.execute(
            """UPDATE tickets SET status = 'RESOLVED', resolution = %s,
                      resolution_note = %s, resolved_at = now(), updated_at = now(),
                      current_assignee_id = NULL, version = version + 1
               WHERE id = %s""",
            (resolution, note, ticketId),
        )
        connection.execute(
            "UPDATE transactions SET order_status = %s WHERE id = %s",
            (orderStatus, ticket["transactionId"]),
        )
        database.addEvent(
            connection, ticketId, actorId, resolution, note, "IN_REVIEW", "RESOLVED"
        )
    return database.getTicket(ticketId)
