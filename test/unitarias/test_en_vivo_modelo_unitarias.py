"""EV-UT — Unitarias de los modelos de En Vivo con dobles de prueba.

Sin MySQL: se sustituyen conexión, cursor y transacción. Se verifica:
- ``iniciar`` / ``finalizar``: reglas de un solo show y limpieza de relojes.
- ``sincronizar_estados``: solo escribe lo que cambió y genera el log.
- ``SincronizacionModel``: registro y formateo de la bitácora.
- Consultas de apoyo (estado actual, guiones por fecha, elementos).

Demuestra caja blanca de las ramas críticas del tiempo real sin depender de
SocketIO ni de la base real.
"""

from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from unittest.mock import MagicMock

import pytest

import app.model.en_vivo_model as en_vivo_module
from app.model.en_vivo_model import EnVivoModel, SincronizacionModel

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Utilidades de simulación
# ---------------------------------------------------------------------------

def _db_mock(monkeypatch, modelo, *, fila=None, filas=None, lastrowid=1):
    conexion = MagicMock(name='conexion')
    cursor = conexion.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fila
    cursor.fetchall.return_value = [] if filas is None else filas
    cursor.lastrowid = lastrowid
    cursor.rowcount = 1
    monkeypatch.setattr(modelo, '_get_db', lambda: conexion)
    return conexion, cursor


def _transaccion_mock(monkeypatch, conexion):
    eventos = {'commit': 0, 'rollback': 0}

    @contextmanager
    def _fake_transaction(db_name='estadio_db'):
        try:
            yield conexion
            eventos['commit'] += 1
            conexion.commit()
        except Exception:
            eventos['rollback'] += 1
            conexion.rollback()
            raise

    monkeypatch.setattr(en_vivo_module, 'transaction', _fake_transaction)
    return eventos


# ---------------------------------------------------------------------------
# EV-UT-28 .. EV-UT-31 — SincronizacionModel.registrar
# ---------------------------------------------------------------------------

def test_sincronizacion_registrar_inserta_y_devuelve_id(monkeypatch):
    """EV-UT-28: cada marcaje deja una fila con fecha y hora del servidor."""
    modelo = SincronizacionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, lastrowid=77)

    assert modelo.registrar(1, 5, 'sincronizar', '6:30 PM - Himno completado') == 77

    sentencia, parametros = cursor.execute.call_args.args
    assert 'INSERT INTO sincronizaciones' in sentencia
    assert parametros[:4] == (1, 5, 'sincronizar', '6:30 PM - Himno completado')
    assert isinstance(parametros[4], date)
    assert isinstance(parametros[5], time)
    conexion.commit.assert_called_once_with()


def test_sincronizacion_registrar_sin_descripcion(monkeypatch):
    """EV-UT-29: la descripción es opcional (acciones iniciar/finalizar)."""
    modelo = SincronizacionModel()
    _, cursor = _db_mock(monkeypatch, modelo, lastrowid=78)

    assert modelo.registrar(1, 5, 'iniciar') == 78
    assert cursor.execute.call_args.args[1][3] is None


def test_sincronizacion_registrar_error_devuelve_none(monkeypatch):
    """EV-UT-30: una BD caída no propaga la excepción al operador."""
    modelo = SincronizacionModel()
    monkeypatch.setattr(
        modelo, '_get_db',
        lambda: (_ for _ in ()).throw(RuntimeError('BD caída')),
    )
    assert modelo.registrar(1, 5, 'iniciar') is None


def test_sincronizacion_registrar_no_confirma_si_falla(monkeypatch):
    """EV-UT-31: si el INSERT falla, no se hace commit."""
    modelo = SincronizacionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')

    assert modelo.registrar(1, 5, 'sincronizar', 'x') is None
    conexion.commit.assert_not_called()


# ---------------------------------------------------------------------------
# EV-UT-32 .. EV-UT-37 — SincronizacionModel.consultar
# ---------------------------------------------------------------------------

def test_sincronizacion_consultar_formatea_fecha_y_hora(monkeypatch):
    """EV-UT-32: fecha date + hora timedelta -> "dd/mm/YYYY h:mm AM/PM"."""
    modelo = SincronizacionModel()
    fila = {
        'guion_id': 1,
        'nombre': 'sincronizar',
        'descripcion': 'Himno completado',
        'fecha_sincronizacion': date(2026, 1, 1),
        'hora_sincronizacion': timedelta(hours=18, minutes=5),
        'usuario_nombre': 'Keiver',
    }
    _, cursor = _db_mock(monkeypatch, modelo, filas=[fila])

    filas = modelo.consultar(1)

    assert filas[0]['fecha_formateada'] == '01/01/2026 6:05 PM'
    assert filas[0]['usuario_nombre'] == 'Keiver'
    assert 'LEFT JOIN usuarios' in cursor.execute.call_args.args[0]


