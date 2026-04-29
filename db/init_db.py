import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from sqlalchemy.orm import Session

load_dotenv()
_host = os.getenv("PGVECTOR_HOST", "localhost")
_port = os.getenv("PGVECTOR_PORT", "5434")
_db = os.getenv("PGVECTOR_DB", "rasa")

from actions.db import (
    Base,
    AccountRow,
    CardRow,
    ContactRow,
    TransactionRow,
    UserRow,
    engine,
)


def init():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        user = UserRow(handle="@FlowMike")
        session.add(user)
        session.flush()

        session.add(
            AccountRow(
                user_id=user.id,
                handle="@FlowMike",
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

        transactions = [
            ("2023-06-20T19:15:45", "Anna", "self", 120.0, "concert tickets"),
            ("2023-06-18T08:22:10", "self", "Tom", 25.0, "grocery reimbursement"),
            ("2023-06-13T14:35:00", "Paul", "self", 45.0, "movie night, tickets"),
            ("2023-06-09T12:07:14", "Ben", "self", 15.0, "coffee meetup"),
            ("2023-06-05T21:40:00", "self", "Anna", 10.0, "shared taxi"),
            (
                "2023-05-28T13:09:50",
                "Mary",
                "self",
                35.0,
                "birthday present contribution",
            ),
            ("2023-05-25T18:38:29", "self", "Paul", 80.0, "utilities bill split"),
            ("2023-05-22T15:15:15", "Joe", "self", 22.0, "picnic groceries"),
            ("2023-05-21T17:55:01", "self", "Mary", 300.0, "rent contribution"),
            ("2023-05-19T14:23:58", "Anna", "self", 60.0, "dinner out"),
            ("2023-05-15T11:41:37", "self", "Ben", 18.0, "cafe lunch"),
            ("2023-05-03T10:18:45", "Paul", "self", 100.0, "shared Airbnb fee"),
            ("2023-04-29T21:16:10", "Mary", "self", 55.0, "concert drinks"),
            ("2023-04-23T13:00:00", "Anna", "self", 40.0, "tickets for art show"),
            ("2023-04-19T16:37:05", "Joe", "self", 250.0, "apartment deposit"),
            ("2023-04-14T09:55:33", "self", "Tom", 27.0, "fuel for roadtrip"),
            ("2023-04-10T20:44:12", "Ben", "self", 13.0, "movie snacks"),
            ("2023-03-28T08:30:30", "Mary", "self", 10.0, "flowers for mom"),
            ("2023-03-24T18:48:59", "self", "Paul", 35.0, "parking lot fee"),
            ("2023-03-16T15:10:09", "Anna", "self", 75.0, "festival entry"),
        ]
        for dt, recipient, sender, amount, desc in transactions:
            session.add(
                TransactionRow(
                    user_id=user.id,
                    datetime=datetime.fromisoformat(dt),
                    recipient=recipient,
                    sender=sender,
                    amount=amount,
                    description=desc,
                )
            )

        session.commit()
        print(f"Database initialized at PostgreSQL ({_host}:{_port}/{_db})")
        print(f"  Users: 1, Contacts: 2, Cards: 2, Transactions: {len(transactions)}")


if __name__ == "__main__":
    init()
