"""EV-AT — Aceptación del módulo En Vivo.

Historias de negocio:
- El operador inicia el show, avanza, retrocede y finaliza.
- Solo puede existir un show en vivo a la vez.
- El espectador ve el show, pero el backend le impide operar.

Todo contra las bases de prueba.
"""

import uuid

import pytest

from app.database import Database

pytestmark = [pytest.mark.acceptance, pytest.mark.db]


def _db(esquema='estadio_db'):
    return Database.get_connection(esquema)


def _ids(guion_id):
    with _db().cursor() as cur:
        cur.execute(
            'SELECT id FROM elementos_guion WHERE guion_id = %s ORDER BY orden',
            (guion_id,),
        )
        return [fila['id'] for fila in cur.fetchall()]


def _estados(guion_id):
    with _db().cursor() as cur:
        cur.execute(
            'SELECT id, estado, inicio_curso FROM elementos_guion '
            'WHERE guion_id = %s ORDER BY orden',
            (guion_id,),
        )
        return {fila['id']: fila for fila in cur.fetchall()}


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
# EV-AT-01 — recorrido completo del show
# ---------------------------------------------------------------------------

def test_flujo_completo_del_show(client, superadmin, crear_guion_completo):
    """EV-AT-01: iniciar -> avanzar -> retroceder -> finalizar."""
    guion_id = crear_guion_completo(nombre=f'Show Aceptacion {uuid.uuid4().hex[:6]}')
    e1, e2, e3, e4 = _ids(guion_id)

    # 1. Iniciar desde la ruta real.
    inicio = client.get(f'/en-vivo/iniciar/{guion_id}')
    assert inicio.status_code == 302
    assert _estados(guion_id)[e1]['estado'] == 'en_curso'
    assert _estados(guion_id)[e1]['inicio_curso'] is not None

    # 2. La vista del operador carga con el show en vivo.
    vista = client.get(f'/en-vivo/{guion_id}')
    assert vista.status_code == 200
    html = vista.get_data(as_text=True)
    assert 'EN VIVO' in html
    assert 'data-puede-operar="1"' in html

    # 3. Avanzar un paso: e1 completado y e2 en curso.
    assert client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e1, 'estado': 'completado', 'accion': 'completar'},
        {'id': e2, 'estado': 'en_curso'},
    ]}).status_code == 200
    estados = _estados(guion_id)
    assert estados[e1]['estado'] == 'completado'
    assert estados[e2]['estado'] == 'en_curso'
    assert estados[e3]['estado'] == 'pendiente'
    assert estados[e4]['estado'] == 'pendiente'

    # 4. Retroceder: se marcó mal y todavía se debe ejecutar e1.
    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e1, 'estado': 'en_curso', 'accion': 'reiniciar'},
        {'id': e2, 'estado': 'pendiente', 'accion': 'reiniciar'},
    ]})
    estados = _estados(guion_id)
    assert estados[e1]['estado'] == 'en_curso'
    assert estados[e2]['estado'] == 'pendiente'
    assert sum(1 for e in estados.values() if e['estado'] == 'en_curso') == 1

    # 5. Finalizar: show cerrado, elementos pendientes y relojes limpios.
    assert client.get(f'/en-vivo/finalizar/{guion_id}').status_code == 302
    with _db().cursor() as cur:
        cur.execute('SELECT estado, inicio_show FROM guiones WHERE id = %s', (guion_id,))
        guion = cur.fetchone()
    assert guion['estado'] == 'finalizado'
    assert guion['inicio_show'] is None
    assert all(e['inicio_curso'] is None for e in _estados(guion_id).values())

    # 6. La bitácora del show conserva las acciones y los marcajes.
    with _db('seguridad').cursor() as cur:
        cur.execute(
            "SELECT nombre, COUNT(*) t FROM sincronizaciones "
            "WHERE guion_id = %s GROUP BY nombre",
            (guion_id,),
        )
        por_tipo = {fila['nombre']: fila['t'] for fila in cur.fetchall()}
    assert por_tipo.get('iniciar', 0) >= 1
    assert por_tipo.get('sincronizar', 0) >= 2
    assert por_tipo.get('finalizar', 0) >= 1


# ---------------------------------------------------------------------------
# EV-AT-02 — un solo show a la vez
# ---------------------------------------------------------------------------

def test_solo_puede_haber_un_show_en_vivo(client, superadmin, crear_guion_completo):
    """EV-AT-02: el segundo intento se rechaza y el primero sigue intacto."""
    primero = crear_guion_completo(nombre=f'Show Unico A {uuid.uuid4().hex[:6]}')
    segundo = crear_guion_completo(nombre=f'Show Unico B {uuid.uuid4().hex[:6]}')

    assert client.get(f'/en-vivo/iniciar/{primero}').status_code == 302
    assert client.get(f'/en-vivo/iniciar/{segundo}').status_code == 302

    with _db().cursor() as cur:
        cur.execute('SELECT estado FROM guiones WHERE id = %s', (primero,))
        assert cur.fetchone()['estado'] == 'en_vivo'
        cur.execute('SELECT estado FROM guiones WHERE id = %s', (segundo,))
        assert cur.fetchone()['estado'] == 'publicado'


# ---------------------------------------------------------------------------
# EV-AT-03 — el espectador no opera
# ---------------------------------------------------------------------------

def test_el_espectador_ve_pero_no_opera(
    app, client, superadmin, crear_usuario, crear_guion_completo,
):
    """EV-AT-03: con ``envivo.view`` la vista carga; el POST se rechaza."""
    guion_id = crear_guion_completo(nombre=f'Show Espectador {uuid.uuid4().hex[:6]}')
    assert client.get(f'/en-vivo/iniciar/{guion_id}').status_code == 302
    antes = _estados(guion_id)

    usuario = crear_usuario(rol='SoloVerAceptacion')
    _dar_permiso(usuario, 'envivo.view')

    from soporte_api import login_como
    espectador = login_como(app, usuario)

    vista = espectador.get(f'/en-vivo/{guion_id}')
    assert vista.status_code == 200
    assert 'data-puede-operar=""' in vista.get_data(as_text=True)

    ataque = espectador.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': _ids(guion_id)[0], 'estado': 'completado'},
    ]})
    assert ataque.status_code == 403
    assert _estados(guion_id) == antes
