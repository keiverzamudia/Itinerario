# EJECUTAR_EN_MAC.md — Curso, video, exposición, pruebas y CI/CD

> **Qué es:** runbook maestro para reproducir en macOS todo el trabajo que se planeó en Windows:
> curso HTML interactivo, video MP4 narrado, guion de exposición de 20 minutos, evaluación
> para la sección, pruebas del proyecto Itinerario, pipeline de GitHub Actions y evidencias.
>
> **Cómo usarlo (recomendado):** abre este repo en opencode o Claude Code en tu Mac y di:
>
> ```text
> Ejecuta EJECUTAR_EN_MAC.md de principio a fin. No me preguntes; usa los valores por
> defecto. Al final entrégame el curso HTML, el video MP4, el guion, la evaluación,
> las pruebas y las evidencias.
> ```
>
> **Cómo usarlo manualmente:** sigue las fases en orden y ejecuta los comandos en Terminal.
>
> **Resultado esperado:**
>
> - `curso/index.html` y `curso/index-single.html` (curso interactivo, offline, en español).
> - `video/exposicion.mp4` (20–28 min, narrado, con subtítulos y capítulos).
> - `docs/exposicion/GUION_EXPOSICION.md` (20 min, minuto a minuto).
> - `docs/exposicion/EVALUACION_SECCION.md` (30 preguntas + clave + rúbrica).
> - `docs/exposicion/PREGUNTAS_DEFENSA.md` (banco de preguntas y respuestas).
> - `docs/exposicion/DEMO_RUNBOOK.md` (pruebas que se presentan).
> - `.github/workflows/ci.yml` (CI real en GitHub Actions).
> - `docs/exposicion/evidencias/` (logs, reportes, capturas, `ffprobe`, resultados).
>
> **Reglas duras:**
>
> - No modificar el backend, la base de datos ni SocketIO para mejoras de vista.
> - No commitear `.env` ni secretos.
> - No subir a GitHub un MP4 de más de 100 MB. El video se entrega aparte o con Git LFS.
> - Todo el contenido en español.
> - Las pruebas del proyecto corren contra `estadio_db_test` y `seguridad_test`, nunca contra las BDs reales.

---

## Estado actual: qué ya está hecho y qué falta

**Ya está creado en el repo (no lo regeneres):**

- `docs/exposicion/fuente/CURSO.md` — 15 módulos, ~8.100 palabras.
- `docs/exposicion/fuente/video.json` — 12 capítulos, 42 slides, 3.220 palabras de narración
  (~22 min a 150 palabras por minuto).
- `docs/exposicion/GUION_EXPOSICION.md` — guion de 22–24 min con versión recortada de 20.
- `docs/exposicion/EVALUACION_SECCION.md` — 30 preguntas, clave, rúbrica y hoja de respuestas.
- `docs/exposicion/PREGUNTAS_DEFENSA.md` — 40+ preguntas con respuestas modelo.
- `docs/exposicion/DEMO_RUNBOOK.md` — demo paso a paso y plan B.
- `docs/exposicion/INFORME_PRUEBAS.md` — informe con celdas `PENDIENTE` para completar.
- `pytest.ini`, `requirements-dev.txt`, `.github/workflows/ci.yml`, `scripts/ci_local.sh`,
  `scripts/expo/video_pipeline.py`, `scripts/expo/verificar_assets.py`.

**Pendiente en la Mac (lo hace este runbook):**

1. Recrear el `venv` con Python 3.12 (el actual fue creado en macOS y no sirve en Windows).
2. Instalar dependencias y arrancar MySQL.
3. Ejecutar pruebas reales y completar `INFORME_PRUEBAS.md`.
4. Generar `curso/index.html` y `curso/index-single.html` con la skill.
5. Generar `video/exposicion.mp4` con `scripts/expo/video_pipeline.py`.
6. Guardar evidencias y, solo si el usuario lo pide, commitear y pushear.

**Regla:** los documentos de `docs/exposicion/` ya existen. Si una skill intenta generarlos de
nuevo, pídele que los lea y los use como fuente, no que los sobrescriba.

---

## 0. Verificación inicial de la Mac

```bash
sw_vers
uname -m
xcode-select -p || xcode-select --install
brew --version
git --version
python3.12 --version || true
ffmpeg -version || true
mysql --version || true
```

Si falta Homebrew:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

En Apple Silicon, agrega Homebrew al PATH si el instalador lo indica:

```bash
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zshrc
source ~/.zshrc
```

---

## 1. Dependencias del sistema en macOS

### Opción A — Homebrew (recomendada)

```bash
brew update
brew install python@3.12 ffmpeg mysql
brew services start mysql
```

Verifica:

```bash
python3.12 --version
ffmpeg -version | head -n 1
mysql --version
nc -z 127.0.0.1 3306 && echo "MySQL escuchando en 3306"
```

