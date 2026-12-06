import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.analytics.insights_engine import generate_ai_insights
from app.analytics.rfm import run_rfm_segmentation
from app.core.security import (
    ROLE_ANALYST,
    ROLE_MANAGER,
    ROLE_ORG_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_VIEWER,
    hash_password,
)
from app.database.session import SessionLocal
from app.ml.churn import train_and_predict_churn
from app.ml.clv import train_and_predict_clv
from app.models.customer import Company, Customer
from app.models.organization import Organization
from app.models.sales import Order, OrderItem, Product, Refund, Transaction
from app.models.user import User


FIRST_NAMES = [
    "Ava", "Liam", "Sophia", "Noah", "Isabella", "Ethan", "Mia", "Lucas", "Amelia", "Mason",
    "Harper", "Elijah", "Evelyn", "Logan", "Abigail", "James", "Emily", "Benjamin", "Charlotte", "Oliver",
    "Aria", "Jacob", "Scarlett", "Michael", "Grace", "Daniel", "Chloe", "Henry", "Victoria", "Sebastian",
    "Riley", "Jack", "Zoey", "Aiden", "Nora", "Owen", "Lily", "Samuel", "Hannah", "Matthew",
]

LAST_NAMES = [
    "Patel", "Morgan", "Bennett", "Chen", "Rodriguez", "Thompson", "Kim", "Walker", "Garcia", "Wright",
    "Lopez", "Hill", "Scott", "Adams", "Baker", "Nelson", "Carter", "Mitchell", "Perez", "Roberts",
    "Turner", "Phillips", "Campbell", "Parker", "Evans", "Edwards", "Collins", "Stewart", "Sanchez", "Morris",
]

COMPANY_NAMES = [
    "Apex Cloud Systems", "Northstar Logistics", "Vanguard FinTech", "BluePeak Health", "Meridian Retail",
    "Vertex Manufacturing", "Summit Security", "Horizon Energy", "Cobalt Analytics", "Atlas Supply Chain",
    "Stratos Media", "Solstice BioLabs", "Canyon Commerce", "Helios Robotics", "Kestrel Software",
    "Pinnacle Telecom", "Redwood Hospitality", "Boreal Freight", "Aether AI Corp", "Keystone Financial",
]

INDUSTRIES = ["SaaS & Cloud", "FinTech", "E-Commerce", "Healthcare", "Logistics", "Manufacturing", "Media"]

REGIONS_AND_CITIES = [
    ("North America", "New York, USA"),
    ("North America", "San Francisco, USA"),
    ("North America", "Toronto, Canada"),
    ("Europe", "London, UK"),
    ("Europe", "Berlin, Germany"),
    ("Europe", "Amsterdam, Netherlands"),
    ("Asia Pacific", "Singapore"),
    ("Asia Pacific", "Sydney, Australia"),
    ("Asia Pacific", "Tokyo, Japan"),
    ("Latin America", "Sao Paulo, Brazil"),
]

CATEGORIES = [
    "Enterprise Suite",
    "Analytics Add-ons",
    "Cloud Storage",
    "Support & SLA",
    "API Integrations",
    "Security & Compliance",
]

SOURCES = ["Organic Search", "Partner Referral", "Outbound Sales", "Product-Led Trial", "Enterprise Event"]
PAYMENT_METHODS = ["Credit Card", "ACH Transfer", "Wire Transfer", "Corporate Invoice"]
CHANNELS = ["Web", "Enterprise Direct", "Self-Serve Portal", "Partner Channel"]


