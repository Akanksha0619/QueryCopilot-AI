#!/bin/sh
set -eu
if ! command -v docker >/dev/null 2>&1; then
  echo "Docker CLI is required." >&2
  exit 1
fi
runtimes=$(docker info --format '{{json .Runtimes}}')
case "$runtimes" in
  *'"runsc"'*) echo "gVisor runsc runtime is available." ;;
  *) echo "Docker does not report the runsc runtime. Install/configure gVisor and restart Docker before starting CodeAgent." >&2; exit 1 ;;
esac
