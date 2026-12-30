import os
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import psycopg


companyDefinitions = [
    ("Distribución Madrid", "ES", "HEALTHCARE", ("MEDICAL", "LAB")),
    ("Salud Barcelona", "ES", "HEALTHCARE", ("MEDICAL", "LAB")),
    ("Clínica Lisboa", "PT", "HEALTHCARE", ("MEDICAL", "LAB")),
    ("Laboratorio París", "FR", "LABORATORY", ("LAB", "MEDICAL")),
    ("Oficinas Norte", "ES", "SERVICES", ("OFFICE", "ELECTRONICS")),
    ("Comercio Berlín", "DE", "RETAIL", ("ELECTRONICS", "OFFICE")),
    ("Alimentos Roma", "IT", "FOOD", ("FOOD", "OFFICE")),
    ("Mercado Valencia", "ES", "FOOD", ("FOOD", "OFFICE")),
    ("Tecnología Ámsterdam", "NL", "TECHNOLOGY", ("ELECTRONICS", "OFFICE")),
    ("Servicios Bruselas", "BE", "SERVICES", ("OFFICE", "ELECTRONICS")),
]

categoryNames = {
    "MEDICAL": "Material médico",
    "LAB": "Material de laboratorio",
    "OFFICE": "Material de oficina",
    "ELECTRONICS": "Equipo electrónico",
    "FOOD": "Producto alimentario",
}


def insertCompanies(connection):
    companies = []
    for index, (name, countryCode, industry, categories) in enumerate(companyDefinitions, 1):
        for category in categories:
            connection.execute(
                """INSERT INTO industry_categories (industry, category)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                (industry, category),
            )
        companyId = connection.execute(
            """INSERT INTO companies (name, tax_id, country_code, industry)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (name, f"SEED-TAX-{index:02d}", countryCode, industry),
        ).fetchone()[0]
        companies.append({
            "id": companyId,
            "countryCode": countryCode,
            "categories": categories,
        })
    return companies


def insertProducts(connection):
    products = {}
    for categoryIndex, (category, label) in enumerate(categoryNames.items()):
        products[category] = []
        for productIndex in range(1, 9):
            price = Decimal(20 + productIndex * 10 + categoryIndex * 4)
            productId = connection.execute(
                """INSERT INTO products (sku, name, category, unit_price, unit_cost)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (
                    f"SEED-{category}-{productIndex:02d}",
                    f"{label} {productIndex}",
                    category,
                    price,
                    price * Decimal("0.60"),
                ),
            ).fetchone()[0]
            products[category].append({"id": productId, "price": price})
    return products


def insertClients(connection, companies, now):
    clients = []
    for companyIndex, company in enumerate(companies):
        for clientIndex in range(1, 6):
            isRecent = companyIndex == len(companies) - 1 and clientIndex == 5
            createdAt = now - timedelta(days=7 if isRecent else 400)
            fullName = f"Cliente Demo {companyIndex + 1}-{clientIndex}"
            clientId = connection.execute(
                """INSERT INTO clients
                     (company_id, full_name, email, country_code, risk_level, created_at)
                   VALUES (%s, %s, %s, %s, 'LOW', %s) RETURNING id""",
                (
                    company["id"],
                    fullName,
                    f"cliente-{companyIndex + 1}-{clientIndex}@example.test",
                    company["countryCode"],
                    createdAt,
                ),
            ).fetchone()[0]
            clients.append({
                "id": clientId,
                "companyId": company["id"],
                "countryCode": company["countryCode"],
                "categories": company["categories"],
                "isRecent": isRecent,
            })
    return clients


def insertUsers(connection):
    users = [
        ("Ana — Fraud Operations", "REVIEWER", "FRAUD"),
        ("Bruno — Atención al Cliente", "REVIEWER", "CUSTOMER_CARE"),
        ("Carla — Compliance", "REVIEWER", "COMPLIANCE"),
        ("Diego — Finanzas", "READER", "FINANCE"),
        ("Eva — Administración", "ADMIN", "FRAUD"),
    ]
    for displayName, role, department in users:
        connection.execute(
            "INSERT INTO internal_users (display_name, role, department) VALUES (%s, %s, %s)",
            (displayName, role, department),
        )


def insertOrder(connection, externalId, client, occurredAt, items):
    amount = sum((item["price"] * item["quantity"] for item in items), Decimal("0.00"))
    transactionId = connection.execute(
        """INSERT INTO transactions
             (client_id, amount, currency, channel, payment_method, country_code,
              device_id, occurred_at, source, external_id, order_status)
           VALUES (%s, %s, 'EUR', 'WEB', 'CARD', %s, %s, %s,
                   'HISTORICAL', %s, 'HISTORICAL') RETURNING id""",
        (
            client["id"],
            amount,
            client["countryCode"],
            f"seed-{client['id']}-device-1",
            occurredAt,
            externalId,
        ),
    ).fetchone()[0]
    for item in items:
        connection.execute(
            """INSERT INTO transaction_items (transaction_id, product_id, quantity, unit_price)
               VALUES (%s, %s, %s, %s)""",
            (transactionId, item["id"], item["quantity"], item["price"]),
        )


def insertReferenceHistory(connection, firstClient, products, now):
    firstProduct = products["MEDICAL"][-1]
    for orderNumber in range(1, 14):
        occurredAt = now - timedelta(days=(14 - orderNumber) * 7, hours=3)
        insertOrder(
            connection,
            f"seed-{orderNumber:04d}",
            firstClient,
            occurredAt,
            [{"id": firstProduct["id"], "price": firstProduct["price"], "quantity": 3}],
        )

def insertRandomHistory(connection, establishedClients, products, now):
    randomSource = random.Random(42)
    for orderNumber in range(14, 1001):
        client = establishedClients[1 + (orderNumber - 14) % (len(establishedClients) - 1)]
        category = randomSource.choice(client["categories"])
        product = randomSource.choice(products[category])
        quantity = randomSource.randint(1, 4)
        daysAgo = randomSource.randint(1, 90)
        minutesAgo = randomSource.randint(0, 1439)
        occurredAt = now - timedelta(days=daysAgo, minutes=minutesAgo)
        insertOrder(
            connection,
            f"seed-{orderNumber:04d}",
            client,
            occurredAt,
            [{"id": product["id"], "price": product["price"], "quantity": quantity}],
        )


def insertHistory(connection, clients, products, now):
    establishedClients = [client for client in clients if not client["isRecent"]]
    insertReferenceHistory(connection, establishedClients[0], products, now)
    insertRandomHistory(connection, establishedClients, products, now)


def main():
    dbUrl = os.environ.get("DATABASE_URL", "postgresql://insud:insud@localhost:5432/insud")
    now = datetime.now(timezone.utc)
    with psycopg.connect(dbUrl) as connection:
        with connection.transaction():
            existingCount = connection.execute(
                "SELECT count(*) FROM transactions WHERE source = 'HISTORICAL'"
            ).fetchone()[0]
            if existingCount == 1000:
                print("Historical seed already present: 1000 transactions")
                return
            if existingCount:
                raise RuntimeError(f"Found {existingCount} historical transactions; seed was not applied")

            companies = insertCompanies(connection)
            products = insertProducts(connection)
            clients = insertClients(connection, companies, now)
            insertUsers(connection)
            insertHistory(connection, clients, products, now)
            print("Created 10 companies, 50 clients, 40 products and 1000 historical transactions")


if __name__ == "__main__":
    main()
