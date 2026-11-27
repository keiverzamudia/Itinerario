"""EV-IT — Integración del módulo En Vivo contra MySQL de prueba.

Demuestra las reglas que solo se pueden verificar con base real:
- Un solo guion puede estar ``en_vivo`` a la vez.
- Al iniciar, el primer elemento pasa a ``en_curso`` y arranca su reloj.
- La secuencia ``pendiente -> en_curso -> completado`` se persiste sin saltos.
- El retroceso deja exactamente un elemento en curso y limpia relojes.
- Cada marcaje deja rastro en ``seguridad.sincronizaciones``.
- Finalizar cierra el show y deja todos los relojes en NULL.

Todo ocurre contra ``estadio_db_test`` / ``seguridad_test``.
"""

import time as time_module
import uuid
from datetime import date, time

import pytest

from app.database import Database
from app.model.en_vivo_model import EnVivoModel, SincronizacionModel
from app.model.guion_model import ElementoGuionModel, GuionModel

pytestmark = [pytest.mark.integration, pytest.mark.db]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _db(esquema='estadio_db'):
    return Database.get_connection(esquema)


def _iniciar(app, guion_id):
    with app.app_context():
        return EnVivoModel().iniciar(guion_id)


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


def _elemento(guion_id, *, tipo='pregame', contenido='Elemento',
              hora=time(18, 30), inning=None, medio=None, orden=1,
              duracion=60, encargado='Keiver'):
    modelo = ElementoGuionModel()
    modelo.set_guion_id(guion_id)
    modelo.set_tipo(tipo)
    modelo.set_contenido(contenido)
    modelo.set_hora(hora)
    modelo.set_inning(inning)
    modelo.set_medio_inning(medio)
    modelo.set_duracion_estimada(duracion)
    modelo.set_encargado(encargado)
    modelo.set_orden(orden)
    return modelo.confirmar_registro()


# ---------------------------------------------------------------------------
# EV-IT-01 .. EV-IT-04 — iniciar y finalizar
# ---------------------------------------------------------------------------

def test_iniciar_deja_el_primero_en_curso_y_arranca_relojes(
    app, crear_guion_completo,
):
    """EV-IT-01: iniciar marca el show, el primer elemento y su reloj."""
    guion_id = crear_guion_completo(nombre=f'En Vivo Inicio {uuid.uuid4().hex[:6]}')
    primer_id = _ids(guion_id)[0]

    assert _iniciar(app, guion_id) is True

    guion = GuionModel().obtener_por_id(guion_id)
    assert guion['estado'] == 'en_vivo'
    assert guion['inicio_show'] is not None

    estados = _estados(guion_id)
    assert estados[primer_id]['estado'] == 'en_curso'
    assert estados[primer_id]['inicio_curso'] is not None
    for eid, fila in estados.items():
        if eid != primer_id:
            assert fila['estado'] == 'pendiente'
            assert fila['inicio_curso'] is None


def test_no_se_puede_iniciar_dos_guiones_a_la_vez(app, crear_guion_completo):
    """EV-IT-02: el segundo show se rechaza y no altera al primero."""
    primero = crear_guion_completo(nombre=f'Show Uno {uuid.uuid4().hex[:6]}')
    segundo = crear_guion_completo(nombre=f'Show Dos {uuid.uuid4().hex[:6]}')

    assert _iniciar(app, primero) is True
    assert _iniciar(app, segundo) is False

    assert GuionModel().obtener_por_id(primero)['estado'] == 'en_vivo'
    assert GuionModel().obtener_por_id(segundo)['estado'] == 'publicado'


