-- GeoMarket AI PostGIS schema. Apply with:
--   psql "$DATABASE_URL" -f database/schema.sql
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS pois (
    poi_id          TEXT PRIMARY KEY,
    name            TEXT NOT NULL DEFAULT '',
    brand           TEXT NOT NULL DEFAULT '',
    category        TEXT NOT NULL,
    geom            GEOMETRY(Point, 4326) NOT NULL,
    source          TEXT NOT NULL,
    license         TEXT NOT NULL,
    collected_at    DATE NOT NULL,
    geo_accuracy_m  REAL
);
CREATE INDEX IF NOT EXISTS pois_geom_gix ON pois USING GIST (geom);
CREATE INDEX IF NOT EXISTS pois_category_ix ON pois (category);

CREATE TABLE IF NOT EXISTS reviews (
    review_id         TEXT PRIMARY KEY,
    business_id       TEXT REFERENCES pois (poi_id) ON DELETE CASCADE,
    review_text       TEXT NOT NULL,
    sentiment         REAL,                 -- model score in [-1, 1]
    sentiment_label   TEXT,
    topic_label       TEXT,
    source            TEXT NOT NULL,
    collection_date   DATE
);
CREATE INDEX IF NOT EXISTS reviews_business_ix ON reviews (business_id);

CREATE TABLE IF NOT EXISTS grid_cells (
    grid_id               TEXT PRIMARY KEY,
    geom                  GEOMETRY(Polygon, 4326) NOT NULL,
    population_density    REAL,
    restaurant_count      INTEGER,
    competitor_count      INTEGER,
    competitor_density    REAL,
    commercial_density    REAL,
    road_density          REAL,
    residential_density   REAL,
    education_count       INTEGER,
    customer_sentiment    REAL,
    infrastructure_growth REAL,
    location_attractiveness REAL,
    tier                  TEXT,
    underserved           BOOLEAN,
    model_run_id          BIGINT
);
CREATE INDEX IF NOT EXISTS grid_cells_geom_gix ON grid_cells USING GIST (geom);

CREATE TABLE IF NOT EXISTS model_runs (
    run_id       BIGSERIAL PRIMARY KEY,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_source  TEXT NOT NULL,           -- synthetic | osm | ...
    model_name   TEXT NOT NULL,
    params       JSONB,
    metrics      JSONB
);