Si MySQL pide contraseña de root, defínela y úsala en `.env`. Si no tiene contraseña, deja
`DB_PASSWORD=` vacío.

### Opción B — XAMPP en macOS

1. Instala XAMPP desde https://www.apachefriends.org/
2. Abre XAMPP Manager y arranca **MySQL**.
3. Usa el cliente de XAMPP:

```bash
/Applications/XAMPP/xamppfiles/bin/mysql --version
/Applications/XAMPP/xamppfiles/bin/mysql -u root -p
```

Verifica el puerto:

```bash
nc -z 127.0.0.1 3306 && echo "MySQL escuchando en 3306"
```

> Nota: en macOS, Homebrew MySQL suele ser más estable para CI local que XAMPP. Usa XAMPP solo
> si ya lo tienes instalado o si el profesor lo exige.

---

## 2. Repo, rama y variables de entorno

```bash
git clone https://github.com/keiverzamudia/Itinerario.git
cd Itinerario
git checkout -b exposicion/curso-ci
```

Si ya tienes el repo:

```bash
cd Itinerario
git pull
git checkout -b exposicion/curso-ci
```

Crea el `.env`:

```bash
cp .env.example .env
```

Genera una `SECRET_KEY`:

```bash
python3.12 -c "import secrets; print(secrets.token_hex(32))"
```

Edita `.env` con `nano .env` o `open -e .env`:

```dotenv
SECRET_KEY=la-clave-generada
DB_HOST=127.0.0.1
DB_USER=root
DB_PASSWORD=tu_password_si_tiene
DB_NAME_ESTADIO=estadio_db
DB_NAME_SEGURIDAD=seguridad
MAIL_USERNAME=
MAIL_APP_PASSWORD=
MAIL_DEFAULT_SENDER=
```

Crea las bases reales (solo si no existen). Con Homebrew:

```bash
mysql -u root -p < estadio_db.sql
mysql -u root -p < seguridad.sql
```

Con XAMPP:

```bash
/Applications/XAMPP/xamppfiles/bin/mysql -u root -p < estadio_db.sql
/Applications/XAMPP/xamppfiles/bin/mysql -u root -p < seguridad.sql
```

> Los tests crean y destruyen `estadio_db_test` y `seguridad_test` desde esos dumps.
> El usuario de MySQL necesita permisos `CREATE` y `DROP`.

---

## 3. Entorno Python

Si vienes de otro macOS o de Windows, **no reutilices** el `venv/` copiado: las rutas no son
portables.

```bash
rm -rf venv
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pytest pytest-cov pytest-html ruff pip-audit bandit edge-tts
```

Verifica:

```bash
python -c "import flask, pymysql, eventlet; print('stack ok')"
pytest --version
ruff --version
ffmpeg -version | head -n 1
```

Si `eventlet` falla con Python 3.12, instala una versión compatible:

```bash
pip install "eventlet>=0.36,<0.39"
```

---

## 4. Instalar las skills (MIT)

```bash
mkdir -p .opencode/skills

git clone --depth 1 https://github.com/sebastianhaba/book-to-course-skill /tmp/book-to-course
cp -R /tmp/book-to-course/book-to-course .opencode/skills/book-to-course

git clone --depth 1 https://github.com/win4r/video-director /tmp/video-director
cp -R /tmp/video-director/video-director .opencode/skills/video-director
```

Verifica:

```bash
ls .opencode/skills/book-to-course/SKILL.md
ls .opencode/skills/video-director/SKILL.md
```

- `book-to-course` (MIT): convierte Markdown/PDF en curso interactivo con quizzes, flashcards,
  progreso y exportación a un solo HTML.
- `video-director` (MIT): método y QA para videos renderizados con HTML/Canvas/Playwright/ffmpeg.
- `zarazhangrui/codebase-to-course` (5.7k estrellas) se usa solo como referencia de UX; **no
  copies su código porque no declara licencia**.

Con opencode, las skills se cargan desde `.opencode/skills/`. Si usas Claude Code, copia las
mismas carpetas a `~/.claude/skills/`.

---

## 5. Estructura de trabajo

```bash
mkdir -p docs/exposicion/fuente docs/exposicion/evidencias
mkdir -p curso video scripts/expo
```

```text
Itinerario/
├── docs/exposicion/
│   ├── fuente/
│   │   ├── CURSO.md            # manual maestro de los 10 subtemas
│   │   ├── curso.json          # contenido que consume el curso HTML
│   │   ├── GUION_VIDEO.md      # narración del video
│   │   └── video.json          # capítulos, slides y narración
│   ├── GUION_EXPOSICION.md
│   ├── EVALUACION_SECCION.md
│   ├── PREGUNTAS_DEFENSA.md
│   ├── DEMO_RUNBOOK.md
│   ├── INFORME_PRUEBAS.md
│   └── evidencias/
├── curso/
│   ├── index.html
│   ├── index-single.html
│   └── start.sh
├── video/
│   └── exposicion.mp4
└── scripts/
    ├── ci_local.sh
    └── expo/
        ├── video_pipeline.py
        └── verificar_assets.py
```

