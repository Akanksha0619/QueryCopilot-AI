#!/bin/sh
# Runs once, on an empty database volume. Creates empty demo tables and a role that can see
# their metadata but cannot read rows (USAGE on the schema, no SELECT grants).
set -eu
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v reader_password="$METADATA_PASSWORD" <<'SQL'
CREATE SCHEMA demo;
CREATE TABLE demo.departments (id integer PRIMARY KEY, name text NOT NULL);
CREATE TABLE demo.employees (
    id integer PRIMARY KEY,
    full_name text NOT NULL,
    salary numeric(12,2) NOT NULL,
    hired_on date,
    department_id integer REFERENCES demo.departments (id)
);
CREATE ROLE metadata_reader LOGIN PASSWORD :'reader_password';
GRANT USAGE ON SCHEMA demo TO metadata_reader;
SQL
