#!/usr/bin/env bash
# Pipeline local equivalente al CI de GitHub Actions.
# Uso: ./scripts/ci_local.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

if [[ -f venv/bin/activate ]]; then
  # shellcheck disable=SC1091
  source venv/bin/activate
fi

EVIDENCIAS="docs/exposicion/evidencias"
mkdir -p "$EVIDENCIAS"/{tests,coverage,e2e,ci,curso,video}

echo "== 1/7 pytest + cobertura =="
pytest -q \
  --junitxml="$EVIDENCIAS/tests/junit.xml" \
  --cov=app \
  --cov-report=term-missing \
  --cov-report=html:"$EVIDENCIAS/coverage/html" \
  --cov-report=xml:"$EVIDENCIAS/coverage/coverage.xml" \
  | tee "$EVIDENCIAS/tests/pytest.log"

echo "== 2/7 ruff (errores reales) =="
ruff check --select E9,F63,F7,F82 app tests | tee "$EVIDENCIAS/ci/ruff.log"

echo "== 3/7 pip-audit (informativo) =="
pip-audit -r requirements.txt | tee "$EVIDENCIAS/ci/pip-audit.log" || true

echo "== 4/7 bandit (informativo) =="
bandit -r app -q | tee "$EVIDENCIAS/ci/bandit.log" || true

echo "== 5/7 Playwright E2E =="
if [[ -f test/interfaz/pytest.ini ]]; then
  E2E=1 pytest -q test/interfaz | tee "$EVIDENCIAS/e2e/playwright.log" || true
else
  echo "test/interfaz/ no encontrado; se omite E2E"
fi

echo "== 6/7 verificar assets del curso y video =="
if [[ -f scripts/expo/verificar_assets.py ]]; then
  python scripts/expo/verificar_assets.py | tee "$EVIDENCIAS/verificacion.log" || true
else
  echo "scripts/expo/verificar_assets.py no encontrado; se omite"
fi

echo "== 7/7 resumen =="
echo "Evidencias en: $EVIDENCIAS"
ls -R "$EVIDENCIAS" | head -n 60
