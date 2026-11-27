"""Fixtures de pytest para Itinerario.

Regla dura: los tests corren SOLO contra las BDs ``*_test``, clonadas desde los
``.sql`` de la raíz. Nunca tocan ``estadio_db`` ni ``seguridad`` reales.

Los marcadores se asignan por carpeta (ver ``pytest_collection_modifyitems``),
así que no hace falta decorar cada test. Los unitarios puros no piden la app ni
la clonación de bases; el resto sí.
"""
import os
import re
import sys
import urllib.request
import uuid
from pathlib import Path

import pymysql
import pytest
from pymysql.constants import CLIENT
from pymysql.cursors import DictCursor

ROOT = Path(__file__).resolve().parent.parent
TEST_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TEST_DIR))

# nombre original -> nombre de prueba (solo esquemas clonados)
TEST_DBS = {'estadio_db': 'estadio_db_test', 'seguridad': 'seguridad_test'}

# Hay consultas de la app que escriben el esquema "seguridad." de forma
# explícita (JOIN seguridad.usuarios...). En tests se reescriben para que
# apunten a seguridad_test y nunca lean la BD real.
_RE_ESQUEMA = re.compile(r'(?<![A-Za-z0-9_`])(?:`)?(estadio_db|seguridad)(?:`)?\.')

MARCAS_POR_CARPETA = {
    'unitarias': ('unit',),
    'integracion': ('integration', 'db'),
    'backend': ('api', 'db'),
    'humo': ('smoke', 'db'),
    'interfaz': ('ui',),
    'aceptacion': ('acceptance', 'db'),
}

# La interfaz real necesita un servidor y navegador; se activa con E2E=1.
E2E_ACTIVO = os.getenv('E2E') == '1'
collect_ignore_glob = [] if E2E_ACTIVO else ['interfaz/test_*.py']


def pytest_collection_modifyitems(config, items):
    """Marca cada test según la carpeta en la que vive."""
    for item in items:
        partes = Path(str(item.fspath)).parts
        for carpeta, marcas in MARCAS_POR_CARPETA.items():
            if carpeta in partes:
                for marca in marcas:
                    item.add_marker(getattr(pytest.mark, marca))
                break


def _redirigir_esquemas(sql):
    if not sql or not isinstance(sql, str):
        return sql
    return _RE_ESQUEMA.sub(lambda m: f'{m.group(1)}_test.', sql)


class _DictCursorTest(DictCursor):
    """Cursor que redirige cualquier referencia a los esquemas reales."""

    def execute(self, query, args=None):
        return super().execute(_redirigir_esquemas(query), args)

    def executemany(self, query, args):
        return super().executemany(_redirigir_esquemas(query), args)


# dumps de respaldo si el .sql de la raíz viene vacío
DUMPS_RESERVA = {
    'estadio_db.sql': ROOT / 'Docss' / 'estadio_db.sql',
    'seguridad.sql': ROOT / 'Docss' / 'seguridad.sql',
}


def _creds():
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'charset': 'utf8mb4',
    }


def _ruta_dump(archivo):
    ruta = ROOT / archivo
    if ruta.exists() and ruta.stat().st_size > 100:
        return ruta
    return DUMPS_RESERVA[archivo]


def _aplicar_dump(conn, archivo):
    """Aplica un .sql de la raíz sobre la BD de prueba.

    Los dumps traen CREATE DATABASE / USE con los nombres reales; se renombra
    únicamente esos tokens backtick-eados para redirigir todo al *_test.
    """
    sql = _ruta_dump(archivo).read_text(encoding='utf-8')
    sql = re.sub(r'`(estadio_db|seguridad)`', r'`\1_test`', sql)
    with conn.cursor() as cur:
        cur.execute(sql)  # requiere MULTI_STATEMENTS en la conexión
        while cur.nextset():
            pass


