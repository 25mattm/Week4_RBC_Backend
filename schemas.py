from pydantic import BaseModel, EmailStr, condecimal
from typing import Optional, List
from datetime import datetime
from decimal import Decimal


# ── Customer ──────────────────────────────────────────────────
class CustomerOut(BaseModel):
    id: int
    full_name: str
    email: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Account ───────────────────────────────────────────────────
class AccountOut(BaseModel):
    id: int
    customer_id: int
    account_type: str
    balance: Decimal
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AccountWithCustomer(AccountOut):
    customer: CustomerOut


# ── Ledger ────────────────────────────────────────────────────
class LedgerEntryOut(BaseModel):
    id: int
    account_id: int
    transfer_id: Optional[int]
    entry_type: str
    amount: Decimal
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Transfer ──────────────────────────────────────────────────
class TransferCreate(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: Decimal

class TransferOut(BaseModel):
    id: int
    from_account_id: int
    to_account_id: int
    amount: Decimal
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TransferDetail(TransferOut):
    from_account: AccountOut
    to_account: AccountOut
    ledger_entries: List[LedgerEntryOut]


# ── Pagination ────────────────────────────────────────────────
class PagedAccountsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    data: List[AccountOut]


class CursorAccountsResponse(BaseModel):
    data: List[AccountOut]
    next_cursor: Optional[str]


# ── Analytics ─────────────────────────────────────────────────
class HighActivityCustomer(BaseModel):
    customer_id: int
    full_name: str
    transaction_count: int