Añade a `.gitignore` solo lo que no debe versionarse:

```gitignore
video/*.mp4
docs/exposicion/evidencias/
```

> El curso HTML sí se versiona. El MP4 se entrega por Google Drive/OneDrive o Git LFS porque
> GitHub rechaza archivos de más de 100 MB.

---

## 6. Contenido: especificación de los 15 módulos

El curso debe cubrir **los 10 subtemas del equipo**, no solo los de Keiver. Usa esta tabla como
fuente de verdad. Cada módulo debe tener: objetivos, 3–6 ideas clave, un ejemplo aplicado a
Itinerario, un quiz de 2–3 preguntas y una frase de defensa.

| # | Módulo | Responsable | Ideas clave obligatorias |
|---|--------|-------------|--------------------------|
| 1 | Calidad y conceptos base | Base | ISO/IEC 25010; verificación vs. validación; error (humano) → defecto (código) → falla (comportamiento); costo del defecto; QA vs. QC vs. testing; oráculo de prueba; trazabilidad |
| 2 | Plan de pruebas | Maria | ISO/IEC/IEEE 29119; alcance; objetivos; supuestos; riesgos (probabilidad × impacto); estrategia; niveles y tipos; recursos; cronograma; criterios de entrada/salida; entregables; gestión de defectos |
| 3 | Diseño de casos | Base | Partición de equivalencia; valores límite; tabla de decisión; transición de estados; casos de uso; cobertura de sentencias/ramas/caminos; riesgo; datos de prueba; criterios de aceptación; ejemplos de login, guion e inventario |
| 4 | Ejecución, análisis y seguimiento | Maria | Ciclos de ejecución; ambientes; datos; smoke/sanity/regresión; ciclo de vida del defecto; severidad vs. prioridad; triage; métricas (pass rate, densidad, fuga, MTTR, cobertura); reportes; criterios de salida |
| 5 | Documentación de pruebas | Génesis | Plan; especificación de casos; matriz de trazabilidad; registro de ejecución; reporte de defectos; informe de cierre; evidencia (logs, capturas, XML, video); IEEE 29119; versionado; nomenclatura |
| 6 | Herramientas de gestión | Génesis | TestRail, Zephyr, Xray, qTest, Kiwi TCMS, TestLink, Azure Test Plans; Jira; Allure; ReportPortal; criterios de selección; integración con CI; costo; trazabilidad; reportes |
| 7 | Fundamentos de automatización | Naryi | Qué automatizar y qué no; ROI; pirámide vs. trofeo; regresión; mantenibilidad; flakiness; datos; ambientes; API vs. UI; Page Object; contratos; velocidad vs. confianza |
| 8 | Automatización y pipelines | Naryi | Unit, integración, contrato y E2E; fixtures; mocks; builders de datos; stages; paralelización; sharding; reintentos; artefactos; reportes; quality gates; pytest y Playwright |
| 9 | Arquitectura y diseño de scripts | Edgardo | Capas: casos, page objects/screenplay, drivers, configuración, datos, utilidades; patrones Page Object, Screenplay, Factory, Builder, Strategy; esperas explícitas; selectores estables; logging; screenshots; aislamiento; idempotencia; cleanup; code review |
| 10 | Definición y tipos de pipeline | Edgardo | CI vs. continuous delivery vs. continuous deployment; pipeline de PR, merge, nightly y release; triggers; stages; matrix; artefactos; ambientes; aprobaciones; rollback; secretos; DORA |
| 11 | **Herramientas de ecosistema** | **Keiver** | Taxonomía por capas; cadena de herramientas; pytest por dentro; cobertura; análisis estático; seguridad; E2E; gestión; reportes; orquestación; criterios de selección; anti-patrones; mapa real de Itinerario |
| 12 | **Estrategias avanzadas y CI/CD** | **Keiver** | Trunk-based; PR checks; merge queue; quality gates; fail fast; cobertura; cuarentena de flaky; caché; matrix; blue-green; canary; rolling; feature flags; expand/contract; observabilidad; SLO; supply chain; GitHub Actions por dentro; rollback |
| 13 | Itinerario | Keiver | App factory; 18 blueprints; PyMySQL; dos esquemas; Flask-Login; CSRF; SocketIO/eventlet; reportlab; suite de tests; conftest; E2E; huecos; CI propuesto; demo |
| 14 | Evaluación y defensa | Todos | 30 preguntas; simulacro; rúbrica; preguntas frecuentes; cómo responder con el proyecto |
| 15 | Glosario y cheat sheet | Todos | 100+ términos; comandos; mapa de archivos; tabla de decisión de herramientas |