def seed_demo_data(db: Session) -> dict:
    """
    Reproducible synthetic demonstration data seeder (seed=42).
    Creates:
    - Primary demo organization ('Acme Enterprise Analytics [Demo]') + secondary isolated org
    - 5 role users + 1 isolated org user
    - 20 companies
    - 100 products
    - 500 customers
    - 1,500+ orders/transactions across 14 months + realistic refunds
    - RFM segments, Churn ML predictions, CLV ML predictions, AI insights
    """
    existing_org = db.query(Organization).filter(Organization.slug == "acme-demo").first()
    if existing_org:
        return {"seeded": False, "message": "Demo data already exists"}

    rng = random.Random(42)
    now = datetime.now(timezone.utc)

    # 1. Organizations
    demo_org = Organization(
        name="Acme Enterprise Analytics (Demo)",
        slug="acme-demo",
        industry="SaaS & Cloud",
        plan="Enterprise",
    )
    second_org = Organization(
        name="Nexus Retail Group (Isolated Demo)",
        slug="nexus-demo",
        industry="E-Commerce",
        plan="Growth",
    )
    db.add_all([demo_org, second_org])
    db.flush()

    # 2. Users (all 5 roles)
    demo_pw = hash_password("InsightDemo123!")
    users = [
        User(full_name="Elena Vance", email="superadmin@insightcrm.demo", password_hash=demo_pw, organization_id=demo_org.id, role=ROLE_SUPER_ADMIN, status="active"),
        User(full_name="Marcus Sterling", email="admin@insightcrm.demo", password_hash=demo_pw, organization_id=demo_org.id, role=ROLE_ORG_ADMIN, status="active"),
        User(full_name="Priya Nair", email="manager@insightcrm.demo", password_hash=demo_pw, organization_id=demo_org.id, role=ROLE_MANAGER, status="active"),
        User(full_name="David Kim", email="analyst@insightcrm.demo", password_hash=demo_pw, organization_id=demo_org.id, role=ROLE_ANALYST, status="active"),
        User(full_name="Claire Brooks", email="viewer@insightcrm.demo", password_hash=demo_pw, organization_id=demo_org.id, role=ROLE_VIEWER, status="active"),
        User(full_name="Jordan Blake", email="nexus@insightcrm.demo", password_hash=demo_pw, organization_id=second_org.id, role=ROLE_ORG_ADMIN, status="active"),
    ]
    db.add_all(users)
    db.flush()

    # 3. 20 Companies
    companies = []
    for i, cname in enumerate(COMPANY_NAMES):
        reg, loc = REGIONS_AND_CITIES[i % len(REGIONS_AND_CITIES)]
        comp = Company(
            organization_id=demo_org.id,
            name=cname,
            industry=INDUSTRIES[i % len(INDUSTRIES)],
            website=f"https://www.{cname.lower().replace(' ', '')}.example.com",
            location=loc,
            size=rng.choice(["50-200", "200-500", "500-2000", "2000+"]),
            annual_revenue=round(rng.uniform(2_500_000, 120_000_000), 2),
            is_synthetic=True,
        )
        companies.append(comp)
    db.add_all(companies)
    db.flush()

    # 4. 100 Products
    products = []
    adjectives = ["Core", "Pro", "Enterprise", "Scale", "Insight", "Prime", "Velocity", "Shield", "Pulse", "Edge"]
    nouns = ["License", "Seat Pack", "Connector", "Audit Module", "Data Pipeline", "Telemetry", "Vault", "Copilot", "Report Engine", "Gateway"]
    for idx in range(100):
        cat = CATEGORIES[idx % len(CATEGORIES)]
        is_sub = (idx % 3 != 0)
        price = round(rng.uniform(49.0, 1490.0), 2)
        products.append(
            Product(
                organization_id=demo_org.id,
                sku=f"ICRM-{1000 + idx}",
                name=f"{adjectives[idx % 10]} {nouns[(idx // 10) % 10]} v{(idx % 4) + 1}",
                category=cat,
                unit_price=price,
                cost_price=round(price * rng.uniform(0.25, 0.45), 2),
                is_subscription=is_sub,
                billing_cycle="monthly" if is_sub else "one_time",
                is_active=True,
                is_synthetic=True,
            )
        )
    db.add_all(products)
    db.flush()

    # 5. 500 Customers with diverse behavioral archetypes (Champions, Loyal, At-Risk, Hibernating, New)
    customers = []
    archetypes = []
    for i in range(500):
        comp = companies[i % len(companies)]
        reg, loc = REGIONS_AND_CITIES[rng.randrange(len(REGIONS_AND_CITIES))]
        fn = FIRST_NAMES[i % len(FIRST_NAMES)]
        ln = LAST_NAMES[(i * 7 + rng.randint(0, 10)) % len(LAST_NAMES)]

        roll = rng.random()
        if roll < 0.22:
            archetype = "champion"
            reg_days_ago = rng.randint(150, 420)
            status = "active"
        elif roll < 0.48:
            archetype = "loyal"
            reg_days_ago = rng.randint(120, 400)
            status = "active"
        elif roll < 0.65:
            archetype = "new"
            reg_days_ago = rng.randint(3, 55)
            status = "active"
        elif roll < 0.84:
            archetype = "at_risk"
            reg_days_ago = rng.randint(160, 420)
            status = "at_risk"
        else:
            archetype = "inactive"
            reg_days_ago = rng.randint(200, 430)
            status = "inactive"

        reg_dt = now - timedelta(days=reg_days_ago)
        cust = Customer(
            organization_id=demo_org.id,
            company_id=comp.id,
            first_name=fn,
            last_name=ln,
            email=f"{fn.lower()}.{ln.lower()}.{i + 1}@demo-customer.example",
            phone=f"+1-555-{1000 + i:04d}",
            company_name=comp.name,
            industry=comp.industry,
            location=loc,
            region=reg,
            registration_date=reg_dt,
            status=status,
            source=rng.choice(SOURCES),
            total_purchases=0,
            total_revenue=0.0,
            assigned_account_manager_id=users[2].id,
            is_synthetic=True,
        )
        customers.append(cust)
        archetypes.append((archetype, reg_days_ago))

    db.add_all(customers)
    db.flush()

    # Also add 5 customers to second_org to verify org isolation
    for j in range(5):
        db.add(
            Customer(
                organization_id=second_org.id,
                first_name="Nexus",
                last_name=f"Client{j+1}",
                email=f"client{j+1}@nexus-retail.example",
                company_name="Nexus Retail Partner",
                industry="E-Commerce",
                location="Chicago, USA",
                region="North America",
                status="active",
                source="Direct",
                total_purchases=1,
                total_revenue=499.0,
                is_synthetic=True,
            )
        )

    # 6. Generate 1,500+ Orders, OrderItems, Transactions & Refunds across 14 months
    order_counter = 10000
    tx_count = 0
    for cust, (arch, reg_days) in zip(customers, archetypes):
        if arch == "champion":
            n_orders = rng.randint(5, 8)
            max_days_ago = 18
        elif arch == "loyal":
            n_orders = rng.randint(3, 5)
            max_days_ago = 45
        elif arch == "new":
            n_orders = rng.randint(1, 2)
            max_days_ago = min(15, reg_days)
        elif arch == "at_risk":
            n_orders = rng.randint(2, 4)
            max_days_ago = rng.randint(70, 140)
        else:  # inactive
            n_orders = rng.randint(1, 2)
            max_days_ago = rng.randint(150, max(160, reg_days - 10))

        order_dates = []
        for k in range(n_orders):
            if k == 0:
                days_ago = max_days_ago
            else:
                days_ago = rng.randint(max_days_ago, max(max_days_ago + 1, reg_days))
            order_dates.append(now - timedelta(days=days_ago, hours=rng.randint(0, 23)))
        order_dates.sort()

        cust_total = 0.0
        for od in order_dates:
            order_counter += 1
            prod = rng.choice(products)
            qty = rng.randint(1, 4 if arch in ("champion", "loyal") else 2)
            gross = round(prod.unit_price * qty, 2)
            disc = round(gross * rng.choice([0.0, 0.0, 0.05, 0.1]), 2)
            net = round(gross - disc, 2)

            is_refunded = (arch in ("at_risk", "inactive") and rng.random() < 0.12) or (rng.random() < 0.03)
            ord_obj = Order(
                organization_id=demo_org.id,
                customer_id=cust.id,
                order_number=f"ORD-{order_counter}",
                order_date=od,
                status="refunded" if is_refunded else "completed",
                gross_amount=gross,
                discount_amount=disc,
                net_amount=net,
                channel=rng.choice(CHANNELS),
                region=cust.region,
                is_synthetic=True,
            )
            db.add(ord_obj)
            db.flush()

            db.add(
                OrderItem(
                    organization_id=demo_org.id,
                    order_id=ord_obj.id,
                    product_id=prod.id,
                    quantity=qty,
                    unit_price=prod.unit_price,
                    total_price=gross,
                )
            )

            tx_obj = Transaction(
                organization_id=demo_org.id,
                order_id=ord_obj.id,
                customer_id=cust.id,
                transaction_date=od,
                amount=net,
                payment_method=rng.choice(PAYMENT_METHODS),
                status="refunded" if is_refunded else "succeeded",
                reference_code=f"TXN-{order_counter}",
                is_synthetic=True,
            )
            db.add(tx_obj)
            db.flush()
            tx_count += 1

            if is_refunded:
                db.add(
                    Refund(
                        organization_id=demo_org.id,
                        order_id=ord_obj.id,
                        transaction_id=tx_obj.id,
                        customer_id=cust.id,
                        refund_date=od + timedelta(days=rng.randint(1, 7)),
                        amount=net,
                        reason=rng.choice(["Plan downgrade", "Billing adjustment", "Onboarding mismatch"]),
                        status="processed",
                        is_synthetic=True,
                    )
                )
            else:
                cust_total += net

        cust.total_purchases = len(order_dates)
        cust.total_revenue = round(cust_total, 2)
        cust.last_purchase_date = order_dates[-1] if order_dates else None
        cust.last_interaction_date = (
            order_dates[-1] + timedelta(days=rng.randint(0, 5)) if order_dates else cust.registration_date
        )

    db.commit()

    # 7. Populate RFM, Churn ML, CLV ML, and AI Insights
    run_rfm_segmentation(db, demo_org.id)
    train_and_predict_churn(db, demo_org.id)
    train_and_predict_clv(db, demo_org.id)
    generate_ai_insights(db, demo_org.id)

    return {
        "seeded": True,
        "customers": len(customers),
        "companies": len(companies),
        "products": len(products),
        "transactions": tx_count,
    }


if __name__ == "__main__":
    from app.database.base import Base
    from app.database.session import engine

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = seed_demo_data(db)
        print("Seed result:", result)
    finally:
        db.close()
