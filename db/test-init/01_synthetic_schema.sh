#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v reader="$SQL_TEST_USER" -v reader_password="$SQL_TEST_PASSWORD" <<'SQL'
CREATE ROLE :"reader" LOGIN PASSWORD :'reader_password';
CREATE SCHEMA demo;
CREATE TABLE demo.departments (id integer PRIMARY KEY, name text NOT NULL);
CREATE TABLE demo.employees (id integer PRIMARY KEY, full_name text NOT NULL, salary numeric(10,2) NOT NULL, hired_on date NOT NULL, department_id integer REFERENCES demo.departments);
CREATE TABLE demo.salaries (employee_id integer REFERENCES demo.employees, salary numeric(10,2) NOT NULL, effective_date date NOT NULL, PRIMARY KEY (employee_id, effective_date));
CREATE TABLE demo.projects (id integer PRIMARY KEY, name text NOT NULL, budget numeric(12,2) NOT NULL);
CREATE TABLE demo.employee_projects (employee_id integer REFERENCES demo.employees, project_id integer REFERENCES demo.projects (id), PRIMARY KEY (employee_id, project_id));
INSERT INTO demo.departments VALUES (1, 'Research'), (2, 'Operations'), (3, 'Design');
INSERT INTO demo.employees VALUES (101, 'Avery Chen', 82000, '2021-04-12', 1), (102, 'Morgan Patel', 76000, '2020-09-03', 2), (103, 'Riley Kim', 79500, '2022-01-24', 1), (104, 'Jordan Diaz', 88000, '2019-07-15', 3);
INSERT INTO demo.salaries VALUES (101, 82000, '2025-01-01'), (102, 76000, '2025-01-01'), (103, 79500, '2025-01-01'), (104, 88000, '2025-01-01');
INSERT INTO demo.projects VALUES (10, 'Atlas', 125000), (11, 'Cedar', 84000);
INSERT INTO demo.employee_projects VALUES (101, 10), (103, 10), (102, 11), (104, 11);
GRANT CONNECT ON DATABASE codeagent_test TO :"reader";
GRANT USAGE ON SCHEMA demo TO :"reader";
GRANT SELECT ON ALL TABLES IN SCHEMA demo TO :"reader";
ALTER DEFAULT PRIVILEGES IN SCHEMA demo GRANT SELECT ON TABLES TO :"reader";
ALTER ROLE :"reader" SET default_transaction_read_only = on;
ALTER ROLE :"reader" SET statement_timeout = '3s';
ALTER ROLE :"reader" SET search_path = demo, public;
SQL