@pytest.fixture(scope='session')
def bases_de_prueba():
    """Recrea las bases de prueba una sola vez por sesión.

    No es ``autouse``: los unitarios puros y las pruebas de interfaz no deben
    pagar el costo de clonar MySQL si no lo necesitan.
    """
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    conn = pymysql.connect(client_flag=CLIENT.MULTI_STATEMENTS, **_creds())
    try:
        with conn.cursor() as cur:
            for test in TEST_DBS.values():
                cur.execute(f'DROP DATABASE IF EXISTS `{test}`')
                cur.execute(f'CREATE DATABASE `{test}` DEFAULT CHARACTER SET utf8mb4')
        _aplicar_dump(conn, 'estadio_db.sql')
        _aplicar_dump(conn, 'seguridad.sql')
    finally:
        conn.close()
    yield


@pytest.fixture()
def app(monkeypatch, bases_de_prueba):
    # apunta la config a las BDs de prueba ANTES de crear la app.
    # monkeypatch.setitem restaura la config real al terminar cada test.
    from app import config
    for origen, test in TEST_DBS.items():
        monkeypatch.setitem(config.DATABASE_CONFIG[origen], 'database', test)
        # permite Database.get_connection('estadio_db_test') además del
        # nombre lógico 'estadio_db'; ambas conexiones caen en la BD de prueba.
        monkeypatch.setitem(
            config.DATABASE_CONFIG, test, {**config.DATABASE_CONFIG[origen], 'database': test}
        )
    monkeypatch.setenv('SECRET_KEY', 'clave-de-test')

    # redirige también las consultas que nombran el esquema de forma explícita
    import app.database as database
    monkeypatch.setattr(database, 'DictCursor', _DictCursorTest)

    # nunca enviar correos reales
    from app.helpers import email_service
    from app.controller import auth_controller
    monkeypatch.setattr(email_service, 'enviar_email_recuperacion', lambda *a, **k: True)
    monkeypatch.setattr(auth_controller, 'enviar_email_recuperacion', lambda *a, **k: True)

    from app import create_app
    application = create_app()
    application.config['TESTING'] = True
    application.config['WTF_CSRF_ENABLED'] = False

    # verificación dura: cada conexión debe estar en su BD *_test
    with application.app_context():
        for origen, test in TEST_DBS.items():
            with database.Database.get_connection(origen).cursor() as cur:
                cur.execute('SELECT DATABASE() AS db')
                actual = cur.fetchone()['db']
            assert actual == test, f'{origen} apunta a {actual}, se esperaba {test}'

    yield application


@pytest.fixture(autouse=True)
def _contexto(request):
    """Empuja un app context para las llamadas directas a modelos.

    Los tests unitarios y de interfaz no lo necesitan: así ``-m unit`` corre
    sin MySQL y Playwright no levanta Flask por debajo.
    """
    if request.node.get_closest_marker('unit') or request.node.get_closest_marker('ui'):
        yield
        return
    application = request.getfixturevalue('app')
    with application.app_context():
        yield


@pytest.fixture(autouse=True)
def _limpiar_show_en_vivo(request):
    """Deja el módulo EN VIVO en reposo antes y después de cada prueba.

    Las pruebas comparten las bases de la sesión; sin esta limpieza un show
    iniciado por un caso deja ``en_vivo`` al siguiente y lo hace fallar por
    una razón que no tiene que ver con lo que está probando.
    """
    archivo = Path(str(request.fspath)).name.lower()
    if (request.node.get_closest_marker('unit')
            or ('en_vivo' not in archivo and 'envivo' not in archivo)):
        yield
        return

    application = request.getfixturevalue('app')
    from app.database import Database

    def _limpiar():
        with application.app_context():
            db = Database.get_connection('estadio_db')
            with db.cursor() as cur:
                cur.execute(
                    "UPDATE elementos_guion SET estado = 'pendiente', "
                    "inicio_curso = NULL WHERE estado <> 'pendiente'"
                )
                cur.execute(
                    "UPDATE guiones SET estado = 'borrador', inicio_show = NULL "
                    "WHERE estado = 'en_vivo'"
                )
            db.commit()

    _limpiar()
    yield
    _limpiar()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    """Conexión al esquema de negocio de prueba."""
    from app.database import Database
    return Database.get_connection('estadio_db')


