#!/bin/sh
# Checks migration SQL, constraints and least privilege on a throwaway local PostgreSQL cluster.
# Usage (as a non-root user): sh scripts/verify_database.sh  (set PG_BIN if needed)
# It exercises the raw SQL only: not Alembic, SQLAlchemy or the LangGraph checkpointer.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PG_BIN=${PG_BIN:-/usr/lib/postgresql/16/bin}
WORK=$(mktemp -d)
trap '"$PG_BIN/pg_ctl" -D "$WORK/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$WORK"' EXIT
"$PG_BIN/initdb" -D "$WORK/data" -U app_user -A trust >/dev/null
"$PG_BIN/pg_ctl" -D "$WORK/data" -o "-k $WORK -c listen_addresses=''" -l "$WORK/log" -w start >/dev/null
export PGHOST="$WORK"
createdb -U app_user app_db
Q="psql -X -U app_user -d app_db -v ON_ERROR_STOP=1 -qtA"
FAILED=0
ok()   { if $Q -c "$2" >/dev/null 2>&1; then echo "PASS $1"; else echo "FAIL $1"; FAILED=1; fi; }
deny() { if $Q -c "$2" >/dev/null 2>&1; then echo "FAIL $1"; FAILED=1; else echo "PASS $1"; fi; }
eq()   { got=$($Q -c "$3"); if [ "$got" = "$2" ]; then echo "PASS $1"; else echo "FAIL $1 (got $got)"; FAILED=1; fi; }

$Q -f "$ROOT/backend/migrations/sql/0001_up.sql" && echo "PASS upgrade"
POSTGRES_USER=app_user POSTGRES_DB=app_db METADATA_PASSWORD="local'quote" sh "$ROOT/db/init/01_demo_schema.sh" >/dev/null && echo "PASS demo init"

C=00000000-0000-0000-0000-000000000001
ok   "insert conversation" "INSERT INTO conversations(id,thread_id,title) VALUES ('$C',gen_random_uuid(),'t')"
M="INSERT INTO messages(id,conversation_id,role,content,generated_code,validation_status) VALUES (gen_random_uuid(),'$C','assistant','x'"
ok   "approved code is storable" "$M,'SELECT 1','approved')"
deny "failed code is not storable" "$M,'SELECT 1','failed')"
deny "code with NULL status is not storable" "$M,'SELECT 1',NULL)"
deny "unknown role rejected" "INSERT INTO messages(id,conversation_id,role,content) VALUES (gen_random_uuid(),'$C','system','x')"
R="INSERT INTO chat_requests(idempotency_key,conversation_id,payload_hash,status) VALUES"
ok   "first active request" "$R ('key-aaaa','$C',repeat('a',64),'in_progress')"
deny "second active request blocked" "$R ('key-bbbb','$C',repeat('a',64),'in_progress')"
deny "duplicate key blocked" "$R ('key-aaaa','$C',repeat('a',64),'completed')"
ok   "completed request allowed alongside" "$R ('key-cccc','$C',repeat('a',64),'completed')"
ok   "audit row" "INSERT INTO audit_logs(conversation_id,event_type,policy_decision,request_id) VALUES ('$C','e','allow','r')"
ok   "delete conversation" "DELETE FROM conversations WHERE id='$C'"
eq   "messages and requests cascade" "0|0" "SELECT (SELECT count(*) FROM messages),(SELECT count(*) FROM chat_requests)"
eq   "audit retained and unlinked" "1" "SELECT count(*) FROM audit_logs WHERE conversation_id IS NULL"
eq   "no auth tables" "0" "SELECT count(*) FROM pg_tables WHERE tablename IN ('users','roles','user_roles')"
eq   "reader sees column metadata" "5" "SET ROLE metadata_reader; SELECT count(*) FROM pg_attribute WHERE attrelid='demo.employees'::regclass AND attnum>0"
deny "reader cannot read rows" "SET ROLE metadata_reader; SELECT * FROM demo.employees"
deny "reader cannot write" "SET ROLE metadata_reader; DELETE FROM demo.employees"
deny "reader cannot read chat history" "SET ROLE metadata_reader; SELECT * FROM public.messages"

$Q -f "$ROOT/backend/migrations/sql/0001_down.sql" && echo "PASS downgrade"
$Q -f "$ROOT/backend/migrations/sql/0001_up.sql" && echo "PASS re-upgrade"
exit $FAILED
