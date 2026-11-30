# Security

## Threat model
Single trusted user on one machine. Concerns: hostile prompt text, unsafe model output, secrets pasted into chat,
and web pages trying to reach the unauthenticated local API. Not covered: multiple users, network exposure, a
compromised host, or a malicious model server.

## Controls
- **Input:** schema and size limits, NFKC normalisation, regex injection and malicious-tooling screen.
  The screen is easy to rephrase around, including in other languages. It is one layer only.
- **Secrets and IDs:** keys, passwords in URLs or assignments, private keys, Luhn-valid cards, US SSN, Aadhaar and PAN
  patterns are redacted before the graph, then the request is blocked. Detection is regex-based and will miss things.
- **Email and phone** are redacted in logs only. They are **stored in history and sent to the model provider**.
- **SQL:** one SELECT; no DML, DDL, SELECT INTO, locks or recursive CTEs; no system catalogs; schema-qualified
  allowlisted tables; column resolution against the catalog; unknown functions rejected. Fails closed without SQLGlot.
  **These SQLGlot checks have not been executed yet.** SQLGlot also models some functions natively; review that set
  for your database. Passing does not limit query cost or restrict sensitive columns inside approved tables.
- **Python:** small import allowlist, banned names even when only referenced, banned attributes, private-attribute and
  format-string traversal checks, Ruff with security rules and `noqa` ignored. Fails closed without Ruff.
  Review during development found a real bypass (`enum.bltns.eval`); it is fixed, with a test that walks modules
  reachable from the allowlist on the running Python version (checked on 3.13; the image uses 3.12).
  **Static analysis is not a sandbox. Assume other bypasses may exist.** It also does not limit CPU or memory use.
- **Python execution:** code runs only in the dedicated `python-runner` container. Compose assigns Docker's `runsc`
  runtime, places the runner on an internal network shared only with the backend, requires a shared bearer token,
  and drops capabilities except those needed to create per-run UIDs. The root filesystem is read-only, temporary
  storage is bounded, and CPU, memory, process, time, input, and output limits apply. A seccomp filter installed by
  the trusted launcher denies network socket syscalls in the untrusted process; the token is not inherited by it.
  The API has no local execution fallback. Python AST/Ruff checks are defense in depth, not the isolation boundary.
  The host must install/configure gVisor; without `runsc`, runner startup fails. The runner TCP port is not published
  to the host or frontend. **End-to-end runtime isolation still requires verification on the Docker host.**
- **SQL execution:** the runner connects only to the Compose `sql-test-db` host and the `codeagent_test` database.
  That database initializes synthetic rows, has a separate read-only login, and is isolated from the application DB
  by a private Compose network. Server validation is SQLGlot/catalog allowlisting; execution uses a read-only
  transaction, 3-second timeout, 200-row cap, and 64 KiB result cap. The database and SQLGlot runtime path have not
  been exercised in this environment.
- **Database:** the metadata role has `USAGE` without `SELECT`. This applies to the bundled role; a custom
  `METADATA_DATABASE_URL` is only as restricted as the role you supply. Table and column names become prompt text,
  so inspect only schemas you trust.
- **Local API:** loopback-only ports, Host allowlist, CORS allowlist, JSON bodies for state changes, body cap,
  per-client in-memory rate limits on model, voice, and execution endpoints.
- **Checkpoints** hold per-step state, including redacted input, history and schema text, until the conversation is deleted.

## Audit log
Event, decision, request and conversation IDs, model ID, prompt and policy versions, retry count, policy reasons,
validation codes, node trace and error code. No prompts or code. Requests rejected before the workflow
(422, 413, 429, 409) are **not** audited.

## Before any wider deployment
Add authentication and TLS, replace default passwords, pin and scan dependencies, and get an independent security review.
