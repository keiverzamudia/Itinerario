# Suite unificada de pruebas (`test/`)

Este documento explica cómo quedó la suite después de unificar todo en
`test/`, cómo ejecutarla y cómo agregar casos nuevos sin ayuda externa.

## 1. Estructura final

```
test/
├── conftest.py              # fixtures, marcadores por carpeta y gate E2E
├── soporte_api.py           # login multi-actor para pruebas de rutas
├── soporte_modulos.py       # rutas y metadatos de los 18 módulos
├── soporte_pruebas.py       # credenciales MySQL para los E2E
├── soporte_ui.py            # login Playwright reutilizable
├── requirements-e2e.txt     # Playwright y pytest-playwright
├── unitarias/               # test_<modulo>_unitarias.py
├── integracion/             # test_<modulo>_integracion.py
├── backend/                 # test_<modulo>_backend.py
├── humo/                    # test_<modulo>_humo.py
├── interfaz/                # test_<modulo>_interfaz.py (E2E=1)
├── rendimiento/             # locustfile_<modulo>.py (no lo colecta pytest)
└── aceptacion/              # test_<modulo>_aceptacion.py
```

Regla de nombre: **el archivo dice a qué módulo pertenece**. Por ejemplo:

- `test/unitarias/test_balance_unitarias.py`
- `test/integracion/test_contrato_integracion.py`
- `test/backend/test_usuario_backend.py`
- `test/humo/test_reels_humo.py`
- `test/interfaz/test_en_vivo_interfaz.py`
- `test/rendimiento/locustfile_premio.py`
- `test/aceptacion/test_gestion_tarea_aceptacion.py`

Los 18 módulos (`auth`, `balance`, `bitacora`, `chat`, `contrato`, `dashboard`,
`en_vivo`, `gestion_tarea`, `guion`, `inventario`, `mantenimiento`,
`notificaciones`, `patrocinador`, `premio`, `reels`, `reportes`, `rol`,
`usuario`) tienen al menos un archivo en cada una de las siete áreas.

## 2. Qué significa cada carpeta

| Carpeta | Qué se prueba | ¿Pide MySQL? |
|---|---|---|
| `unitarias/` | Validadores, setters y lógica pura del modelo | No |
| `integracion/` | Modelos + base real, transacciones y reglas de persistencia | Sí |
| `backend/` | Rutas HTTP, permisos, validación de servidor y JSON | Sí |
| `humo/` | La página carga, responde y no devuelve 500 | Sí |
| `interfaz/` | Navegador real con Playwright | Sí + servidor |
| `rendimiento/` | Carga concurrente con Locust | Sí + servidor |
| `aceptacion/` | Recorrido de negocio completo | Sí |

## 3. Marcadores y fixtures

`test/conftest.py` asigna el marcador según la carpeta:

| Carpeta | Marcadores |
|---|---|
| `unitarias/` | `unit` |
| `integracion/` | `integration`, `db` |
| `backend/` | `api`, `db` |
| `humo/` | `smoke`, `db` |
| `interfaz/` | `ui` |
| `aceptacion/` | `acceptance`, `db` |

Fixtures principales:

- `app`: aplicación Flask apuntando a `estadio_db_test` / `seguridad_test`.
- `client`: cliente HTTP de Flask.
- `crear_usuario(rol=..., activo=..., password=...)`: crea usuarios reales en `seguridad_test`.
- `login(usuario, next_page=None)`: login completo con CAPTCHA simulado.
- `superadmin`: usuario con permisos totales y sesión iniciada.
- `db` / `seguridad_db`: conexiones directas a los esquemas de prueba.
- `crear_guion(...)` y `crear_guion_completo(...)`: guiones reales para Guion y EN VIVO.
- `base_url`, `e2e_credenciales`, `servidor`, `autenticar_contexto`,
  `crear_usuario_e2e`: apoyo de Playwright.

La clonación de `*_test` ocurre una vez por sesión y solo cuando un test pide
`app` o una fixture que dependa de ella. Por eso `pytest -m unit` no necesita
MySQL. La carpeta `interfaz/` solo se colecta con `E2E=1`.