def test_finalizar_cierra_el_show_y_limpia_los_relojes(app, crear_guion_completo):
    """EV-IT-03: finalizar deja guion finalizado y elementos pendientes."""
    guion_id = crear_guion_completo(nombre=f'Show Final {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    with app.app_context():
        assert EnVivoModel().finalizar(guion_id) is True

    guion = GuionModel().obtener_por_id(guion_id)
    assert guion['estado'] == 'finalizado'
    assert guion['inicio_show'] is None

    for fila in _estados(guion_id).values():
        assert fila['estado'] == 'pendiente'
        assert fila['inicio_curso'] is None


def test_reiniciar_el_mismo_guion_despues_de_finalizar(app, crear_guion_completo):
    """EV-IT-04: un show finalizado se puede volver a iniciar."""
    guion_id = crear_guion_completo(nombre=f'Show Reuso {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    with app.app_context():
        assert EnVivoModel().finalizar(guion_id) is True
        assert EnVivoModel().iniciar(guion_id) is True

    assert GuionModel().obtener_por_id(guion_id)['estado'] == 'en_vivo'


# ---------------------------------------------------------------------------
# EV-IT-05 .. EV-IT-10 — vista y contrato del frontend
# ---------------------------------------------------------------------------

def test_vista_rechaza_guion_no_en_vivo(client, superadmin, crear_guion):
    """EV-IT-05: no se entra a la vista si el guion no está en vivo."""
    guion_id = crear_guion(nombre=f'No Vivo {uuid.uuid4().hex[:6]}')

    respuesta = client.get(f'/en-vivo/{guion_id}')
    assert respuesta.status_code == 302
    assert '/en-vivo/' in respuesta.headers['Location']


def test_vista_renderiza_el_contrato_del_frontend(
    client, app, superadmin, crear_guion_completo,
):
    """EV-IT-06: ``vivo.html`` expone los anclajes que usa el JS."""
    guion_id = crear_guion_completo(nombre=f'Vivo Contrato {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    respuesta = client.get(f'/en-vivo/{guion_id}')
    html = respuesta.get_data(as_text=True)

    for marcador in (
        'progresoFill', 'connChip', 'pendChip', 'filtroEncargado',
        'btnFinalizar', 'themeToggle', 'vivo-viewer-count',
    ):
        assert marcador in html, f'falta {marcador} en la vista'
    assert 'EN VIVO' in html
    assert 'Logo-blanco.png' in html
    assert 'data-duracion="120"' in html
    assert 'data-encargado="Keiver"' in html
    assert 'data-puede-operar="1"' in html
    assert 'en_curso' in html


def test_estado_actual_expone_relojes_del_servidor(
    client, app, superadmin, crear_guion_completo,
):
    """EV-IT-07: la API devuelve servidor_ahora y un solo inicio_curso."""
    guion_id = crear_guion_completo(nombre=f'Estado Actual {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    datos = client.get(f'/en-vivo/api/estado-actual/{guion_id}').get_json()

    assert datos['guion_id'] == guion_id
    assert isinstance(datos['servidor_ahora'], int)
    assert isinstance(datos['estados'], list)
    activos = [e for e in datos['estados'] if e['estado'] == 'en_curso']
    assert len(activos) == 1
    assert isinstance(activos[0]['inicio_curso'], int)
    for elemento in datos['estados']:
        if elemento['id'] != activos[0]['id']:
            assert elemento['inicio_curso'] is None


def test_la_vista_expone_los_relojes_al_template(
    client, app, superadmin, crear_guion_completo,
):
    """EV-IT-08: los data-attributes del show y de los elementos están."""
    guion_id = crear_guion_completo(nombre=f'Relojes Template {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    html = client.get(f'/en-vivo/{guion_id}').get_data(as_text=True)
    assert 'data-inicio-show="' in html
    assert 'data-servidor-ahora="' in html
    assert 'data-inicio="' in html
    assert 'showClockChip' in html and 'showClockTxt' in html


def test_log_del_show_responde(client, app, superadmin, crear_guion_completo):
    """EV-IT-09: la bitácora del show se puede consultar."""
    guion_id = crear_guion_completo(nombre=f'Log Show {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    respuesta = client.get(f'/en-vivo/log/{guion_id}')
    assert respuesta.status_code == 200
    assert 'Log Show' in respuesta.get_data(as_text=True)


def test_guiones_por_fecha_solo_publicados(
    client, superadmin, crear_guion_completo,
):
    """EV-IT-10: la API por fecha trae los guiones publicados de hoy."""
    guion_id = crear_guion_completo(nombre=f'Por Fecha {uuid.uuid4().hex[:6]}')

    respuesta = client.post(
        '/en-vivo/api/guiones-por-fecha',
        json={'fecha': date.today().isoformat()},
    )
    assert respuesta.status_code == 200
    ids = [g['id'] for g in respuesta.get_json()['guiones']]
    assert guion_id in ids

    invalida = client.post(
        '/en-vivo/api/guiones-por-fecha', json={'fecha': 'no-es-fecha'},
    )
    assert invalida.get_json() == {'guiones': []}


# ---------------------------------------------------------------------------
# EV-IT-11 .. EV-IT-16 — sincronización y secuencia
# ---------------------------------------------------------------------------

def test_sincronizar_persiste_estado_y_bitacora(
    client, app, superadmin, crear_guion_completo,
):
    """EV-IT-11: completar guarda el estado y registra el evento."""
    guion_id = crear_guion_completo(nombre=f'Sync Persiste {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True
    primero = _ids(guion_id)[0]

    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': primero, 'estado': 'completado', 'accion': 'completar'},
    ]})

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {'success': True}
    assert _estados(guion_id)[primero]['estado'] == 'completado'
    assert _estados(guion_id)[primero]['inicio_curso'] is None

    with _db('seguridad').cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) t FROM sincronizaciones "
            "WHERE guion_id = %s AND nombre = 'sincronizar'",
            (guion_id,),
        )
        assert cur.fetchone()['t'] >= 1


def test_secuencia_avanza_sin_saltos(client, app, superadmin, crear_guion_completo):
    """EV-IT-12: completar + poner en curso el siguiente, un paso a la vez."""
    guion_id = crear_guion_completo(nombre=f'Secuencia {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True
    e1, e2, e3, e4 = _ids(guion_id)

    assert client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e1, 'estado': 'completado', 'accion': 'completar'},
        {'id': e2, 'estado': 'en_curso'},
    ]}).status_code == 200
    assert {k: v['estado'] for k, v in _estados(guion_id).items()} == {
        e1: 'completado', e2: 'en_curso', e3: 'pendiente', e4: 'pendiente',
    }

    assert client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e2, 'estado': 'completado', 'accion': 'completar'},
        {'id': e3, 'estado': 'en_curso'},
    ]}).status_code == 200
    assert {k: v['estado'] for k, v in _estados(guion_id).items()} == {
        e1: 'completado', e2: 'completado', e3: 'en_curso', e4: 'pendiente',
    }


