from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category

DEFAULT_CATEGORIES = [
    "Electronics", "Documents & ID Cards", "Bags", "Wallets & Purses", "Keys",
    "Clothing", "Jewellery & Accessories", "Books & Stationery", "Other",
]


def seed_categories(db: Session) -> None:
    existing = set(db.scalars(select(Category.name)))
    for name in DEFAULT_CATEGORIES:
        if name not in existing:
            db.add(Category(name=name))
    db.commit()