### Profundidad de los módulos 11 y 12 (los tuyos)

**Módulo 11 — Herramientas de ecosistema**

1. Herramienta vs. framework vs. ecosistema.
2. Capas: autoría/ejecución, aislamiento/datos, dobles, estático, cobertura/mutación, seguridad,
   gestión, reporte, orquestación, artefactos, observabilidad.
3. Cómo funciona pytest: descubrimiento, colección, fixtures, `conftest.py`, plugins, hooks,
   código de salida.
4. Mapa real de Itinerario: `tests/conftest.py`, clones `*_test`, `pytest`, `playwright/`,
   `pytest-html`, ausencia de cobertura/lint/seguridad/CI.
5. Criterios de selección: compatibilidad, mantenimiento, comunidad, costo, curva, velocidad,
   señal vs. ruido, integración con CI y seguridad.
6. Anti-patrones: cobertura teatro, pirámide invertida, estado compartido, reintentos infinitos,
   fixtures gigantes, tests acoplados a datos.

**Módulo 12 — Estrategias avanzadas y CI/CD**

1. CI vs. continuous delivery vs. continuous deployment.
2. Anatomía del pipeline y quality gates.
3. Estrategias de despliegue: blue-green, canary, rolling, dark launch, feature flags.
4. Migraciones expand/contract y cero downtime.
5. Observabilidad post-despliegue: logs, métricas, trazas, SLO, error budget.
6. Seguridad de cadena de suministro: pinning, lockfiles, SBOM, Dependabot, artefactos firmados,
   mínimo privilegio, OIDC.
7. Métricas DORA.
8. GitHub Actions por dentro: eventos, workflows, jobs, `needs`, `services`, `matrix`, `cache`,
   `artifacts`, `concurrency`, `permissions`, `environments`, secretos.
9. Pipeline concreto para Itinerario y rollback.

### Prompts para generar el contenido

Pide al agente, en este orden:

```text
Genera docs/exposicion/fuente/CURSO.md en español, con los 15 módulos de la tabla.
Cada módulo debe tener: objetivos, ideas clave, ejemplo aplicado a Itinerario, 2–3
preguntas de quiz con respuesta y una frase de defensa. Mínimo 8.000 palabras.
No inventes tablas, columnas ni archivos: lee app/, tests/, CHECKLIST.md y docs/.
```

```text
El guion del video YA EXISTE en docs/exposicion/fuente/video.json (12 capítulos, 42 slides,
3.220 palabras de narración, ~22 minutos). No lo regeneres. Si necesitas una versión legible,
convierte ese JSON a Markdown sin cambiar el contenido.
```

```text
Genera docs/exposicion/EVALUACION_SECCION.md con 30 preguntas: 12 de los temas de
Keiver y 18 del resto. Incluye opción múltiple, verdadero/falso con justificación,
respuesta corta y un caso práctico. Agrega clave, explicación y rúbrica.
```

```text
Genera docs/exposicion/PREGUNTAS_DEFENSA.md con 40 preguntas probables y respuestas
modelo de 3–6 líneas. Incluye preguntas trampa y cómo responder con Itinerario.
```

```text
Genera docs/exposicion/GUION_EXPOSICION.md con el guion minuto a minuto de 20 minutos:
hook, conceptos, ecosistema, CI/CD, demo de pruebas y cierre. Incluye acotaciones
para el expositor y transiciones.
```

---

## 7. Generar el curso HTML interactivo

### 7.1 Vía skill `book-to-course` (recomendada)

```bash
python .opencode/skills/book-to-course/scripts/extract_book.py \
  docs/exposicion/fuente/CURSO.md /tmp/curso_src

python .opencode/skills/book-to-course/scripts/init_course.py \
  curso --extract /tmp/curso_src --ui-lang es
```

Lee `curso/.build/plan.md` y escribe el contenido de cada capítulo en
`curso/content/<capitulo>/`. El formato exacto está en
`.opencode/skills/book-to-course/SKILL.md`. Luego:

```bash
python .opencode/skills/book-to-course/scripts/build_course.py curso
python .opencode/skills/book-to-course/scripts/build_course.py curso \
  --single-file curso/index-single.html
```

Abre el curso:

```bash
chmod +x curso/start.sh
./curso/start.sh
# o: open curso/index.html
```

### 7.2 Características obligatorias del curso

