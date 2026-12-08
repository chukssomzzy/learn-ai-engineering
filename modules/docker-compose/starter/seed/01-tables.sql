-- Task 5 uses this folder. Postgres runs the .sql files in it, in name order,
-- the first time it starts with an empty database.
-- This file makes the same books table the app makes, so the next file has a table to fill.
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    year INTEGER
);