def test_sincronizacion_consultar_convierte_texto_y_datetime(monkeypatch):
    """EV-UT-33: MySQL puede devolver texto o datetime; ambos se normalizan."""
    modelo = SincronizacionModel()
    filas = [
        {'fecha_sincronizacion': '2026-02-03',
         'hora_sincronizacion': time(9, 7)},
        {'fecha_sincronizacion': datetime(2026, 4, 5, 10, 0),
         'hora_sincronizacion': datetime(2026, 4, 5, 22, 15)},
    ]
    _db_mock(monkeypatch, modelo, filas=filas)

    resultado = modelo.consultar(1)

    assert resultado[0]['fecha_formateada'] == '03/02/2026 9:07 AM'
    assert resultado[1]['fecha_formateada'] == '05/04/2026 10:15 PM'


def test_sincronizacion_consultar_sin_hora_solo_fecha(monkeypatch):
    """EV-UT-34: si no hay hora, no se inventa una."""
    modelo = SincronizacionModel()
    _db_mock(monkeypatch, modelo, filas=[{
        'fecha_sincronizacion': date(2026, 3, 4),
        'hora_sincronizacion': None,
    }])

    assert modelo.consultar(1)[0]['fecha_formateada'] == '04/03/2026'


def test_sincronizacion_consultar_filtro_acciones(monkeypatch):
    """EV-UT-35: el filtro "acciones" deja iniciar/finalizar."""
    modelo = SincronizacionModel()
    _, cursor = _db_mock(monkeypatch, modelo, filas=[])

    assert modelo.consultar(1, filtro='acciones') == []
    sentencia, parametros = cursor.execute.call_args.args
    assert "s.nombre IN ('iniciar', 'finalizar')" in sentencia
    assert parametros == [1, 100]


def test_sincronizacion_consultar_filtro_eventos(monkeypatch):
    """EV-UT-36: el filtro "eventos" deja solo sincronizaciones."""
    modelo = SincronizacionModel()
    _, cursor = _db_mock(monkeypatch, modelo, filas=[])

    modelo.consultar(2, filtro='eventos', limite=10)
    sentencia, parametros = cursor.execute.call_args.args
    assert "s.nombre = 'sincronizar'" in sentencia
    assert parametros == [2, 10]


def test_sincronizacion_consultar_error_devuelve_lista_vacia(monkeypatch):
    """EV-UT-37: la bitácora no tumba la vista si la BD falla."""
    modelo = SincronizacionModel()
    monkeypatch.setattr(
        modelo, '_get_db',
        lambda: (_ for _ in ()).throw(RuntimeError('BD caída')),
    )
    assert modelo.consultar(1) == []


# ---------------------------------------------------------------------------
# EV-UT-38 .. EV-UT-43 — EnVivoModel: iniciar / finalizar
# ---------------------------------------------------------------------------

def test_iniciar_sin_guion_disponible_devuelve_false(monkeypatch):
    """EV-UT-38: si ya hay un show en vivo, el UPDATE afecta 0 filas."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.fetchone.return_value = {'id': 99}
    cursor.rowcount = 0
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.iniciar(3) is False
    assert cursor.execute.call_count == 1


def test_iniciar_marca_guion_y_primer_elemento_en_curso(monkeypatch):
    """EV-UT-39: arranca el show, limpia relojes y activa el primer elemento."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.rowcount = 1
    # primera consulta: no hay otro show; segunda: primer elemento del guion
    cursor.fetchone.side_effect = [None, {'id': 10}]
    eventos = _transaccion_mock(monkeypatch, conexion)

    assert modelo.iniciar(3) is True

    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert any("estado = 'en_vivo'" in s and 'inicio_show = NOW()' in s for s in sentencias)
    assert any('UPDATE elementos_guion SET estado' in s and 'inicio_curso = NULL' in s
               for s in sentencias)
    assert any('inicio_curso = NOW()' in s for s in sentencias)
    assert eventos == {'commit': 1, 'rollback': 0}