- 15 módulos con navegación lateral y progreso guardado.
- 30+ quizzes con explicación y 60+ flashcards.
- Glosario con tooltips y búsqueda.
- Modo oscuro/claro.
- "Modo defensa": preguntas aleatorias con respuesta modelo.
- "Modo examen": banco de 30 preguntas, puntaje y retroalimentación.
- Código real de Itinerario al lado de su explicación en español claro.
- Diagramas de la cadena de herramientas y del pipeline.
- Enlaces a los archivos del repo y a los comandos de la demo.
- Versión single-file portable y `start.sh` para macOS.

### 7.3 Si la skill falla

No te bloquees. Crea un generador de respaldo en `scripts/expo/generar_curso.py` que lea
`docs/exposicion/fuente/curso.json` y produzca un HTML autocontenido con las mismas
características. El contrato mínimo del JSON es:

```json
{
  "titulo": "Curso de gestión de pruebas y CI/CD",
  "modulos": [
    {
      "id": "01",
      "titulo": "Calidad y conceptos base",
      "objetivos": ["..."],
      "secciones": [{"titulo": "...", "texto": "...", "codigo": "...", "diagrama": "pipeline"}],
      "quiz": [{"pregunta": "...", "opciones": ["..."], "correcta": 0, "explicacion": "..."}],
      "defensa": "..."
    }
  ],
  "examen": [{"pregunta": "...", "opciones": ["..."], "correcta": 0, "explicacion": "..."}]
}
```

Aceptación: `curso/index-single.html` abre offline, navega los 15 módulos, guarda progreso en
`localStorage`, responde quizzes y muestra el examen.

---

## 8. Generar el video MP4

### 8.1 Formato

- 20–28 minutos, español.
- 1280×720 o 1920×1080, 24–30 fps, H.264/AAC.
- Subtítulos `.srt` y capítulos en metadatos.
- Voz: `say` de macOS (offline) o `edge-tts` (online).
- El video es material de estudio y ensayo; **no** se reproduce en la exposición.

### 8.2 Entrada: `docs/exposicion/fuente/video.json`

```json
{
  "titulo": "Herramientas de ecosistema y CI/CD",
  "voz": "Paulina",
  "capitulos": [
    {
      "id": "01",
      "titulo": "Introducción",
      "slides": [
        {
          "titulo": "¿Por qué hablar de pruebas y CI/CD?",
          "bullets": ["El costo del defecto crece con el tiempo", "Integrar sin verificar es apostar"],
          "narracion": "Texto exacto que dirá la voz. 20 a 40 segundos por slide.",
          "diagrama": "pipeline"
        }
      ]
    }
  ]
}
```

### 8.3 Pipeline

El script `scripts/expo/video_pipeline.py` hace todo:

```bash
source venv/bin/activate
python scripts/expo/video_pipeline.py \
  --guion docs/exposicion/fuente/video.json \
  --salida video \
  --voz Paulina
```

Produce:

```text
video/
├── audio/            # un audio por slide
├── slides/           # un PNG por slide
├── segmentos/        # un MP4 por slide
├── subtitulos.srt
├── capitulos.txt
└── exposicion.mp4
```

### 8.4 Voz en macOS

Lista las voces:

```bash
say -v '?' | grep -i "es_"
```

Voces habituales: `Paulina` (es_MX), `Mónica`/`Monica` (es_ES), `Jorge` (es_ES).
Prueba:

```bash
say -v Paulina "Esto es una prueba de la voz del curso."
```

Si `say` no tiene voces en español: **Ajustes del Sistema → Accesibilidad → Contenido leído →
Voces del sistema → Gestionar voces → Español**. O usa `edge-tts`:

```bash
edge-tts --list-voices | grep -i "^es-"
edge-tts --voice es-CO-SalomeNeural --text "Prueba" --write-media prueba.mp3
```

### 8.5 QA del video

```bash
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_type,width,height -of json video/exposicion.mp4

ffmpeg -i video/exposicion.mp4 -vf "fps=1/60,scale=320:-1,tile=4x4" \
  -frames:v 1 video/contact-sheet.jpg
```

Aceptación: duración ≥ 1200 s, stream de audio y video, subtítulos presentes, 10+ capítulos,
sin frames negros al inicio y audio audible.

---

## 9. Pruebas del proyecto y CI/CD

### 9.1 Configuración de pytest

Crea `pytest.ini` en la raíz:

```ini
[pytest]
testpaths = tests
norecursedirs = venv* playwright .git .opencode docs
addopts = -ra
```

Esto evita que `pytest` desde la raíz intente ejecutar los E2E de `playwright/` sin su
configuración.

### 9.2 Comandos de prueba

```bash
source venv/bin/activate

pytest -q
pytest -q --cov=app --cov-report=html --cov-report=xml --junitxml=junit.xml
ruff check --select E9,F63,F7,F82 app tests
pip-audit -r requirements.txt || true
bandit -r app -q

pip install -r playwright/requirements.txt
python -m playwright install chromium
cd playwright && pytest -q && cd ..
```

