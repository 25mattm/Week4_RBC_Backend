# Part2.py
# Updated POST /transfers endpoint with full transaction management.
# All steps execute atomically — if any step fails, everything is rolled back.

from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from decimal import Decimal
from models import Account, Transfer, LedgerEntry
from schemas import TransferCreate, TransferOut


def create_transfer_with_transaction(payload: TransferCreate, db: Session) -> Transfer:
    try:
        db.begin()

        # 1. Validate both accounts exist — use with_for_update() to lock rows
        # and prevent concurrent reads from seeing stale balances
        from_acc = (
            db.query(Account)
            .filter(Account.id == payload.from_account_id)
            .with_for_update()
            .first()
        )
        if not from_acc:
            raise HTTPException(
                status_code=404,
                detail=f"Source account {payload.from_account_id} not found"
            )

        to_acc = (
            db.query(Account)
            .filter(Account.id == payload.to_account_id)
            .with_for_update()
            .first()
        )
        if not to_acc:
            raise HTTPException(
                status_code=404,
                detail=f"Destination account {payload.to_account_id} not found"
            )

        # 2. Validate both accounts are active
        if from_acc.status != "active":
            raise HTTPException(status_code=400, detail="Source account is frozen")
        if to_acc.status != "active":
            raise HTTPException(status_code=400, detail="Destination account is frozen")

        # 3. Validate amount is positive
        if payload.amount <= 0:
            raise HTTPException(
                status_code=400,
                detail="Transfer amount must be greater than 0"
            )

        # 4. Check sufficient balance
        if from_acc.balance < payload.amount:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient balance. Available: {from_acc.balance}"
            )

        # 5. Subtract from sender
        from_acc.balance = Decimal(str(from_acc.balance)) - payload.amount

        # 6. Add to receiver
        to_acc.balance = Decimal(str(to_acc.balance)) + payload.amount

        # 7. Create transfer record
        transfer = Transfer(
            from_account_id=payload.from_account_id,
            to_account_id=payload.to_account_id,
            amount=payload.amount,
            status="completed",
        )
        db.add(transfer)
        db.flush()  # get transfer.id

        # 8. Insert ledger entries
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

        # 9. Commit — all steps succeed together
        db.commit()
        db.refresh(transfer)
        return transfer

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        # Any unexpected database error triggers a full rollback
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Transfer failed: {str(e)}")
