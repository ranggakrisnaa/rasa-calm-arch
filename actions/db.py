import os
from datetime import datetime
from typing import List

from dotenv import load_dotenv
from pydantic import BaseModel
from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship

load_dotenv()

_host = os.getenv("PGVECTOR_HOST", "localhost")
_port = os.getenv("PGVECTOR_PORT", "5434")
_db = os.getenv("PGVECTOR_DB", "rasa")
_user = os.getenv("PGVECTOR_USER", "postgres")
_pass = os.getenv("PGVECTOR_PASSWORD", "postgres")

DATABASE_URL = f"postgresql+psycopg2://{_user}:{_pass}@{_host}:{_port}/{_db}"
engine = create_engine(DATABASE_URL, pool_pre_ping=True)


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    handle = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    account = relationship("AccountRow", back_populates="user", uselist=False)
    contacts = relationship("ContactRow", back_populates="user")
    cards = relationship("CardRow", back_populates="user")
    transactions = relationship("TransactionRow", back_populates="user")


class AccountRow(Base):
    __tablename__ = "accounts"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    handle = Column(String(100), nullable=False)
    funds = Column(Numeric(15, 2), nullable=False, default=0)
    daily_limit = Column(Numeric(15, 2), nullable=False, default=1000)
    monthly_limit = Column(Numeric(15, 2), nullable=False, default=100000)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("UserRow", back_populates="account")


class ContactRow(Base):
    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("user_id", "handle", name="uq_contact_user_handle"),)
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False)
    handle = Column(String(100), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("UserRow", back_populates="contacts")


class CardRow(Base):
    __tablename__ = "cards"
    __table_args__ = (UniqueConstraint("user_id", "number", name="uq_card_user_number"),)
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False)
    handle = Column(String(100), nullable=False)
    number = Column(String(20), nullable=False)
    expiration_date = Column(String(20), nullable=False)
    cvv = Column(String(10), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("UserRow", back_populates="cards")


class TransactionRow(Base):
    __tablename__ = "transactions"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    datetime = Column(DateTime, nullable=False)
    recipient = Column(String(100), nullable=False)
    sender = Column(String(100), nullable=False)
    amount = Column(Numeric(15, 2), nullable=False)
    description = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("UserRow", back_populates="transactions")


class MyAccount(BaseModel):
    account: str
    funds: float
    daily_limit: float
    monthly_limit: float


class Transaction(BaseModel):
    datetime: str
    recipient: str
    sender: str
    amount: str
    description: str

    def stringify(self) -> str:
        parsed = datetime.fromisoformat(self.datetime)
        return (
            f"- {self.amount} from {self.sender} to "
            f"{self.recipient}: {self.description} ({parsed.strftime('%Y-%m-%d %H:%M:%S')})"
        )


class Contact(BaseModel):
    name: str
    handle: str


class Card(BaseModel):
    name: str
    number: str
    expiration_date: str
    cvv: str
    handle: str
    status: str


def _get_or_create_user(session: Session, session_id: str) -> UserRow:
    user = session.query(UserRow).filter_by(handle=session_id).first()
    if not user:
        user = UserRow(handle=session_id)
        session.add(user)
        session.flush()

        session.add(
            AccountRow(
                user_id=user.id,
                handle=session_id,
                funds=4200.0,
                daily_limit=1000.0,
                monthly_limit=100000.0,
            )
        )
        session.add_all(
            [
                ContactRow(user_id=user.id, name="Joe", handle="@JoeMyers"),
                ContactRow(user_id=user.id, name="Mary", handle="@MaryLu"),
            ]
        )
        session.add_all(
            [
                CardRow(
                    user_id=user.id,
                    name="Mastercard",
                    handle="@Mastercard",
                    number="5678901234567890",
                    expiration_date="2025-12-31",
                    cvv="123",
                    status="active",
                ),
                CardRow(
                    user_id=user.id,
                    name="Visa",
                    handle="@Visa",
                    number="4567890123456789",
                    expiration_date="2025-12-31",
                    cvv="123",
                    status="active",
                ),
            ]
        )
        seed_transactions = [
            ("2023-06-20T19:15:45", "Anna",  "self",  120.0, "tiket konser"),
            ("2023-06-18T08:22:10", "self",   "Tom",    25.0, "belanja bulanan"),
            ("2023-06-13T14:35:00", "Paul",   "self",   45.0, "malam film"),
            ("2023-05-28T13:09:50", "Mary",   "self",   35.0, "hadiah ulang tahun"),
            ("2023-05-22T15:15:15", "Joe",    "self",   22.0, "piknik"),
            ("2023-04-19T16:37:05", "Joe",    "self",  250.0, "deposit apartemen"),
            ("2023-04-10T20:44:12", "Ben",    "self",   13.0, "camilan bioskop"),
        ]
        for dt, recipient, sender, amount, desc in seed_transactions:
            session.add(TransactionRow(
                user_id=user.id,
                datetime=datetime.fromisoformat(dt),
                recipient=recipient,
                sender=sender,
                amount=amount,
                description=desc,
            ))
        session.commit()
    return user


def get_account(session_id: str) -> MyAccount:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        a = user.account
        return MyAccount(
            account=a.handle,
            funds=float(a.funds),
            daily_limit=float(a.daily_limit),
            monthly_limit=float(a.monthly_limit),
        )


def write_account(session_id: str, account: MyAccount) -> None:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        user.account.funds = account.funds
        s.commit()


def get_contacts(session_id: str) -> List[Contact]:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        return [Contact(name=c.name, handle=c.handle) for c in user.contacts]


def add_contact(session_id: str, contact: Contact) -> None:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        s.add(ContactRow(user_id=user.id, name=contact.name, handle=contact.handle))
        s.commit()


def write_contacts(session_id: str, contacts: List[Contact]) -> None:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        s.query(ContactRow).filter_by(user_id=user.id).delete()
        for c in contacts:
            s.add(ContactRow(user_id=user.id, name=c.name, handle=c.handle))
        s.commit()


def get_cards(session_id: str) -> List[Card]:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        return [
            Card(
                name=c.name,
                number=c.number,
                expiration_date=c.expiration_date,
                cvv=c.cvv,
                handle=c.handle,
                status=c.status,
            )
            for c in user.cards
        ]


def get_transactions(session_id: str) -> List[Transaction]:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        return [
            Transaction(
                datetime=t.datetime.isoformat(),
                recipient=t.recipient,
                sender=t.sender,
                amount=str(t.amount),
                description=t.description or "",
            )
            for t in user.transactions
        ]


def add_transaction(session_id: str, transaction: Transaction) -> None:
    with Session(engine) as s:
        user = _get_or_create_user(s, session_id)
        s.add(
            TransactionRow(
                user_id=user.id,
                datetime=datetime.fromisoformat(transaction.datetime),
                recipient=transaction.recipient,
                sender=transaction.sender,
                amount=float(transaction.amount),
                description=transaction.description,
            )
        )
        s.commit()