> `pip-audit` y `bandit` pueden reportar hallazgos reales del proyecto. Para la exposición,
> primero muéstralos como diagnóstico; no los ocultes. Si quieres un gate estricto, corrige
> los hallazgos o documenta la excepción.

### 9.3 Pipeline local

```bash
chmod +x scripts/ci_local.sh
./scripts/ci_local.sh
```

El script debe ejecutar: lint → tests → cobertura → seguridad → E2E → verificación del curso y
del video, y guardar todo en `docs/exposicion/evidencias/`.

### 9.4 GitHub Actions desde cero

Crea `.github/workflows/ci.yml` con este contenido:

```yaml
name: CI

on:
  push:
    branches: [main, master, pruebas, exposicion/curso-ci]
  pull_request:
  workflow_dispatch:

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

permissions:
  contents: read

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: pip
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: ruff check --select E9,F63,F7,F82 app tests
      - run: pip-audit -r requirements.txt || true
      - run: bandit -r app -q || true

  tests:
    runs-on: ubuntu-latest
    services:
      mysql:
        image: mysql:8.0
        env:
          MYSQL_ROOT_PASSWORD: root
        ports:
          - 3306:3306
        options: >-
          --health-cmd="mysqladmin ping -h 127.0.0.1 -proot"
          --health-interval=5s
          --health-timeout=5s
          --health-retries=30
    env:
      SECRET_KEY: test-secret
      DB_HOST: 127.0.0.1
      DB_USER: root
      DB_PASSWORD: root
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: pip
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: pytest -q --junitxml=junit.xml --cov=app --cov-report=xml --cov-report=html
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: reportes-tests
          path: |
            junit.xml
            coverage.xml
            htmlcov/

  e2e:
    needs: tests
    runs-on: ubuntu-latest
    services:
      mysql:
        image: mysql:8.0
        env:
          MYSQL_ROOT_PASSWORD: root
        ports:
          - 3306:3306
        options: >-
          --health-cmd="mysqladmin ping -h 127.0.0.1 -proot"
          --health-interval=5s
          --health-timeout=5s
          --health-retries=30
    env:
      SECRET_KEY: test-secret
      DB_HOST: 127.0.0.1
      DB_USER: root
      DB_PASSWORD: root
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: pip
      - run: pip install -r requirements.txt -r playwright/requirements.txt
      - run: python -m playwright install --with-deps chromium
      - run: mysql -h 127.0.0.1 -uroot -proot < estadio_db.sql
      - run: mysql -h 127.0.0.1 -uroot -proot < seguridad.sql
      - run: |
          cd playwright
          pytest -q
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: reportes-e2e
          path: |
            playwright/reporte.html
            playwright/test-results/
```

Antes de subir, corrige `playwright/conftest.py` para que use el Python actual y no una ruta
fija:

```bash
python - <<'PY'
from pathlib import Path
p = Path('playwright/conftest.py')
s = p.read_text()
s = s.replace('import os\n', 'import os\nimport sys\n', 1)
s = s.replace('PYTHON = os.path.join(RAIZ, "venv", "bin", "python")',
              'PYTHON = os.environ.get("E2E_PYTHON", sys.executable)')
p.write_text(s)
print('conftest.py actualizado')
PY
```

### 9.5 Primera vez en GitHub Actions

```bash
git add .
git commit -m "exposicion: curso, video, pruebas y CI"
git push -u origin exposicion/curso-ci
```

En GitHub:

1. Abre el repo → pestaña **Actions**.
2. Selecciona el workflow **CI**.
3. Espera el run. Haz clic en un job para ver los logs paso a paso.
4. Descarga los artefactos (`reportes-tests`, `reportes-e2e`).
5. Para ejecutarlo manualmente: **Run workflow** (`workflow_dispatch`).
6. Para exigir checks antes de mergear: **Settings → Branches → Add rule** → marca
   `quality`, `tests` y `e2e` como requeridos.
7. Para secretos: **Settings → Secrets and variables → Actions → New repository secret**.

Repo público = minutos gratis de Actions. No necesitas tarjeta.

### 9.6 Demo rojo → verde

```bash
git checkout -b demo/fallo-controlado
```

Rompe a propósito una aserción en un test, por ejemplo:

```bash
python - <<'PY'
from pathlib import Path
p = Path('tests/test_auth.py')
s = p.read_text()
p.write_text(s.replace("assert b'CAPTCHA' in resp.data", "assert b'ESTO-NO-EXISTE' in resp.data", 1))
PY
git add tests/test_auth.py
git commit -m "demo: fallo controlado"
git push -u origin demo/fallo-controlado
```

Muestra el pipeline rojo y el artefacto. Luego revierte:

```bash
git checkout tests/test_auth.py
git commit -am "demo: revertir fallo controlado"
git push
```

---

## 10. Evidencias que debes entregar

```bash
mkdir -p docs/exposicion/evidencias/{tests,coverage,e2e,ci,curso,video}
```

Captura:

```bash
pytest -q --junitxml=docs/exposicion/evidencias/tests/junit.xml \
  --cov=app --cov-report=html:docs/exposicion/evidencias/coverage \
  --cov-report=xml:docs/exposicion/evidencias/coverage/coverage.xml \
  | tee docs/exposicion/evidencias/tests/pytest.log

cd playwright && pytest -q | tee ../docs/exposicion/evidencias/e2e/playwright.log && cd ..

ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_type,width,height -of json \
  video/exposicion.mp4 | tee docs/exposicion/evidencias/video/ffprobe.json

python scripts/expo/verificar_assets.py | tee docs/exposicion/evidencias/verificacion.log
```

Incluye en `INFORME_PRUEBAS.md`:

- Comandos ejecutados y fecha.
- Resultado de `pytest` (passed/failed/skipped).
- Cobertura actual y comparación con el baseline (~30%).
- Hallazgos de `ruff`, `pip-audit` y `bandit`.
- Resultado de Playwright (7 passed, 1 skipped, o el actual).
- Enlace o captura del run de GitHub Actions.
- `ffprobe` del video y captura del contact sheet.
- Capturas del curso HTML y del examen.
- Limitaciones y trabajo futuro.

---

## 11. Plan de estudio para no quedar en blanco

| Día | Actividad | Tiempo |
|-----|-----------|--------|
| 1 | Módulos 1–3 + 20 flashcards | 90 min |
| 2 | Módulos 4–6 + quiz | 90 min |
| 3 | Módulos 7–8 + video de tus temas | 90 min |
| 4 | Módulos 9–10 + pipeline | 90 min |
| 5 | Módulo 13 (Itinerario) + comandos de la demo | 90 min |
| 6 | Simulacro de examen + 20 preguntas aleatorias | 90 min |
| 7 | Ensayo de 20 min, grabación, revisión y ajuste | 90 min |

Reglas de estudio:

- **Recuerdo activo:** cierra el curso y explica el concepto en voz alta.
- **Teach-back:** explícalo como si el profesor no supiera nada.
- **Espaciado:** repite las flashcards de días anteriores 10 minutos al inicio.
- **No memorices frases:** memoriza la estructura (problema → concepto → ejemplo → cierre).
- **Ensaya con cronómetro:** 20 minutos exactos.

Criterios para considerarte listo:

- Examen final ≥ 85%.
- Explicar cada uno de los 10 temas en 2 minutos sin notas.
- Responder 18/20 preguntas aleatorias.
- Ensayo entre 18 y 22 minutos.
- Ejecutar la demo de pruebas sin mirar el guion.

---

## 12. Solución de problemas

| Síntoma | Causa probable | Solución |
|---------|----------------|----------|
| `eventlet` falla al instalar | Python demasiado nuevo | Usa Python 3.12; `pip install "eventlet>=0.36,<0.39"` |
| `pytest` no encuentra tests | Estás en otra carpeta o falta `pytest.ini` | Ejecuta desde la raíz; revisa `testpaths = tests` |
| `pytest` intenta correr Playwright | `playwright/tests` está dentro del árbol | `norecursedirs = playwright` o ejecuta `pytest tests/` |
| MySQL rechaza la conexión | Servidor apagado o puerto distinto | `brew services start mysql`; `nc -z 127.0.0.1 3306` |
| `Access denied` en tests | Credenciales de `.env` incorrectas | Ajusta `DB_USER`/`DB_PASSWORD`; prueba `mysql -u root -p` |
| `CREATE DATABASE` denegado | Usuario sin permisos | Usa root en local o concede `CREATE`/`DROP` |
| Playwright no abre el navegador | Navegador no instalado | `python -m playwright install chromium` |
| `say` no tiene voz en español | Voces no descargadas | Ajustes → Accesibilidad → Voces → Español |
| `edge-tts` falla | Sin internet o servicio caído | Usa `say` en macOS |
| `ffmpeg` no existe | No instalado | `brew install ffmpeg` |
| Video pesa >100 MB | Bitrate alto | Usa 720p, CRF 26, o entrega por Drive/Git LFS |
| GitHub rechaza el push | Archivo >100 MB | No subas el MP4; agrega `video/*.mp4` a `.gitignore` |
| Actions falla en E2E | Falta importar las BDs reales | Ejecuta los `mysql < *.sql` antes de Playwright |
| Actions falla en tests | `conftest` no puede crear `*_test` | Revisa `DB_*` y el healthcheck de MySQL |

---

## 13. Checklist final