def test_iniciar_guion_sin_elementos_no_activa_nada(monkeypatch):
    """EV-UT-40: un guion vacío se inicia, pero no hay elemento en curso."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.rowcount = 1
    cursor.fetchone.side_effect = [None, None]
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.iniciar(3) is True
    assert cursor.execute.call_count == 4


def test_iniciar_error_de_bd_devuelve_false(monkeypatch):
    """EV-UT-41: una excepción en la transacción se reporta como False."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.iniciar(3) is False
    conexion.rollback.assert_called_once_with()


def test_finalizar_limpia_guion_y_elementos(monkeypatch):
    """EV-UT-42: finalizar deja el show cerrado y los relojes en NULL."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.finalizar(3) is True

    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert any("estado = 'finalizado'" in s and 'inicio_show = NULL' in s for s in sentencias)
    assert any('UPDATE elementos_guion' in s and 'inicio_curso = NULL' in s
               for s in sentencias)
    conexion.commit.assert_called_once_with()


def test_finalizar_error_devuelve_false(monkeypatch):
    """EV-UT-43: si falla el cierre, no se miente con True."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.finalizar(3) is False
    conexion.rollback.assert_called_once_with()


# ---------------------------------------------------------------------------
# EV-UT-44 .. EV-UT-50 — EnVivoModel.sincronizar_estados
# ---------------------------------------------------------------------------

def _elemento_para_log(**cambios):
    return {
        'contenido': cambios.get('contenido', 'Himno Nacional'),
        'tipo': cambios.get('tipo', 'pregame'),
        'hora': cambios.get('hora', time(18, 30)),
        'inning': cambios.get('inning'),
        'medio_inning': cambios.get('medio_inning'),
        'estado': cambios.get('estado', 'pendiente'),
    }


def test_sincronizar_ignora_estado_sin_cambios(monkeypatch):
    """EV-UT-44: si el estado es el mismo, no escribe ni genera log."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila=_elemento_para_log(estado='completado'))
    _transaccion_mock(monkeypatch, conexion)

    descs = modelo.sincronizar_estados(1, [{'id': 5, 'estado': 'completado', 'accion': 'completar'}])

    assert descs == []
    assert cursor.execute.call_count == 1  # solo el SELECT
    conexion.commit.assert_called_once_with()


def test_sincronizar_actualiza_y_genera_descripcion(monkeypatch):
    """EV-UT-45: un cambio con acción produce el texto de bitácora."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila=_elemento_para_log())
    _transaccion_mock(monkeypatch, conexion)

    descs = modelo.sincronizar_estados(1, [{
        'id': 5, 'estado': 'completado', 'accion': 'completar',
    }])

    assert descs == ['6:30 PM - Himno Nacional completado']
    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert any('UPDATE elementos_guion SET estado = %s, inicio_curso = NULL' in s
               for s in sentencias)


def test_sincronizar_en_curso_arranca_el_reloj(monkeypatch):
    """EV-UT-46: entrar a en_curso guarda inicio_curso = NOW()."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila=_elemento_para_log())
    _transaccion_mock(monkeypatch, conexion)

    modelo.sincronizar_estados(1, [{'id': 5, 'estado': 'en_curso'}])

    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert any('estado = %s, inicio_curso = NOW()' in s for s in sentencias)


def test_sincronizar_sin_accion_actualiza_pero_no_loguea(monkeypatch):
    """EV-UT-47: el avance puede no llevar acción; el estado igual se guarda."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila=_elemento_para_log())
    _transaccion_mock(monkeypatch, conexion)

    descs = modelo.sincronizar_estados(1, [{'id': 5, 'estado': 'en_curso'}])

    assert descs == []
    assert cursor.execute.call_count == 2  # SELECT + UPDATE
    conexion.commit.assert_called_once_with()


def test_sincronizar_ignora_items_incompletos(monkeypatch):
    """EV-UT-48: sin id o sin estado no se consulta la BD."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.sincronizar_estados(1, [
        {}, {'id': 5}, {'estado': 'completado'}, {'id': None, 'estado': 'completado'},
    ]) == []
    cursor.execute.assert_not_called()
    conexion.commit.assert_called_once_with()


def test_sincronizar_elemento_inexistente_no_escribe(monkeypatch):
    """EV-UT-49: si el id no existe, el UPDATE no se ejecuta."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila=None)
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.sincronizar_estados(1, [{'id': 999, 'estado': 'completado'}]) == []
    assert cursor.execute.call_count == 1