def test_retroceso_en_cascada(client, app, superadmin, crear_guion_completo):
    """EV-IT-13: volver a e1 deja e2 y posteriores en pendiente."""
    guion_id = crear_guion_completo(nombre=f'Retroceso {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True
    e1, e2, e3, e4 = _ids(guion_id)

    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e1, 'estado': 'completado', 'accion': 'completar'},
        {'id': e2, 'estado': 'en_curso'},
    ]})
    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e2, 'estado': 'completado', 'accion': 'completar'},
        {'id': e3, 'estado': 'en_curso'},
    ]})

    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': e1, 'estado': 'en_curso', 'accion': 'reiniciar'},
        {'id': e2, 'estado': 'pendiente', 'accion': 'reiniciar'},
        {'id': e3, 'estado': 'pendiente', 'accion': 'reiniciar'},
    ]})

    assert respuesta.status_code == 200
    assert {k: v['estado'] for k, v in _estados(guion_id).items()} == {
        e1: 'en_curso', e2: 'pendiente', e3: 'pendiente', e4: 'pendiente',
    }
    assert _estados(guion_id)[e1]['inicio_curso'] is not None


def test_sincronizar_estado_invalido_se_ignora(
    client, app, superadmin, crear_guion_completo,
):
    """EV-IT-14: el backend filtra estados fuera del contrato."""
    guion_id = crear_guion_completo(nombre=f'Estado Hack {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True
    primero = _ids(guion_id)[0]
    antes = _estados(guion_id)[primero]['estado']

    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': primero, 'estado': 'estado_hackeado'},
        {'id': primero, 'estado': 'completado', 'accion': 'completar'},
    ]})

    assert respuesta.status_code == 200
    assert _estados(guion_id)[primero]['estado'] == 'completado'
    assert antes == 'en_curso'


def test_sincronizar_sin_json_no_devuelve_500(
    client, superadmin, crear_guion_completo,
):
    """EV-IT-15: un POST vacío se rechaza de forma controlada."""
    guion_id = crear_guion_completo(nombre=f'Sin JSON {uuid.uuid4().hex[:6]}')
    respuesta = client.post(f'/en-vivo/api/sincronizar/{guion_id}')
    assert respuesta.status_code < 500


def test_reloj_se_renueva_al_volver_a_en_curso(
    client, app, superadmin, crear_guion_completo,
):
    """EV-IT-16: reiniciar un elemento descarta el reloj anterior."""
    guion_id = crear_guion_completo(nombre=f'Reloj Renueva {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True
    primero = _ids(guion_id)[0]
    t_inicial = _estados(guion_id)[primero]['inicio_curso']
    assert t_inicial is not None

    time_module.sleep(1.1)
    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': primero, 'estado': 'pendiente', 'accion': 'reiniciar'},
    ]})
    assert _estados(guion_id)[primero]['inicio_curso'] is None

    time_module.sleep(1.1)
    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': primero, 'estado': 'en_curso', 'accion': 'reiniciar'},
    ]})
    t_nuevo = _estados(guion_id)[primero]['inicio_curso']
    assert t_nuevo is not None
    assert t_nuevo > t_inicial


