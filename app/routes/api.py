"""JSON API. Every response is JSON, including errors."""

from flask import Blueprint, jsonify, request
from sqlalchemy import text

from .. import queries
from ..db import Session
from ..validation import ValidationError, parse_limit, parse_search

api = Blueprint("api", __name__)


@api.errorhandler(ValidationError)
def bad_request(err: ValidationError):
    return jsonify(error="invalid input", details=err.errors), 400


@api.errorhandler(404)
def not_found(err):
    return jsonify(error="not found"), 404


@api.get("/health")
def health():
    Session.execute(text("SELECT 1"))
    return jsonify(status="ok")


@api.get("/restaurants")
def search():
    """GET /api/restaurants?people=2&max_budget=1000&cuisine=Chinese&locality=Gomti Nagar"""
    params = parse_search(request.args)
    results = queries.search_restaurants(Session, params)
    return jsonify(count=len(results), results=[r.to_dict() for r in results])


@api.get("/restaurants/<int:restaurant_id>")
def detail(restaurant_id: int):
    restaurant = queries.get_restaurant(Session, restaurant_id)
    if restaurant is None:
        return not_found(None)
    return jsonify(restaurant.to_dict(detail=True))


@api.get("/restaurants/<int:restaurant_id>/similar")
def similar(restaurant_id: int):
    """Restaurants with the most similar highlights. Accepts the same filters as search."""
    restaurant = queries.get_restaurant(Session, restaurant_id)
    if restaurant is None:
        return not_found(None)
    params = parse_search(request.args)
    limit = parse_limit(request.args)
    pairs = queries.similar_restaurants(Session, restaurant_id, params, limit)
    return jsonify(
        restaurant={"id": restaurant.id, "name": restaurant.name},
        count=len(pairs),
        results=[{**r.to_dict(), "similarity": score} for r, score in pairs],
    )


@api.get("/localities")
def localities():
    return jsonify([{"name": n, "restaurants": c} for n, c in queries.list_localities(Session)])


@api.get("/cuisines")
def cuisines():
    return jsonify([{"name": n, "restaurants": c} for n, c in queries.list_cuisines(Session)])
