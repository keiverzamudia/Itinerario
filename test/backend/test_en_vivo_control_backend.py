"""EV-API — Pruebas de las rutas HTTP del módulo En Vivo.

Caja negra sobre el contrato real:
- Acceso: anónimo, sin permiso, espectador (``envivo.view``) y operador
  (``envivo.control``).
- Comandos del show: iniciar, finalizar, sincronizar.
- JSON: ``/api/estado-actual`` y ``/api/guiones-por-fecha``.
- Robustez: POST sin JSON, estados inválidos e ids inexistentes no dan 500.
- CSRF: el fetch de ``vivo.html`` debe enviar ``X-CSRFToken``.
"""

import re
import uuid
from datetime import date

import pytest

from app.database import Database

pytestmark = [pytest.mark.api, pytest.mark.db]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _db(esquema='estadio_db'):
    return Database.get_connection(esquema)


def _ids(guion_id):
    with _db().cursor() as cur:
        cur.execute(
            'SELECT id FROM elementos_guion WHERE guion_id = %s ORDER BY orden',
            (guion_id,),
        )
        return [fila['id'] for fila in cur.fetchall()]


def _estado(guion_id):
    with _db().cursor() as cur:
        cur.execute('SELECT estado, inicio_show FROM guiones WHERE id = %s', (guion_id,))
        return cur.fetchone()


def _estado_elemento(elemento_id):
    with _db().cursor() as cur:
        cur.execute('SELECT estado FROM elementos_guion WHERE id = %s', (elemento_id,))
        return cur.fetchone()['estado']


def _dar_permiso(usuario, codigo):
    with _db('seguridad').cursor() as cur:
        cur.execute('SELECT id FROM permisos WHERE codigo = %s', (codigo,))
        permiso_id = cur.fetchone()['id']
        cur.execute(
            'INSERT INTO usuario_permiso (usuario_id, permiso_id, fecha_asignacion) '
            'VALUES (%s, %s, NOW())',
            (usuario.id, permiso_id),
        )


# ---------------------------------------------------------------------------
# EV-API-01 .. EV-API-08 — acceso y permisos
# ---------------------------------------------------------------------------

def test_anonimo_get_redirige_al_login(client):
    """EV-API-01: el índice no es público."""
    respuesta = client.get('/en-vivo/')
    assert respuesta.status_code == 302
    assert '/auth/login' in respuesta.headers['Location']


def test_anonimo_post_devuelve_401(client):
    """EV-API-02: un POST anónimo no se redirige como si fuera GET."""
    respuesta = client.post('/en-vivo/api/sincronizar/1', json={'estados': []})
    assert respuesta.status_code == 401
    assert respuesta.get_json()['error'] == 'No autenticado'


def test_usuario_sin_permiso_get_vuelve_al_dashboard(client, crear_usuario, login):
    """EV-API-03: sin ``envivo.view`` no se entra."""
    usuario = crear_usuario(rol='SinPermisos')
    login(usuario)

    respuesta = client.get('/en-vivo/')
    assert respuesta.status_code == 302
    assert '/dashboard' in respuesta.headers['Location']


def test_usuario_sin_permiso_post_devuelve_403(client, crear_usuario, login):
    """EV-API-04: sin permiso la escritura se rechaza en el servidor."""
    usuario = crear_usuario(rol='SinPermisos')
    login(usuario)

    respuesta = client.post(
        '/en-vivo/api/sincronizar/1', json={'estados': []},
    )
    assert respuesta.status_code == 403


def test_espectador_puede_ver_el_indice(client, crear_usuario, login):
    """EV-API-05: ``envivo.view`` alcanza para leer."""
    usuario = crear_usuario(rol='SoloVerEnVivo')
    _dar_permiso(usuario, 'envivo.view')
    login(usuario)

    assert client.get('/en-vivo/').status_code == 200


def test_espectador_no_puede_operar(client, crear_usuario, login):
    """EV-API-06: sin ``envivo.control`` el POST de sincronizar da 403."""
    usuario = crear_usuario(rol='SoloVerEnVivo')
    _dar_permiso(usuario, 'envivo.view')
    login(usuario)

    respuesta = client.post(
        '/en-vivo/api/sincronizar/1',
        json={'estados': [{'id': 1, 'estado': 'completado'}]},
    )
    assert respuesta.status_code == 403


def test_operador_con_control_puede_operar(
    client, crear_usuario, login, crear_guion_completo,
):
    """EV-API-07: ``envivo.control`` habilita iniciar y sincronizar."""
    guion_id = crear_guion_completo(nombre=f'Operador {uuid.uuid4().hex[:6]}')
    usuario = crear_usuario(rol='OperadorEnVivo')
    _dar_permiso(usuario, 'envivo.view')
    _dar_permiso(usuario, 'envivo.control')
    login(usuario)

    assert client.get(f'/en-vivo/iniciar/{guion_id}').status_code == 302
    respuesta = client.post(
        f'/en-vivo/api/sincronizar/{guion_id}',
        json={'estados': [{'id': _ids(guion_id)[0], 'estado': 'completado'}]},
    )
    assert respuesta.status_code == 200