@pytest.fixture()
def seguridad_db(app):
    """Conexión al esquema de seguridad de prueba."""
    from app.database import Database
    return Database.get_connection('seguridad')


@pytest.fixture()
def crear_guion(app):
    """Crea un guion mínimo y devuelve su id.

    Se usa en las pruebas de guion y EN VIVO que necesitan un registro real
    sin pasar por las rutas. El estado por defecto es ``borrador``; las
    pruebas que necesitan publicarlo lo indican con ``estado='publicado'``.
    """
    from datetime import date
    from app.model.guion_model import GuionModel

    def _crear(nombre=None, estado=None, fecha=None, tiempo_inning=120):
        nombre = nombre or f'Guion {uuid.uuid4().hex[:8]}'
        modelo = GuionModel()
        guion_id = modelo.registrar({
            'nombre': nombre,
            'tiempo_inning': tiempo_inning,
            'fecha': fecha or date.today(),
        })
        assert guion_id, 'No se pudo registrar el guion de prueba'
        if estado:
            modelo.modificar(guion_id, {'estado': estado})
        return guion_id
    return _crear


@pytest.fixture()
def crear_guion_completo(app, crear_guion):
    """Guion publicado con dos bloques pregame y dos jugadas de inning."""
    from datetime import time
    from app.model.guion_model import ElementoGuionModel

    def _crear(nombre=None, estado='publicado'):
        guion_id = crear_guion(nombre=nombre, estado=estado)
        elementos = [
            dict(tipo='pregame', contenido='Himno nacional', hora=time(18, 0),
                 inning=None, medio=None, orden=1),
            dict(tipo='pregame', contenido='Presentación de patrocinadores',
                 hora=time(18, 10), inning=None, medio=None, orden=2),
            dict(tipo='game', contenido='Primer lanzamiento', hora=None,
                 inning=1, medio='inicio', orden=3),
            dict(tipo='game', contenido='Cierre del inning', hora=None,
                 inning=1, medio='fin', orden=4),
        ]
        for datos in elementos:
            modelo = ElementoGuionModel()
            modelo.set_guion_id(guion_id)
            modelo.set_tipo(datos['tipo'])
            modelo.set_contenido(datos['contenido'])
            modelo.set_hora(datos['hora'])
            modelo.set_inning(datos['inning'])
            modelo.set_medio_inning(datos['medio'])
            modelo.set_duracion_estimada(120)
            modelo.set_encargado('Keiver')
            modelo.set_orden(datos['orden'])
            assert modelo.confirmar_registro(), 'No se pudo crear el elemento del guion'
        return guion_id
    return _crear


@pytest.fixture()
def crear_usuario(app):
    """Crea usuarios directamente en seguridad_test."""
    def _crear(rol='Superadmin', activo=True, password='Clave1234'):
        from werkzeug.security import generate_password_hash
        from app.model.auth_model import UsuarioModel
        email = f'test_{uuid.uuid4().hex[:8]}@prueba.com'
        usuario = UsuarioModel().registrar({
            'nombre': 'Usuario Prueba',
            'email': email,
            'password_hash': generate_password_hash(password),
            'cedula': uuid.uuid4().hex[:10],
            'rol': rol,
        })
        assert usuario is not None, 'No se pudo registrar el usuario de prueba'
        if not activo:
            UsuarioModel().modificar(usuario.id, {'activo': 0})
            usuario = UsuarioModel().obtener_por_id(usuario.id)
        usuario._password = password
        return usuario
    return _crear


@pytest.fixture()
def login(client):
    """Login completo; funciona con el CAPTCHA activo o desactivado."""
    def _login(usuario, next_page=None, captcha='ABCD'):
        with client.session_transaction() as s:
            s['captcha_code'] = captcha
        url = '/auth/login'
        if next_page:
            url += f'?next={next_page}'
        return client.post(url, data={
            'email': usuario.email,
            'password': getattr(usuario, '_password', ''),
            'captcha_text': captcha,
        })
    return _login


