from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text, func, desc
from typing import Optional, List
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import base64

from database import get_db
from models import Account, Customer, Transfer, LedgerEntry
from schemas import (
    AccountOut, AccountWithCustomer, PagedAccountsResponse,
    CursorAccountsResponse, TransferCreate, TransferOut,
    TransferDetail, LedgerEntryOut, HighActivityCustomer,
)

app = FastAPI(
    title="RBC Mini Banking Backend",
    description="Week 3 – Track B: Banking and Account Platform",
    version="1.0.0",
)


# ══════════════════════════════════════════════════════════════
# PART 1 – Account APIs
# ══════════════════════════════════════════════════════════════

@app.get("/accounts", response_model=List[AccountOut], tags=["Accounts"])
def get_accounts(
    account_type: Optional[str] = Query(None, description="checking or savings"),
    status: Optional[str] = Query(None, description="active or frozen"),
    db: Session = Depends(get_db),
):
    """Return accounts filtered by account_type and/or status."""
    query = db.query(Account)
    if account_type:
        query = query.filter(Account.account_type == account_type)
    if status:
        query = query.filter(Account.status == status)
    return query.all()


@app.get("/accounts/paged", response_model=PagedAccountsResponse, tags=["Accounts"])
def get_accounts_paged(
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Offset-based pagination over all accounts."""
    total = db.query(func.count(Account.id)).scalar()
    accounts = (
        db.query(Account)
        .order_by(Account.created_at, Account.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {"total": total, "limit": limit, "offset": offset, "data": accounts}


@app.get("/accounts/cursor", response_model=CursorAccountsResponse, tags=["Accounts"])
def get_accounts_cursor(
    limit: int = Query(10, ge=1, le=100),
    cursor: Optional[str] = Query(None, description="Opaque cursor from previous response"),
    db: Session = Depends(get_db),
):
    """
    Cursor-based pagination using (created_at, id) as the stable sort key.
    The cursor is a base64-encoded 'ISO_TIMESTAMP|ID' string.
    """
    query = db.query(Account)

    if cursor:
        try:
            decoded = base64.b64decode(cursor).decode()
            ts_str, id_str = decoded.split("|")
            cursor_ts = datetime.fromisoformat(ts_str)
            cursor_id = int(id_str)
            query = query.filter(
                (Account.created_at > cursor_ts)
                | ((Account.created_at == cursor_ts) & (Account.id > cursor_id))
            )
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid cursor value")

    accounts = (
        query.order_by(Account.created_at, Account.id).limit(limit).all()
    )

    next_cursor = None
    if len(accounts) == limit:
        last = accounts[-1]
        raw = f"{last.created_at.isoformat()}|{last.id}"
        next_cursor = base64.b64encode(raw.encode()).decode()

    return {"data": accounts, "next_cursor": next_cursor}


# ══════════════════════════════════════════════════════════════
# PART 2 – Transfer API
# ══════════════════════════════════════════════════════════════

@app.post("/transfers", response_model=TransferOut, status_code=201, tags=["Transfers"])
def create_transfer(payload: TransferCreate, db: Session = Depends(get_db)):
    """
    Transfer funds between two accounts.
    Validates existence, active status, positive amount, and sufficient balance.
    Creates a transfer record and paired ledger entries.
    NOTE: No explicit transaction management yet (Week 4).
    """
    # 1. Validate both accounts exist
    from_acc = db.query(Account).filter(Account.id == payload.from_account_id).first()
    if not from_acc:
        raise HTTPException(status_code=404, detail=f"Source account {payload.from_account_id} not found")

    to_acc = db.query(Account).filter(Account.id == payload.to_account_id).first()
    if not to_acc:
        raise HTTPException(status_code=404, detail=f"Destination account {payload.to_account_id} not found")

    # 2. Both accounts must be active
    if from_acc.status != "active":
        raise HTTPException(status_code=400, detail="Source account is frozen")
    if to_acc.status != "active":
        raise HTTPException(status_code=400, detail="Destination account is frozen")

    # 3. Amount must be positive
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Transfer amount must be greater than 0")

    # 4. Sufficient balance check
    if from_acc.balance < payload.amount:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance. Available: {from_acc.balance}, Requested: {payload.amount}",
        )

    # 5 & 6. Update balances
    from_acc.balance = Decimal(str(from_acc.balance)) - payload.amount
    to_acc.balance = Decimal(str(to_acc.balance)) + payload.amount

    # 7. Create transfer record
    transfer = Transfer(
        from_account_id=payload.from_account_id,
        to_account_id=payload.to_account_id,
        amount=payload.amount,
        status="completed",
    )
    db.add(transfer)
    db.flush()  # get transfer.id before creating ledger entries

    # 8. Create ledger entries (debit sender, credit receiver)
    debit = LedgerEntry(
        account_id=payload.from_account_id,
        transfer_id=transfer.id,
        entry_type="debit",
        amount=payload.amount,
        description=f"Transfer to account#{payload.to_account_id}",
    )
    credit = LedgerEntry(
        account_id=payload.to_account_id,
        transfer_id=transfer.id,
        entry_type="credit",
        amount=payload.amount,
        description=f"Transfer from account#{payload.from_account_id}",
    )
    db.add(debit)
    db.add(credit)
    db.commit()
    db.refresh(transfer)
    return transfer


@app.get("/transfers/{transfer_id}", response_model=TransferDetail, tags=["Transfers"])
def get_transfer(transfer_id: int, db: Session = Depends(get_db)):
    """Return full transfer details including both accounts and ledger entries."""
    transfer = db.query(Transfer).filter(Transfer.id == transfer_id).first()
    if not transfer:
        raise HTTPException(status_code=404, detail="Transfer not found")
    return transfer


@app.get("/accounts/{account_id}/ledger", response_model=List[LedgerEntryOut], tags=["Accounts"])
def get_account_ledger(
    account_id: int,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    Return the transaction history (ledger entries) for a specific account,
    ordered by most recent first, with offset pagination.
    """
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    entries = (
        db.query(LedgerEntry)
        .filter(LedgerEntry.account_id == account_id)
        .order_by(desc(LedgerEntry.created_at))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return entries


# ══════════════════════════════════════════════════════════════
# PART 3 – Analytics: High-Activity Customers
# ══════════════════════════════════════════════════════════════

@app.get(
    "/analytics/high-activity-customers/orm",
    response_model=List[HighActivityCustomer],
    tags=["Analytics"],
)
def high_activity_customers_orm(db: Session = Depends(get_db)):
    """
    ORM version: top 5 customers by ledger entry count in the last 30 days.
    Uses SQLAlchemy aggregation with join and GROUP BY.
    """
    since = datetime.now(timezone.utc) - timedelta(days=30)

    results = (
        db.query(
            Customer.id.label("customer_id"),
            Customer.full_name,
            func.count(LedgerEntry.id).label("transaction_count"),
        )
        .join(Account, Account.customer_id == Customer.id)
        .join(LedgerEntry, LedgerEntry.account_id == Account.id)
        .filter(LedgerEntry.created_at >= since)
        .group_by(Customer.id, Customer.full_name)
        .order_by(desc("transaction_count"))
        .limit(5)
        .all()
    )

    return [
        {"customer_id": r.customer_id, "full_name": r.full_name, "transaction_count": r.transaction_count}
        for r in results
    ]


@app.get(
    "/analytics/high-activity-customers/sql",
    response_model=List[HighActivityCustomer],
    tags=["Analytics"],
)
def high_activity_customers_sql(db: Session = Depends(get_db)):
    """
    Raw SQL version: top 5 customers by ledger entry count in the last 30 days.
    Uses a hand-written GROUP BY / COUNT query for full control.
    """
    raw = text("""
        SELECT
            c.id            AS customer_id,
            c.full_name     AS full_name,
            COUNT(le.id)    AS transaction_count
        FROM customers c
        JOIN accounts     a  ON a.customer_id = c.id
        JOIN ledger_entries le ON le.account_id = a.id
        WHERE le.created_at >= NOW() - INTERVAL 30 DAY
        GROUP BY c.id, c.full_name
        ORDER BY transaction_count DESC
        LIMIT 5
    """)
    rows = db.execute(raw).fetchall()
    return [
        {"customer_id": r.customer_id, "full_name": r.full_name, "transaction_count": r.transaction_count}
        for r in rows
    ]
