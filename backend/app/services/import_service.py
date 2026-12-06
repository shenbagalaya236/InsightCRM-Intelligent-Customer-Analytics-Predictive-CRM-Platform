import io
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.operations import ImportJob
from app.models.sales import Order, Transaction

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

CUSTOMER_FIELD_ALIASES = {
    "first_name": ["first_name", "firstname", "first", "given_name"],
    "last_name": ["last_name", "lastname", "last", "surname", "family_name"],
    "email": ["email", "email_address", "e-mail", "mail"],
    "phone": ["phone", "phone_number", "telephone", "mobile"],
    "company_name": ["company_name", "company", "organization", "account"],
    "industry": ["industry", "sector", "vertical"],
    "location": ["location", "city", "address"],
    "region": ["region", "territory", "country", "area"],
    "status": ["status", "customer_status"],
    "source": ["source", "channel", "acquisition_source"],
    "registration_date": ["registration_date", "created_at", "signup_date", "joined_date"],
}

TRANSACTION_FIELD_ALIASES = {
    "customer_email": ["customer_email", "email", "buyer_email"],
    "amount": ["amount", "net_amount", "total", "price", "revenue"],
    "transaction_date": ["transaction_date", "order_date", "date", "created_at"],
    "payment_method": ["payment_method", "method", "payment_type"],
    "status": ["status", "payment_status"],
    "reference_code": ["reference_code", "reference", "transaction_id", "order_number"],
}


def read_uploaded_dataframe(filename: str, content: bytes) -> pd.DataFrame:
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(content))
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        df = pd.read_excel(io.BytesIO(content))
    else:
        raise ValueError("Unsupported file format. Please upload .csv or .xlsx")
    df = df.astype(object).where(pd.notnull(df), None)
    return df


def suggest_column_mapping(columns: List[str], import_type: str = "customers") -> Dict[str, Optional[str]]:
    aliases = CUSTOMER_FIELD_ALIASES if import_type == "customers" else TRANSACTION_FIELD_ALIASES
    normalized = {c.lower().strip().replace(" ", "_"): c for c in columns}
    mapping: Dict[str, Optional[str]] = {}
    for target_field, candidates in aliases.items():
        matched = None
        for cand in candidates:
            if cand in normalized:
                matched = normalized[cand]
                break
        mapping[target_field] = matched
    return mapping