## 4. Comandos

```bash
# 1. Unitarias puras (rápido, sin MySQL)
pytest -m unit -q

# 2. Suite funcional completa (con MySQL)
pytest -q -m "not ui"

# 3. Interfaz real (servidor en 5002 contra *_test)
E2E=1 pytest -q test/interfaz -m ui

# 4. Rendimiento (servidor levantado)
locust -f test/rendimiento/locustfile_guion.py --headless -u 30 -r 5 -t 60s \
  --host http://127.0.0.1:5002

# 5. Pipeline completo local
bash scripts/ci_local.sh
```

En macOS el MySQL de XAMPP se levanta con:

```bash
bash scripts/expo/mysql_local.sh start
```

## 5. Cómo agregar un caso (receta)

1. Identifica el módulo y el área. Por ejemplo, una regla nueva de premios que
   no toca la base va en `test/unitarias/test_premio_unitarias.py`.
2. Si el caso necesita Flask o base, va en `backend/` o `integracion/`; no lo
   pongas en `unitarias/`.
3. Nombra el archivo `test_<modulo>_<tipo>.py`. Si ya existe, agrega la función
   al archivo existente.
4. Usa los fixtures del `conftest.py`; no crees conexiones ni usuarios a mano
   salvo que estés en un E2E que necesite datos fuera del request.
5. Escribe el docstring con un ID (`PRE-UN-04`, `GU-IT-02`, etc.) y el
   comportamiento esperado.
6. Ejecuta primero el archivo y después el área completa:

```bash
pytest test/unitarias/test_premio_unitarias.py -q
pytest test/unitarias -q
```

## 6. Cómo agregar un módulo nuevo

1. Crea el controlador, modelo y vista como siempre.
2. Agrega una entrada en `test/soporte_modulos.py` con su ruta y si es pública.
3. Crea los siete archivos:

```text
test/unitarias/test_<modulo>_unitarias.py
test/integracion/test_<modulo>_integracion.py
test/backend/test_<modulo>_backend.py
test/humo/test_<modulo>_humo.py
test/interfaz/test_<modulo>_interfaz.py
test/rendimiento/locustfile_<modulo>.py
test/aceptacion/test_<modulo>_aceptacion.py
```

4. Registra permisos y rutas en la app; los marcadores se asignan solos por
   carpeta.
5. Verifica la matriz:

```bash
pytest --collect-only -q | grep <modulo>
```

## 7. Qué cambió respecto a la estructura anterior

- Se eliminó `Pruebas por modulo/`. Todo quedó en `test/`.
- Se conservó la cobertura ampliada de Guion y EN VIVO.
- Se eliminaron duplicados exactos (por ejemplo, el reel de aceptación copiado
  de integración y los dos archivos de balance con el mismo test).
- Se movieron a `backend/` los tests que usaban `client` pero estaban en
  `unitarias/`.
- Se corrigieron los E2E que apuntaban a `127.0.0.1:5001` y pedían CAPTCHA a
  mano; ahora usan `base_url` y `e2e_credenciales`.
- Se agregó la fixture `seguridad_db` y los guiones de prueba que antes vivían
  en un `conftest.py` eliminado.
- `pytest -m unit` vuelve a correr sin MySQL y cubre los 18 módulos.

## 8. Estado verificado

| Comando | Resultado |
|---|---|
| `pytest -m unit -q` | 863 passed (sin MySQL) |
| `pytest -q -m "not ui"` | 1435 passed |
| `E2E=1 pytest test/interfaz -m ui -q` | 55 passed |
| `ruff check --select E9,F63,F7,F82 app test` | OK |

El comportamiento funcional es el mismo que antes: se conservaron los casos de
negocio existentes y se recuperaron los de reportes que estaban borrados en el
árbol de trabajo. Los cambios de comportamiento son de infraestructura:
aislamiento de EN VIVO entre pruebas, clasificación correcta de unitarias vs
backend y E2E contra un servidor real en `*_test`.
