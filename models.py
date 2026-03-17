from sqlalchemy import (
    BigInteger, Column, String, DECIMAL, Enum, TIMESTAMP,
    ForeignKey, func
)
from sqlalchemy.orm import relationship, DeclarativeBase


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    full_name = Column(String(140), nullable=False)
    email = Column(String(180), nullable=False, unique=True)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())

    accounts = relationship("Account", back_populates="customer")


class Account(Base):
    __tablename__ = "accounts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    customer_id = Column(BigInteger, ForeignKey("customers.id"), nullable=False)
    account_type = Column(Enum("checking", "savings"), nullable=False)
    balance = Column(DECIMAL(14, 2), nullable=False, default=0.00)
    status = Column(Enum("active", "frozen"), nullable=False, default="active")
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())

    customer = relationship("Customer", back_populates="accounts")
    ledger_entries = relationship("LedgerEntry", back_populates="account")
    transfers_out = relationship("Transfer", foreign_keys="Transfer.from_account_id", back_populates="from_account")
    transfers_in = relationship("Transfer", foreign_keys="Transfer.to_account_id", back_populates="to_account")


class Transfer(Base):
    __tablename__ = "transfers"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    from_account_id = Column(BigInteger, ForeignKey("accounts.id"), nullable=False)
    to_account_id = Column(BigInteger, ForeignKey("accounts.id"), nullable=False)
    amount = Column(DECIMAL(14, 2), nullable=False)
    status = Column(Enum("created", "completed", "failed"), nullable=False, default="created")
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())

    from_account = relationship("Account", foreign_keys=[from_account_id], back_populates="transfers_out")
    to_account = relationship("Account", foreign_keys=[to_account_id], back_populates="transfers_in")
    ledger_entries = relationship("LedgerEntry", back_populates="transfer")


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    account_id = Column(BigInteger, ForeignKey("accounts.id"), nullable=False)
    transfer_id = Column(BigInteger, ForeignKey("transfers.id"), nullable=True)
    entry_type = Column(Enum("credit", "debit"), nullable=False)
    amount = Column(DECIMAL(14, 2), nullable=False)
    description = Column(String(255), nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())

    account = relationship("Account", back_populates="ledger_entries")
    transfer = relationship("Transfer", back_populates="ledger_entries")
