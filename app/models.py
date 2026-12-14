"""ORM models: Python classes that map to the tables in db/schema.sql.

The schema itself is created by schema.sql, not by these classes, so there is
one source of truth for table definitions.
"""

from decimal import Decimal

from sqlalchemy import Column, ForeignKey, Integer, Numeric, Table, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# Join tables have no columns of their own besides the two keys, so they are
# plain Table objects rather than classes.
restaurant_cuisines = Table(
    "restaurant_cuisines",
    Base.metadata,
    Column("restaurant_id", ForeignKey("restaurants.id"), primary_key=True),
    Column("cuisine_id", ForeignKey("cuisines.id"), primary_key=True),
)

restaurant_highlights = Table(
    "restaurant_highlights",
    Base.metadata,
    Column("restaurant_id", ForeignKey("restaurants.id"), primary_key=True),
    Column("highlight_id", ForeignKey("highlights.id"), primary_key=True),
)


class Locality(Base):
    __tablename__ = "localities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(Text)

    restaurants: Mapped[list["Restaurant"]] = relationship(back_populates="locality")


class Cuisine(Base):
    __tablename__ = "cuisines"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)


class Highlight(Base):
    __tablename__ = "highlights"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"))
    timings: Mapped[str | None] = mapped_column(Text)
    average_cost_for_one: Mapped[int]
    aggregate_rating: Mapped[Decimal | None] = mapped_column(Numeric(2, 1))
    votes: Mapped[int]
    popularity_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 4))

    # lazy="selectin" loads these for a whole page of results in one extra
    # query each, instead of one query per restaurant (the "N+1" problem).
    locality: Mapped[Locality] = relationship(back_populates="restaurants", lazy="selectin")
    cuisines: Mapped[list[Cuisine]] = relationship(
        secondary=restaurant_cuisines, lazy="selectin", order_by=Cuisine.name
    )
    # Highlights are only shown on the detail endpoint, so they load on
    # first access instead of with every search result.
    highlights: Mapped[list[Highlight]] = relationship(
        secondary=restaurant_highlights, order_by=Highlight.name
    )

    def to_dict(self, detail: bool = False) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "locality": self.locality.name,
            "cuisines": [c.name for c in self.cuisines],
            "average_cost_for_one": self.average_cost_for_one,
            "aggregate_rating": float(self.aggregate_rating) if self.aggregate_rating is not None else None,
            "votes": self.votes,
            "address": self.address,
            "timings": self.timings,
            "url": self.url,
        }
        if detail:
            data["highlights"] = [h.name for h in self.highlights]
            data["popularity_score"] = float(self.popularity_score) if self.popularity_score is not None else None
        return data
