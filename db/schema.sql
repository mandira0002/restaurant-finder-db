-- Normalized schema for the restaurant recommender.
-- The original app kept everything in one flat CSV, with cuisines and
-- highlights packed into text columns. Here each repeated value gets its own
-- table, and many-to-many relationships use join tables.

CREATE TABLE IF NOT EXISTS localities (
    id    SERIAL PRIMARY KEY,
    name  TEXT NOT NULL,
    city  TEXT NOT NULL,
    UNIQUE (name, city)
);

CREATE TABLE IF NOT EXISTS restaurants (
    id                   INTEGER PRIMARY KEY,          -- Zomato's res_id, kept so rows stay traceable to the source
    name                 TEXT    NOT NULL,
    url                  TEXT,
    address              TEXT,
    locality_id          INTEGER NOT NULL REFERENCES localities(id),
    timings              TEXT,
    average_cost_for_one INTEGER NOT NULL CHECK (average_cost_for_one >= 0),
    aggregate_rating     NUMERIC(2,1) CHECK (aggregate_rating BETWEEN 0 AND 5),
    votes                INTEGER NOT NULL DEFAULT 0 CHECK (votes >= 0),
    popularity_score     NUMERIC(6,4)                  -- the "scope" column: rating weighted by number of votes
);

CREATE TABLE IF NOT EXISTS cuisines (
    id    SERIAL PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS restaurant_cuisines (
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    cuisine_id    INTEGER NOT NULL REFERENCES cuisines(id)    ON DELETE CASCADE,
    PRIMARY KEY (restaurant_id, cuisine_id)
);

CREATE TABLE IF NOT EXISTS highlights (
    id    SERIAL PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS restaurant_highlights (
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    highlight_id  INTEGER NOT NULL REFERENCES highlights(id)  ON DELETE CASCADE,
    PRIMARY KEY (restaurant_id, highlight_id)
);

-- Indexes for the searches the app runs: filter by locality and budget,
-- find restaurants by cuisine, and sort by popularity.
-- One composite index covers "in this locality AND within this budget".
CREATE INDEX IF NOT EXISTS idx_restaurants_locality_cost ON restaurants (locality_id, average_cost_for_one);
CREATE INDEX IF NOT EXISTS idx_restaurants_popularity  ON restaurants (popularity_score DESC);
CREATE INDEX IF NOT EXISTS idx_restaurant_cuisines_cui ON restaurant_cuisines (cuisine_id);
CREATE INDEX IF NOT EXISTS idx_restaurant_highlights_h ON restaurant_highlights (highlight_id);