def test_sincronizar_error_de_bd_devuelve_lista_vacia(monkeypatch):
    """EV-UT-50: una caída en medio del lote no revienta el endpoint."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.sincronizar_estados(1, [{'id': 5, 'estado': 'completado'}]) == []
    conexion.rollback.assert_called_once_with()


# ---------------------------------------------------------------------------
# EV-UT-51 .. EV-UT-56 — consultas de apoyo
# ---------------------------------------------------------------------------

def test_obtener_en_vivo_actual_busca_estado_y_status(monkeypatch):
    """EV-UT-51: solo hay un guion en vivo y debe estar activo."""
    modelo = EnVivoModel()
    _, cursor = _db_mock(monkeypatch, modelo, fila={'id': 9, 'estado': 'en_vivo'})

    assert modelo.obtener_en_vivo_actual()['id'] == 9
    sentencia = cursor.execute.call_args.args[0]
    assert "estado = 'en_vivo'" in sentencia and 'status = 1' in sentencia


def test_obtener_en_vivo_actual_error_devuelve_none(monkeypatch):
    """EV-UT-52: sin BD no hay show actual, pero tampoco excepción."""
    modelo = EnVivoModel()
    monkeypatch.setattr(
        modelo, '_get_db',
        lambda: (_ for _ in ()).throw(RuntimeError('BD caída')),
    )
    assert modelo.obtener_en_vivo_actual() is None


def test_consultar_guiones_disponibles_agrupa_fechas(monkeypatch):
    """EV-UT-53: adjunta las fechas a cada guion publicado/en vivo/finalizado."""
    modelo = EnVivoModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.fetchall.side_effect = [
        [{'id': 1, 'nombre': 'Show A'}, {'id': 2, 'nombre': 'Show B'}],
        [{'guion_id': 1, 'fecha': date(2026, 1, 1)},
         {'guion_id': 2, 'fecha': date(2026, 1, 2)}],
    ]

    guiones = modelo.consultar_guiones_disponibles()

    assert len(guiones) == 2
    assert guiones[0]['fechas'][0]['fecha'] == date(2026, 1, 1)
    assert guiones[1]['fechas'][0]['fecha'] == date(2026, 1, 2)


def test_consultar_guiones_disponibles_sin_guiones_no_consulta_fechas(monkeypatch):
    """EV-UT-54: sin guiones no se lanza la segunda consulta."""
    modelo = EnVivoModel()
    _, cursor = _db_mock(monkeypatch, modelo, filas=[])

    assert modelo.consultar_guiones_disponibles() == []
    assert cursor.execute.call_count == 1


def test_obtener_elementos_en_vivo_devuelve_tres_listas(monkeypatch):
    """EV-UT-55: fechas, pregame y game se consultan por separado."""
    modelo = EnVivoModel()
    _, cursor = _db_mock(monkeypatch, modelo)
    cursor.fetchall.side_effect = [
        [{'fecha': date(2026, 1, 1)}],
        [{'id': 1, 'tipo': 'pregame'}],
        [{'id': 2, 'tipo': 'game'}],
    ]

    fechas, pregame, game = modelo.obtener_elementos_en_vivo(1)

    assert len(fechas) == 1 and len(pregame) == 1 and len(game) == 1
    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert any("tipo = 'pregame'" in s and 'ORDER BY hora' in s for s in sentencias)
    assert any("tipo = 'game'" in s and 'ORDER BY inning, medio_inning' in s
               for s in sentencias)


def test_guiones_por_fecha_filtra_publicados_y_activos(monkeypatch):
    """EV-UT-56: solo guiones publicados, activos y de la fecha pedida."""
    modelo = EnVivoModel()
    fila = {'id': 4, 'nombre': 'Show', 'elementos': 3}
    _, cursor = _db_mock(monkeypatch, modelo, filas=[fila])

    assert modelo.guiones_por_fecha(date(2026, 1, 1)) == [fila]
    sentencia, parametros = cursor.execute.call_args.args
    assert "g.estado = 'publicado'" in sentencia
    assert 'g.status = 1' in sentencia
    assert parametros == (date(2026, 1, 1),)


def test_obtener_estado_actual_devuelve_filas(monkeypatch):
    """EV-UT-57: el endpoint de estado lee id, estado y reloj."""
    modelo = EnVivoModel()
    filas = [{'id': 1, 'estado': 'en_curso', 'inicio_curso': None}]
    _, cursor = _db_mock(monkeypatch, modelo, filas=filas)

    assert modelo.obtener_estado_actual(1) == filas
    sentencia, parametros = cursor.execute.call_args.args
    assert 'inicio_curso' in sentencia
    assert parametros == (1,)