@pytest.fixture()
def superadmin(client, crear_usuario, login):
    """Cliente con sesión iniciada como Superadmin."""
    usuario = crear_usuario(rol='Superadmin')
    login(usuario)
    return usuario


# ---------------------------------------------------------------------------
# Fixtures de interfaz (Playwright)
# ---------------------------------------------------------------------------

@pytest.fixture(scope='session')
def base_url():
    url = os.getenv('E2E_BASE_URL', 'http://127.0.0.1:5002')
    try:
        urllib.request.urlopen(f'{url}/auth/login', timeout=5)
    except (OSError, ValueError):
        pytest.skip(f'Servidor no disponible en {url}; arranca run.py o ci_local.sh')
    return url


def _conectar_test(schema):
    return pymysql.connect(
        database=TEST_DBS[schema],
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        charset='utf8mb4',
        autocommit=True,
    )


@pytest.fixture(scope='session')
def e2e_credenciales(bases_de_prueba):
    """Usuario real de la BD de prueba, sin depender del ``.env``."""
    email = os.getenv('E2E_EMAIL')
    password = os.getenv('E2E_PASSWORD')
    if email and password:
        return {'email': email, 'password': password}

    from werkzeug.security import generate_password_hash
    email = f'e2e_{uuid.uuid4().hex[:8]}@prueba.com'
    password = 'Clave1234'
    conn = _conectar_test('seguridad')
    try:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO usuarios
                   (nombre, email, password_hash, cedula, rol, departamento, activo,
                    fecha_registro)
                   VALUES (%s, %s, %s, %s, 'Superadmin', 'Medios', 1, NOW())""",
                ('Usuario E2E', email, generate_password_hash(password),
                 uuid.uuid4().hex[:10]),
            )
    finally:
        conn.close()
    return {'email': email, 'password': password}


@pytest.fixture(scope='session')
def credenciales(e2e_credenciales):
    """Compatibilidad con las pruebas que esperan (email, password)."""
    return e2e_credenciales['email'], e2e_credenciales['password']


@pytest.fixture(scope='session')
def servidor(base_url):
    return {'url': base_url}


@pytest.fixture()
def crear_usuario_e2e():
    """Crea actores en ``seguridad_test`` para los flujos multi-rol."""
    creados = []

    def _crear(rol='Usuario', nombre='Usuario E2E'):
        from werkzeug.security import generate_password_hash
        email = f'{rol.lower()}_{uuid.uuid4().hex[:8]}@prueba.com'
        password = 'Clave1234'
        conn = _conectar_test('seguridad')
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO usuarios
                       (nombre, email, password_hash, cedula, rol, departamento,
                        activo, fecha_registro)
                       VALUES (%s, %s, %s, %s, %s, 'Medios', 1, NOW())""",
                    (nombre, email, generate_password_hash(password),
                     uuid.uuid4().hex[:10], rol),
                )
                id_usuario = cur.lastrowid
        finally:
            conn.close()
        creados.append(id_usuario)
        return {
            'id': id_usuario,
            'email': email,
            'password': password,
            'rol': rol,
            'nombre': nombre,
        }

    yield _crear


def _login_en_contexto(context, base_url, usuario):
    page = context.new_page()
    page.goto(f'{base_url}/auth/login')
    tiles = page.locator('.captcha-tile')
    if tiles.count():
        codigo = ''.join((t.text_content() or '').strip() for t in tiles.all())
        page.fill('#captcha_text', codigo)
    page.fill('#email', usuario['email'])
    page.fill('#password', usuario['password'])
    page.click('#btnLogin')
    page.wait_for_url(re.compile(r'/dashboard'), timeout=30_000)
    page.close()


@pytest.fixture()
def autenticar_contexto(base_url):
    def _autenticar(context, usuario):
        _login_en_contexto(context, base_url, usuario)
    return _autenticar