def test_superadmin_entra_al_indice(client, superadmin):
    """EV-API-08: el rol máximo ve el listado de guiones disponibles."""
    respuesta = client.get('/en-vivo/')
    assert respuesta.status_code == 200
    assert 'en-vivo' in respuesta.get_data(as_text=True).lower()


# ---------------------------------------------------------------------------
# EV-API-09 .. EV-API-15 — iniciar, ver y finalizar
# ---------------------------------------------------------------------------

def test_iniciar_guion_redirige_a_la_vista(client, superadmin, crear_guion_completo):
    """EV-API-09: iniciar deja el guion en vivo y el primero en curso."""
    guion_id = crear_guion_completo(nombre=f'Iniciar Ruta {uuid.uuid4().hex[:6]}')

    respuesta = client.get(f'/en-vivo/iniciar/{guion_id}')
    assert respuesta.status_code == 302
    assert f'/en-vivo/{guion_id}' in respuesta.headers['Location']

    assert _estado(guion_id)['estado'] == 'en_vivo'
    assert _estado_elemento(_ids(guion_id)[0]) == 'en_curso'


def test_no_se_puede_iniciar_un_segundo_guion(
    client, superadmin, crear_guion_completo,
):
    """EV-API-10: la regla de un solo show se aplica también en la ruta."""
    primero = crear_guion_completo(nombre=f'Primero {uuid.uuid4().hex[:6]}')
    segundo = crear_guion_completo(nombre=f'Segundo {uuid.uuid4().hex[:6]}')

    client.get(f'/en-vivo/iniciar/{primero}')
    respuesta = client.get(f'/en-vivo/iniciar/{segundo}', follow_redirects=True)

    assert 'Ya hay un guion en vivo' in respuesta.get_data(as_text=True)
    assert _estado(primero)['estado'] == 'en_vivo'
    assert _estado(segundo)['estado'] == 'publicado'


def test_ver_guion_no_en_vivo_redirige(client, superadmin, crear_guion):
    """EV-API-11: no se muestra la vista de un guion que no está en vivo."""
    guion_id = crear_guion(nombre=f'No Vivo API {uuid.uuid4().hex[:6]}')
    respuesta = client.get(f'/en-vivo/{guion_id}')

    assert respuesta.status_code == 302
    assert '/en-vivo/' in respuesta.headers['Location']


def test_ver_guion_en_vivo_responde_200(client, superadmin, crear_guion_completo):
    """EV-API-12: con el show iniciado, la vista carga."""
    guion_id = crear_guion_completo(nombre=f'Ver Vivo {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')

    respuesta = client.get(f'/en-vivo/{guion_id}')
    assert respuesta.status_code == 200
    assert 'EN VIVO' in respuesta.get_data(as_text=True)


def test_finalizar_guion_redirige_y_cierra(client, superadmin, crear_guion_completo):
    """EV-API-13: finalizar cierra el show y limpia los relojes."""
    guion_id = crear_guion_completo(nombre=f'Finalizar API {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')

    respuesta = client.get(f'/en-vivo/finalizar/{guion_id}')
    assert respuesta.status_code == 302
    assert '/en-vivo/' in respuesta.headers['Location']

    fila = _estado(guion_id)
    assert fila['estado'] == 'finalizado'
    assert fila['inicio_show'] is None

    with _db().cursor() as cur:
        cur.execute(
            'SELECT COUNT(*) t FROM elementos_guion '
            'WHERE guion_id = %s AND inicio_curso IS NOT NULL',
            (guion_id,),
        )
        assert cur.fetchone()['t'] == 0


def test_despues_de_finalizar_la_vista_redirige(
    client, superadmin, crear_guion_completo,
):
    """EV-API-14: un show finalizado ya no se puede ver como en vivo."""
    guion_id = crear_guion_completo(nombre=f'Post Final {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')
    client.get(f'/en-vivo/finalizar/{guion_id}')

    assert client.get(f'/en-vivo/{guion_id}').status_code == 302


def test_indice_marca_si_hay_show_en_vivo(client, superadmin, crear_guion_completo):
    """EV-API-15: la portada sabe si ya hay un guion en vivo."""
    guion_id = crear_guion_completo(nombre=f'Indice Vivo {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')

    html = client.get('/en-vivo/').get_data(as_text=True)
    assert 'EN VIVO' in html or 'en_vivo' in html


# ---------------------------------------------------------------------------
# EV-API-16 .. EV-API-22 — API JSON
# ---------------------------------------------------------------------------

