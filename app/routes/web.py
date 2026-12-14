"""HTML pages: the original UI, now backed by the database."""

from flask import Blueprint, abort, render_template, request

from .. import queries
from ..db import Session
from ..validation import ValidationError, parse_search

web = Blueprint("web", __name__)


def _form_options() -> dict:
    return {
        "cuisines": [name for name, _ in queries.list_cuisines(Session)],
        "localities": sorted(name for name, _ in queries.list_localities(Session)),
    }


@web.route("/")
@web.route("/home")
def home():
    return render_template("home.html", **_form_options())


@web.route("/search", methods=["GET", "POST"])
def search():
    raw = request.form if request.method == "POST" else request.args
    try:
        params = parse_search(raw)
    except ValidationError as err:
        return render_template(
            "search.html", title="Search", restaurants=[], errors=err.errors, form=raw, **_form_options()
        ), 400
    results = queries.search_restaurants(Session, params)
    return render_template(
        "search.html", title="Search", restaurants=results, form=raw, **_form_options()
    )


@web.route("/restaurants/<int:restaurant_id>/similar")
def similar(restaurant_id: int):
    restaurant = queries.get_restaurant(Session, restaurant_id)
    if restaurant is None:
        abort(404)
    pairs = queries.similar_restaurants(Session, restaurant_id, limit=10)
    return render_template(
        "search.html",
        title=f"Similar to {restaurant.name}",
        heading=f"Places like {restaurant.name}",
        restaurants=[r for r, _ in pairs],
        form={},
        **_form_options(),
    )
