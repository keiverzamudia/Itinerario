#!/usr/bin/env bash
# Pipeline local equivalente al CI de GitHub Actions.
# Requiere MySQL encendido para la suite completa; las unitarias no lo necesitan.
# Uso: bash scripts/ci_local.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

if [[ -f venv/bin/activate ]]; then
  # shellcheck disable=SC1091
  source venv/bin/activate
fi

EVIDENCIAS="docs/pruebas/evidencias"
mkdir -p "$EVIDENCIAS"/{tests,coverage,e2e,ci,perf}

# MySQL local: si no responde, se intenta levantar el de XAMPP.
if ! nc -z 127.0.0.1 3306 2>/dev/null; then
  if [[ -x scripts/expo/mysql_local.sh ]]; then
    scripts/expo/mysql_local.sh start
  else
    echo "MySQL no responde en 127.0.0.1:3306" >&2
    exit 1
  fi
fi

echo "== 1/7 unitarias (sin MySQL) =="
pytest -m unit -q | tee "$EVIDENCIAS/tests/unitarias.log"

echo "== 2/7 suite funcional + cobertura =="
pytest -q -m "not ui" \
  --junitxml="$EVIDENCIAS/tests/junit.xml" \
  --cov=app \
  --cov-report=term-missing \
  --cov-report=html:"$EVIDENCIAS/coverage/html" \
  --cov-report=xml:"$EVIDENCIAS/coverage/coverage.xml" \
  | tee "$EVIDENCIAS/tests/pytest.log"

echo "== 3/7 ruff (errores reales) =="
ruff check --select E9,F63,F7,F82 app test | tee "$EVIDENCIAS/ci/ruff.log"

echo "== 4/7 pip-audit (informativo) =="
pip-audit -r requirements.txt | tee "$EVIDENCIAS/ci/pip-audit.log" || true

echo "== 5/7 bandit (informativo) =="
bandit -r app -q | tee "$EVIDENCIAS/ci/bandit.log" || true

echo "== 6/7 Playwright E2E =="
if [[ -d test/interfaz ]]; then
  DB_NAME_ESTADIO=estadio_db_test DB_NAME_SEGURIDAD=seguridad_test \
    nohup venv/bin/python -c "from app import create_app, socketio; socketio.run(create_app(), host='127.0.0.1', port=5002, debug=False, use_reloader=False, allow_unsafe_werkzeug=True)" \
    > "$EVIDENCIAS/e2e/servidor.log" 2>&1 &
  SERVIDOR_PID=$!
  trap 'kill $SERVIDOR_PID 2>/dev/null || true' EXIT

  for _ in $(seq 1 60); do
    curl -fsS http://127.0.0.1:5002/auth/login > /dev/null && break
    sleep 1
  done

  E2E=1 pytest -q test/interfaz -m ui \
    --junitxml="$EVIDENCIAS/e2e/junit.xml" \
    | tee "$EVIDENCIAS/e2e/playwright.log"

  echo "== 7/7 Locust (rutas críticas, informativo) =="
  venv/bin/python - <<'PY'
import os
import pymysql
from werkzeug.security import generate_password_hash

email = 'perf@prueba.com'
password = 'Clave1234'
conn = pymysql.connect(host=os.getenv('DB_HOST', 'localhost'),
                       user=os.getenv('DB_USER', 'root'),
                       password=os.getenv('DB_PASSWORD', ''),
                       database='seguridad_test', autocommit=True)
with conn.cursor() as cur:
    cur.execute('DELETE FROM usuarios WHERE email = %s', (email,))
    cur.execute(
        """INSERT INTO usuarios
           (nombre, email, password_hash, cedula, rol, departamento, activo,
            fecha_registro)
           VALUES ('Perf', %s, %s, '99999999', 'Superadmin', 'Medios', 1, NOW())""",
        (email, generate_password_hash(password)),
    )
conn.close()
PY
  PERF_EMAIL=perf@prueba.com PERF_PASSWORD=Clave1234 \
    locust -f test/rendimiento/locustfile_criticas.py \
    --headless -u 10 -r 2 -t 15s --host http://127.0.0.1:5002 \
    --csv="$EVIDENCIAS/perf/criticas" --only-summary \
    | tee "$EVIDENCIAS/perf/locust.log" || true
else
  echo "test/interfaz/ no encontrado; se omite E2E"
fi

echo "== Resumen =="
echo "Evidencias en: $EVIDENCIAS"
ls -R "$EVIDENCIAS" | head -n 80