def test_estado_actual_contrato_json(client, superadmin, crear_guion_completo):
    """EV-API-16: guion_id, servidor_ahora y estados con inicio_curso."""
    guion_id = crear_guion_completo(nombre=f'API Estado {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')

    respuesta = client.get(f'/en-vivo/api/estado-actual/{guion_id}')
    datos = respuesta.get_json()

    assert respuesta.status_code == 200
    assert datos['guion_id'] == guion_id
    assert isinstance(datos['servidor_ahora'], int)
    assert isinstance(datos['estados'], list)
    assert all({'id', 'estado', 'inicio_curso'} <= set(e) for e in datos['estados'])
    activos = [e for e in datos['estados'] if e['estado'] == 'en_curso']
    assert len(activos) == 1 and isinstance(activos[0]['inicio_curso'], int)


def test_sincronizar_estado_valido(client, superadmin, crear_guion_completo):
    """EV-API-17: el POST responde ``success`` y persiste el estado."""
    guion_id = crear_guion_completo(nombre=f'API Sync {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')
    primero = _ids(guion_id)[0]

    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': primero, 'estado': 'completado', 'accion': 'completar'},
    ]})

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {'success': True}
    assert _estado_elemento(primero) == 'completado'


def test_sincronizar_estado_invalido_no_cambia_nada(
    client, superadmin, crear_guion_completo,
):
    """EV-API-18: el contrato rechaza estados fuera del enum."""
    guion_id = crear_guion_completo(nombre=f'API Hack {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')
    primero = _ids(guion_id)[0]

    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': primero, 'estado': 'inventado'},
    ]})
    assert respuesta.status_code == 200
    assert _estado_elemento(primero) == 'en_curso'


def test_sincronizar_sin_json_no_devuelve_500(
    client, superadmin, crear_guion_completo,
):
    """EV-API-19: un cuerpo vacío se rechaza de forma controlada."""
    guion_id = crear_guion_completo(nombre=f'API Vacio {uuid.uuid4().hex[:6]}')
    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}')
    assert respuesta.status_code < 500


def test_sincronizar_id_inexistente_no_rompe(
    client, superadmin, crear_guion_completo,
):
    """EV-API-20: un elemento que no existe se ignora."""
    guion_id = crear_guion_completo(nombre=f'API Fantasma {uuid.uuid4().hex[:6]}')
    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': 99_999_999, 'estado': 'completado'},
    ]})

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {'success': True}


def test_guiones_por_fecha_contrato(client, superadmin, crear_guion_completo):
    """EV-API-21: fecha válida, inválida y ausente."""
    guion_id = crear_guion_completo(nombre=f'API Fecha {uuid.uuid4().hex[:6]}')

    valida = client.post(
        '/en-vivo/api/guiones-por-fecha', json={'fecha': date.today().isoformat()},
    )
    assert valida.status_code == 200
    assert guion_id in [g['id'] for g in valida.get_json()['guiones']]

    invalida = client.post('/en-vivo/api/guiones-por-fecha', json={'fecha': '31/12/2026'})
    assert invalida.get_json() == {'guiones': []}

    ausente = client.post('/en-vivo/api/guiones-por-fecha', json={})
    assert ausente.get_json() == {'guiones': []}


def test_log_con_los_tres_filtros(client, superadmin, crear_guion_completo):
    """EV-API-22: la bitácora del show responde a todos/acciones/eventos."""
    guion_id = crear_guion_completo(nombre=f'API Log {uuid.uuid4().hex[:6]}')
    client.get(f'/en-vivo/iniciar/{guion_id}')

    for filtro in ('todos', 'acciones', 'eventos'):
        respuesta = client.get(f'/en-vivo/log/{guion_id}?filtro={filtro}')
        assert respuesta.status_code == 200
        assert 'Error interno' not in respuesta.get_data(as_text=True)


# ---------------------------------------------------------------------------
# EV-API-23 — CSRF del fetch en vivo
# ---------------------------------------------------------------------------

def test_sincronizar_exige_csrf_en_una_app_real():
    """EV-API-23: sin ``X-CSRFToken`` el fetch recibe 400; con token pasa."""
    from app import create_app

    app_csrf = create_app()
    cliente = app_csrf.test_client()

    pagina = cliente.get('/auth/login')
    encontrado = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"', pagina.get_data(as_text=True),
    )
    assert encontrado, 'login.html debe exponer el token CSRF'

    sin_header = cliente.post('/en-vivo/api/sincronizar/1', json={'estados': []})
    assert sin_header.status_code == 400

    con_header = cliente.post(
        '/en-vivo/api/sincronizar/1',
        json={'estados': []},
        headers={'X-CSRFToken': encontrado.group(1)},
    )
    assert con_header.status_code != 400