def preview_import_file(filename: str, content: bytes, import_type: str = "customers") -> Dict[str, Any]:
    df = read_uploaded_dataframe(filename, content)
    cols = [str(c) for c in df.columns]
    suggested = suggest_column_mapping(cols, import_type=import_type)
    preview_rows = df.head(10).to_dict(orient="records")
    # Convert non-JSON types safely
    clean_rows = []
    for r in preview_rows:
        clean_rows.append({str(k): (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in r.items()})
    return {
        "filename": filename,
        "import_type": import_type,
        "total_rows": int(len(df)),
        "detected_columns": cols,
        "suggested_mapping": suggested,
        "preview": clean_rows,
    }


def execute_import(
    db: Session,
    org_id: int,
    user_id: int,
    filename: str,
    content: bytes,
    import_type: str,
    mapping: Dict[str, Optional[str]],
) -> Dict[str, Any]:
    df = read_uploaded_dataframe(filename, content)
    total = int(len(df))
    errors: List[Dict[str, Any]] = []
    success = 0

    if import_type == "customers":
        existing_emails = {
            e[0].lower()
            for e in db.query(Customer.email).filter(Customer.organization_id == org_id).all()
        }
        seen_in_file = set()

        for idx, row in df.iterrows():
            row_num = int(idx) + 2  # 1-indexed + header
            def _val(field: str) -> Optional[str]:
                src = mapping.get(field)
                if not src or src not in df.columns:
                    return None
                v = row[src]
                if v is None or (isinstance(v, float) and pd.isna(v)):
                    return None
                return str(v).strip()

            first_name = _val("first_name")
            last_name = _val("last_name")
            email = (_val("email") or "").lower()
            reg_raw = _val("registration_date")

            if not first_name or not last_name or not email:
                errors.append({"row": row_num, "email": email, "error": "Missing required field (first_name, last_name, or email)"})
                continue
            if not EMAIL_REGEX.match(email):
                errors.append({"row": row_num, "email": email, "error": "Invalid email format"})
                continue
            if email in existing_emails or email in seen_in_file:
                errors.append({"row": row_num, "email": email, "error": "Duplicate customer email"})
                continue

            reg_dt = datetime.now(timezone.utc)
            if reg_raw:
                try:
                    reg_dt = pd.to_datetime(reg_raw).to_pydatetime().replace(tzinfo=timezone.utc)
                except Exception:
                    errors.append({"row": row_num, "email": email, "error": f"Invalid registration date: {reg_raw}"})
                    continue

            seen_in_file.add(email)
            status_val = (_val("status") or "active").lower()
            if status_val not in {"active", "inactive", "at_risk"}:
                status_val = "active"

            db.add(
                Customer(
                    organization_id=org_id,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    phone=_val("phone"),
                    company_name=_val("company_name"),
                    industry=_val("industry") or "Technology",
                    location=_val("location") or "United States",
                    region=_val("region") or "North America",
                    status=status_val,
                    source=_val("source") or "Import",
                    registration_date=reg_dt,
                    is_synthetic=False,
                )
            )
            success += 1
        db.commit()

    else:  # transactions import
        cust_by_email = {
            c.email.lower(): c
            for c in db.query(Customer).filter(Customer.organization_id == org_id).all()
        }
        existing_refs = {
            r[0]
            for r in db.query(Transaction.reference_code).filter(Transaction.organization_id == org_id).all()
        }
        for idx, row in df.iterrows():
            row_num = int(idx) + 2
            def _tval(field: str) -> Optional[str]:
                src = mapping.get(field)
                if not src or src not in df.columns:
                    return None
                v = row[src]
                if v is None or (isinstance(v, float) and pd.isna(v)):
                    return None
                return str(v).strip()

            email = (_tval("customer_email") or "").lower()
            amt_raw = _tval("amount")
            date_raw = _tval("transaction_date")
            ref = _tval("reference_code") or f"IMP-{org_id}-{row_num}-{int(datetime.now(timezone.utc).timestamp())}"

            if not email or not amt_raw:
                errors.append({"row": row_num, "email": email, "error": "Missing required customer_email or amount"})
                continue
            cust = cust_by_email.get(email)
            if not cust:
                errors.append({"row": row_num, "email": email, "error": "Customer email not found in organization"})
                continue
            try:
                amount = float(amt_raw)
                if amount < 0:
                    raise ValueError("negative")
            except ValueError:
                errors.append({"row": row_num, "email": email, "error": f"Invalid numeric amount: {amt_raw}"})
                continue
            if ref in existing_refs:
                errors.append({"row": row_num, "email": email, "error": f"Duplicate transaction reference: {ref}"})
                continue

            tx_dt = datetime.now(timezone.utc)
            if date_raw:
                try:
                    tx_dt = pd.to_datetime(date_raw).to_pydatetime().replace(tzinfo=timezone.utc)
                except Exception:
                    errors.append({"row": row_num, "email": email, "error": f"Invalid transaction date: {date_raw}"})
                    continue

            existing_refs.add(ref)
            ord_obj = Order(
                organization_id=org_id,
                customer_id=cust.id,
                order_number=f"ORD-{ref[:20]}",
                order_date=tx_dt,
                status="completed",
                gross_amount=amount,
                discount_amount=0.0,
                net_amount=amount,
                channel="Import",
                region=cust.region or "North America",
                is_synthetic=False,
            )
            db.add(ord_obj)
            db.flush()
            db.add(
                Transaction(
                    organization_id=org_id,
                    order_id=ord_obj.id,
                    customer_id=cust.id,
                    transaction_date=tx_dt,
                    amount=amount,
                    payment_method=_tval("payment_method") or "Credit Card",
                    status=_tval("status") or "succeeded",
                    reference_code=ref,
                    is_synthetic=False,
                )
            )
            cust.total_purchases += 1
            cust.total_revenue = round(cust.total_revenue + amount, 2)
            if cust.last_purchase_date is None or tx_dt > cust.last_purchase_date.replace(tzinfo=timezone.utc):
                cust.last_purchase_date = tx_dt
            success += 1
        db.commit()

    failed = len(errors)
    job_status = "completed" if failed == 0 else ("partial" if success > 0 else "failed")
    job = ImportJob(
        organization_id=org_id,
        uploaded_by_id=user_id,
        filename=filename,
        import_type=import_type,
        total_records=total,
        successful_records=success,
        failed_records=failed,
        status=job_status,
        error_report_json=json.dumps(errors),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    return {
        "import_id": job.id,
        "filename": filename,
        "import_type": import_type,
        "total_records": total,
        "successful_records": success,
        "failed_records": failed,
        "status": job_status,
        "errors": errors,
    }