# ---------------------------------------------------------------------------
# EV-IT-17 .. EV-IT-20 — permisos y consultas del modelo
# ---------------------------------------------------------------------------

def test_espectador_ve_pero_no_puede_operar(
    client, app, crear_usuario, login, crear_guion_completo,
):
    """EV-IT-17: con solo ``envivo.view`` la vista carga y el POST da 403."""
    guion_id = crear_guion_completo(nombre=f'Espectador {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    usuario = crear_usuario(rol='SoloVer')
    with _db('seguridad').cursor() as cur:
        cur.execute("SELECT id FROM permisos WHERE codigo = 'envivo.view'")
        permiso_id = cur.fetchone()['id']
        cur.execute(
            'INSERT INTO usuario_permiso (usuario_id, permiso_id, fecha_asignacion) '
            'VALUES (%s, %s, NOW())',
            (usuario.id, permiso_id),
        )

    login(usuario)
    html = client.get(f'/en-vivo/{guion_id}').get_data(as_text=True)
    assert 'data-puede-operar=""' in html

    respuesta = client.post(
        f'/en-vivo/api/sincronizar/{guion_id}',
        json={'estados': [{'id': _ids(guion_id)[0], 'estado': 'completado'}]},
    )
    assert respuesta.status_code == 403


def test_elementos_en_vivo_ordenados_por_hora_e_inning(app, crear_guion):
    """EV-IT-18: pregame por hora y game por inning/medio."""
    guion_id = crear_guion(nombre=f'Orden Vivo {uuid.uuid4().hex[:6]}')
    _elemento(guion_id, contenido='Pregame tarde', hora=time(19, 30), orden=1)
    _elemento(guion_id, contenido='Pregame temprano', hora=time(18, 15), orden=2)
    _elemento(guion_id, tipo='game', contenido='Game 2 baja', hora=None,
              inning=2, medio='baja', orden=3)
    _elemento(guion_id, tipo='game', contenido='Game 1 alta', hora=None,
              inning=1, medio='alta', orden=4)

    fechas, pregame, game = EnVivoModel().obtener_elementos_en_vivo(guion_id)
    assert len(fechas) == 1
    assert [e['contenido'] for e in pregame] == [
        'Pregame temprano', 'Pregame tarde',
    ]
    assert [e['contenido'] for e in game] == ['Game 1 alta', 'Game 2 baja']


def test_historial_de_sincronizaciones_filtra_acciones_y_eventos(
    app, crear_guion_completo,
):
    """EV-IT-19: iniciar/finalizar van a "acciones"; los marcajes a "eventos"."""
    guion_id = crear_guion_completo(nombre=f'Historial {uuid.uuid4().hex[:6]}')
    assert _iniciar(app, guion_id) is True

    with app.app_context():
        modelo = SincronizacionModel()
        modelo.registrar(guion_id, 1, 'iniciar', 'Iniciado')
        modelo.registrar(guion_id, 1, 'sincronizar', '6:30 PM - Himno completado')
        modelo.registrar(guion_id, 1, 'finalizar', 'Finalizado')

        acciones = modelo.consultar(guion_id, filtro='acciones')
        eventos = modelo.consultar(guion_id, filtro='eventos')

    assert any(r['nombre'] == 'iniciar' for r in acciones)
    assert any(r['nombre'] == 'finalizar' for r in acciones)
    assert all(r['nombre'] in ('iniciar', 'finalizar') for r in acciones)
    assert all(r['nombre'] == 'sincronizar' for r in eventos)


def test_obtener_guiones_por_fecha_del_modelo(app, crear_guion):
    """EV-IT-20: el modelo filtra publicados, activos y de la fecha."""
    guion_id = crear_guion(nombre=f'Modelo Fecha {uuid.uuid4().hex[:6]}')
    with _db().cursor() as cur:
        cur.execute("UPDATE guiones SET estado = 'publicado' WHERE id = %s", (guion_id,))
        cur.execute(
            'INSERT INTO guion_fechas (guion_id, fecha) VALUES (%s, %s)',
            (guion_id, date(2030, 1, 15)),
        )

    filas = EnVivoModel().guiones_por_fecha(date(2030, 1, 15))
    assert any(fila['id'] == guion_id for fila in filas)
