#!/usr/bin/env bash
# Run a GJD Python script with whichever Python 3.8+ is on PATH.
# Windows ships "python"/"python3" stubs that only open the Microsoft Store,
# so each candidate is probed before use instead of trusting `command -v`.
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
for candidate in python3 python py; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" </dev/null >/dev/null 2>&1; then
    exec "$candidate" "$@"
  fi
done
echo "GJD: Python 3.8+ not found. Install Python and try again." >&2
exit 1
