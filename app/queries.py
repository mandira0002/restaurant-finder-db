"""All database reads live here, so routes stay thin and queries are easy to test.

Each function takes a SQLAlchemy session and returns plain values or models.
"""

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from .models import Cuisine, Locality, Restaurant, restaurant_cuisines, restaurant_highlights
from .validation import SearchParams


def _apply_filters(stmt: Select, params: SearchParams) -> Select:
    """Adds the WHERE conditions shared by search and recommendations."""
    stmt = stmt.where(Restaurant.average_cost_for_one >= params.min_per_person)
    if params.max_per_person is not None:
        stmt = stmt.where(Restaurant.average_cost_for_one <= params.max_per_person)
    if params.locality:
        stmt = stmt.join(Locality, Locality.id == Restaurant.locality_id).where(Locality.name == params.locality)
    if params.cuisine:
        # EXISTS rather than a JOIN: a restaurant with several matching rows
        # would otherwise appear more than once.
        has_cuisine = (
            select(1)
            .select_from(restaurant_cuisines.join(Cuisine))
            .where(restaurant_cuisines.c.restaurant_id == Restaurant.id, Cuisine.name == params.cuisine)
            .exists()
        )
        stmt = stmt.where(has_cuisine)
    return stmt


def search_restaurants(session: Session, params: SearchParams) -> list[Restaurant]:
    """Restaurants matching the filters, most popular first.

    Budgets are for the whole group, so they are divided by the number of
    people and compared with each restaurant's average cost for one.
    """
    stmt = _apply_filters(select(Restaurant), params)
    stmt = stmt.order_by(Restaurant.popularity_score.desc(), Restaurant.id).limit(params.limit)
    return list(session.scalars(stmt))


def similar_restaurants(
    session: Session, restaurant_id: int, params: SearchParams | None = None, limit: int = 10
) -> list[tuple[Restaurant, float]]:
    """Restaurants whose highlights are most like this one's, by cosine similarity.

    Each restaurant is treated as a yes/no vector over all 74 highlights.
    For yes/no vectors, cosine similarity simplifies to:

        shared highlights / sqrt(highlights of A * highlights of B)

    so it can be computed with COUNTs in SQL, without loading data into Python.
    """
    rh = restaurant_highlights
    target = select(rh.c.highlight_id).where(rh.c.restaurant_id == restaurant_id).cte("target")
    target_size = select(func.count()).select_from(target).scalar_subquery()
    sizes = (
        select(rh.c.restaurant_id, func.count().label("n"))
        .group_by(rh.c.restaurant_id)
        .cte("sizes")
    )
    shared = func.count()
    similarity = (shared / func.sqrt(sizes.c.n * target_size)).label("similarity")

    scores = (
        select(rh.c.restaurant_id, similarity)
        .join(target, target.c.highlight_id == rh.c.highlight_id)
        .join(sizes, sizes.c.restaurant_id == rh.c.restaurant_id)
        .where(rh.c.restaurant_id != restaurant_id)
        .group_by(rh.c.restaurant_id, sizes.c.n)
        .subquery("scores")
    )

    stmt = select(Restaurant, scores.c.similarity).join(scores, scores.c.restaurant_id == Restaurant.id)
    if params is not None:
        stmt = _apply_filters(stmt, params)
    stmt = stmt.order_by(
        scores.c.similarity.desc(), Restaurant.popularity_score.desc(), Restaurant.id
    ).limit(limit)
    return [(r, round(float(s), 4)) for r, s in session.execute(stmt)]


def get_restaurant(session: Session, restaurant_id: int) -> Restaurant | None:
    return session.get(Restaurant, restaurant_id)


def list_localities(session: Session) -> list[tuple[str, int]]:
    """Locality names with how many restaurants each has, busiest first."""
    stmt = (
        select(Locality.name, func.count(Restaurant.id))
        .join(Restaurant, Restaurant.locality_id == Locality.id)
        .group_by(Locality.name)
        .order_by(func.count(Restaurant.id).desc(), Locality.name)
    )
    return [(name, count) for name, count in session.execute(stmt)]


def list_cuisines(session: Session) -> list[tuple[str, int]]:
    stmt = (
        select(Cuisine.name, func.count(restaurant_cuisines.c.restaurant_id))
        .join(restaurant_cuisines, restaurant_cuisines.c.cuisine_id == Cuisine.id)
        .group_by(Cuisine.name)
        .order_by(func.count(restaurant_cuisines.c.restaurant_id).desc(), Cuisine.name)
    )
    return [(name, count) for name, count in session.execute(stmt)]
