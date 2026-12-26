#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

ruff format --check .
ruff check --no-fix .
mypy --strict .
pycodestyle --ignore='' .
python -m pytest -q
node --check custom_components/berlin_transit/www/cards.js
node --test test_cards.mjs
for file in hacs.json custom_components/berlin_transit/{manifest,translations/*}.json; do
  python -m json.tool "$file" >/dev/null
done