- [x] Python, `ffmpeg`, MySQL y `venv` funcionando. (Se usó Python 3.15.2, ffmpeg 7.0
  estático vía `static-ffmpeg` y MariaDB 10.4 de XAMPP: no había Homebrew ni sudo.)
- [x] `.env` creado y BDs reales importadas.
- [x] Skills MIT instaladas en `.opencode/skills/` (`book-to-course`, `video-director`).
- [x] `docs/exposicion/fuente/CURSO.md` con los 15 módulos.
- [x] `docs/exposicion/fuente/video.json` con 12 capítulos.
- [x] `curso/index.html` y `curso/index-single.html` funcionando offline (generados con
  `scripts/expo/generar_curso.py`, plan B §7.3).
- [x] `video/historia.mp4`: historia cinematográfica de 10 escenas (~7 min) con voz,
  subtítulos y capítulos, y `video/exposicion.mp4` como versión larga de estudio (26,4 min).
- [x] `video/index.html` y `video/historia.html` como reproductores con repaso por capítulo.
- [x] `GUION_EXPOSICION.md` de 20 minutos.
- [x] `EVALUACION_SECCION.md` con 30 preguntas y clave.
- [x] `PREGUNTAS_DEFENSA.md` con 40 preguntas.
- [x] `pytest -q` verde contra `*_test` (652 passed).
- [x] Cobertura (52,75 %), `ruff`, `pip-audit` y `bandit` ejecutados y documentados.
- [x] Playwright E2E ejecutado (7 passed, 1 skipped).
- [ ] `.github/workflows/ci.yml` ejecutado en GitHub Actions (no se hizo push).
- [ ] Demo rojo → verde documentada (no se hizo push).
- [x] Evidencias en `docs/exposicion/evidencias/` (30 verificaciones OK, 0 fallos).
- [ ] Ensayo de 20 minutos dentro de tiempo (tarea personal).
- [ ] Examen final ≥ 85 % (tarea personal).
- [x] MP4 **no** commiteado (`video/*.mp4` está en `.gitignore`).

---

## 14. Prompt final para el agente en la Mac

Copia y pega esto en opencode/Claude Code dentro del repo:

```text
Ejecuta EJECUTAR_EN_MAC.md de principio a fin. Sigue las fases en orden, crea todos
los archivos y scripts que falten, instala lo necesario y no me pidas confirmación
salvo para decisiones destructivas. Usa Python 3.12, MySQL local y las skills MIT.

Al terminar, entrégame:
1. La ruta del curso HTML y cómo abrirlo.
2. La ruta del video MP4 y su duración.
3. El guion de 20 minutos.
4. La evaluación con clave.
5. El resultado de pytest, cobertura, E2E y CI.
6. Las evidencias en docs/exposicion/evidencias/.

No commitees ni hagas push sin pedírmelo. No subas el MP4 si supera 100 MB.
```

---

## 15. Archivos de soporte ya creados

Estos archivos ya existen en el repo local. Si copias la carpeta completa a la Mac, no tienes
que crearlos. Si solo copias este `.md`, pídele al agente que los reconstruya con las
especificaciones de este documento.

| Archivo | Para qué sirve |
|---|---|
| `requirements-dev.txt` | pytest, cobertura, ruff, pip-audit, bandit, cryptography, edge-tts |
| `pytest.ini` | Evita que `pytest` desde la raíz recoja los E2E de `playwright/` |
| `scripts/ci_local.sh` | Pipeline local: tests, cobertura, lint, seguridad, E2E, verificación |
| `scripts/expo/video_pipeline.py` | Genera audio, slides, segmentos, subtítulos, capítulos y MP4 |
| `scripts/expo/verificar_assets.py` | Verifica curso, video, documentos y CI |
| `.github/workflows/ci.yml` | CI real con MySQL, tests, cobertura y E2E |
| `docs/exposicion/fuente/video.ejemplo.json` | Ejemplo corto para probar el pipeline de video |
| `playwright/conftest.py` | Ya usa `sys.executable` para funcionar en Mac y en CI |

> Nada de esto se ha commiteado ni subido a GitHub. Cuando quieras, pídeme que prepare el
> commit y el push (sin secretos y sin el MP4 si supera 100 MB).

### Si solo tienes el `.md` en la Mac

Ejecuta el prompt final y añade esta instrucción:

```text
Antes de generar el curso y el video, crea los archivos de soporte que faltan:
requirements-dev.txt, pytest.ini, scripts/ci_local.sh, scripts/expo/video_pipeline.py,
scripts/expo/verificar_assets.py y .github/workflows/ci.yml. Usa como especificación
las secciones 8.3, 9.3, 9.4 y 15 de este documento. Verifica que
`python -m py_compile scripts/expo/video_pipeline.py` no falle.
```

