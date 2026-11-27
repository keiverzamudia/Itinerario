"""GU-UT — Unitarias de los modelos de Guion con dobles de prueba.

Aquí no se usa MySQL: la conexión y el cursor se sustituyen por ``MagicMock``
(igual que en el módulo Balance). Se comprueba:
- que las validaciones cortan ANTES de tocar la base,
- que las escrituras compuestas usan transacción y hacen commit/rollback,
- que el SQL lleva los filtros y parámetros pactados,
- que los errores de base se convierten en ``None``/``[]`` sin propagarse.

Estas pruebas demuestran caja blanca: se conoce y se aísla cada rama.
"""

from contextlib import contextmanager
from datetime import date, time
from unittest.mock import MagicMock

import pytest

import app.model.guion_model as guion_model_module
from app.model.guion_model import ElementoGuionModel, GuionModel

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Utilidades de simulación
# ---------------------------------------------------------------------------

def _db_mock(monkeypatch, modelo, *, fila=None, filas=None, lastrowid=1):
    """Sustituye ``_get_db`` por una conexión simulada y devuelve (conn, cur)."""
    conexion = MagicMock(name='conexion')
    cursor = conexion.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fila
    cursor.fetchall.return_value = [] if filas is None else filas
    cursor.lastrowid = lastrowid
    monkeypatch.setattr(modelo, '_get_db', lambda: conexion)
    return conexion, cursor


def _transaccion_mock(monkeypatch, conexion, *, explotar=False):
    """Reemplaza ``transaction`` por un context manager que imita commit/rollback."""
    eventos = {'commit': 0, 'rollback': 0}

    @contextmanager
    def _fake_transaction(db_name='estadio_db'):
        try:
            yield conexion
            if explotar:
                raise RuntimeError('fallo simulado dentro de la transacción')
            eventos['commit'] += 1
            conexion.commit()
        except Exception:
            eventos['rollback'] += 1
            conexion.rollback()
            raise

    monkeypatch.setattr(guion_model_module, 'transaction', _fake_transaction)
    return eventos


# ---------------------------------------------------------------------------
# GU-UT-23 .. GU-UT-28 — GuionModel.registrar
# ---------------------------------------------------------------------------

def test_registrar_invalido_no_abre_conexion(monkeypatch):
    """GU-UT-23: si la validación falla, ni siquiera se pide la BD."""
    modelo = GuionModel()
    monkeypatch.setattr(modelo, '_get_db', lambda: pytest.fail('No debió abrir la BD'))
    monkeypatch.setattr(
        guion_model_module, 'transaction',
        lambda *a, **k: pytest.fail('No debió abrir una transacción'),
    )

    assert modelo.registrar({'nombre': 'ab', 'fecha': date(2026, 1, 1)}) is None
    assert modelo.registrar({'nombre': 'Guion válido', 'fecha': None}) is None


def test_registrar_inserta_guion_y_fecha_en_la_misma_transaccion(monkeypatch):
    """GU-UT-24: la cabecera y su fecha nacen juntas; devuelve el id."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, lastrowid=42)
    eventos = _transaccion_mock(monkeypatch, conexion)

    resultado = modelo.registrar({
        'nombre': 'Guion Unitario',
        'fecha': date(2026, 12, 1),
        'tiempo_inning': 5400,
    })

    assert resultado == 42
    assert cursor.execute.call_count == 2
    primera, segunda = [llamada.args for llamada in cursor.execute.call_args_list]
    assert 'INSERT INTO guiones' in primera[0]
    assert primera[1] == ('Guion Unitario', 5400)
    assert 'INSERT INTO guion_fechas' in segunda[0]
    assert segunda[1] == (42, date(2026, 12, 1))
    assert eventos == {'commit': 1, 'rollback': 0}
    conexion.commit.assert_called_once_with()


def test_registrar_sin_tiempo_inning_envia_none(monkeypatch):
    """GU-UT-25: ``tiempo_inning`` es opcional y viaja como NULL."""
    modelo = GuionModel()
    _, cursor = _db_mock(monkeypatch, modelo, lastrowid=7)
    _transaccion_mock(monkeypatch, modelo._get_db())

    assert modelo.registrar({'nombre': 'Guion sin inning', 'fecha': '2026-01-01'}) == 7
    assert cursor.execute.call_args_list[0].args[1] == ('Guion sin inning', None)


def test_registrar_error_de_bd_hace_rollback_y_devuelve_none(monkeypatch):
    """GU-UT-26: una caída a mitad de la transacción no deja commit."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')
    eventos = _transaccion_mock(monkeypatch, conexion)

    assert modelo.registrar({'nombre': 'Guion roto', 'fecha': '2026-01-01'}) is None
    assert eventos == {'commit': 0, 'rollback': 1}
    conexion.commit.assert_not_called()
    conexion.rollback.assert_called_once_with()


def test_registrar_usa_los_setters_publicos(monkeypatch):
    """GU-UT-27: ``confirmar_registro`` delega en ``_registrar`` con setters."""
    modelo = GuionModel()
    modelo.set_nombre('Guion Setters')
    modelo.set_fecha(date(2026, 2, 2))
    modelo.set_tiempo_inning(120)
    _, cursor = _db_mock(monkeypatch, modelo, lastrowid=9)
    _transaccion_mock(monkeypatch, modelo._get_db())

    assert modelo.confirmar_registro() == 9
    assert cursor.execute.call_args_list[0].args[1] == ('Guion Setters', 120)


def test_registrar_registra_errores_de_validacion(monkeypatch):
    """GU-UT-28: el modelo deja los errores disponibles para la vista."""
    modelo = GuionModel()
    monkeypatch.setattr(modelo, '_get_db', lambda: pytest.fail('No debió abrir la BD'))

    assert modelo.registrar({'nombre': 'x', 'fecha': '2026-01-01'}) is None
    assert any('al menos 3' in error for error in modelo.get_errores())


# ---------------------------------------------------------------------------
# GU-UT-29 .. GU-UT-35 — consultas y filtros
# ---------------------------------------------------------------------------

def test_consultar_aplica_filtro_de_estado_y_orden(monkeypatch):
    """GU-UT-29: ``consultar`` excluye borrados y filtra por estado."""
    modelo = GuionModel()
    filas = [{'id': 1, 'nombre': 'Publicado', 'estado': 'publicado'}]
    _, cursor = _db_mock(monkeypatch, modelo, filas=filas)

    assert modelo.consultar(estado='publicado') == filas
    sentencia, parametros = cursor.execute.call_args.args
    assert 'status = 1' in sentencia
    assert 'estado = %s' in sentencia
    assert 'ORDER BY creado_en DESC' in sentencia
    assert parametros == ['publicado']


def test_consultar_sin_filtros_no_agrega_where_extra(monkeypatch):
    """GU-UT-30: sin filtros solo aplica ``status = 1``."""
    modelo = GuionModel()
    _, cursor = _db_mock(monkeypatch, modelo, filas=[])

    assert modelo.consultar() == []
    sentencia, parametros = cursor.execute.call_args.args
    assert 'estado = %s' not in sentencia
    assert parametros == []


def test_contar_devuelve_total_o_cero(monkeypatch):
    """GU-UT-31: ``contar`` devuelve el total y tolera una fila vacía."""
    modelo = GuionModel()
    _, cursor = _db_mock(monkeypatch, modelo, fila={'total': 4})
    assert modelo.contar(estado='borrador') == 4
    assert 'COUNT(*)' in cursor.execute.call_args.args[0]

    _, cursor = _db_mock(monkeypatch, modelo, fila=None)
    assert modelo.contar() == 0


def test_obtener_por_id_y_fechas(monkeypatch):
    """GU-UT-32: consultas por id y fechas ordenadas."""
    modelo = GuionModel()
    guion = {'id': 3, 'nombre': 'Guion'}
    _, cursor = _db_mock(monkeypatch, modelo, fila=guion)

    assert modelo.obtener_por_id(3) == guion
    sentencia, parametros = cursor.execute.call_args.args
    assert 'id = %s' in sentencia and 'status = 1' in sentencia
    assert parametros == (3,)

    fechas = [{'fecha': date(2026, 1, 2)}]
    _, cursor = _db_mock(monkeypatch, modelo, filas=fechas)
    assert modelo.obtener_fechas(3) == fechas
    assert 'ORDER BY fecha' in cursor.execute.call_args.args[0]


def test_verificar_nombre_usa_patron_compuesto(monkeypatch):
    """GU-UT-33: el duplicado se busca como "nombre - %" y exige status = 1."""
    modelo = GuionModel()
    _, cursor = _db_mock(monkeypatch, modelo, fila={'total': 1})

    assert modelo.verificar_nombre('Show Viernes') is True
    sentencia, parametros = cursor.execute.call_args.args
    assert 'nombre LIKE %s' in sentencia
    assert 'status = 1' in sentencia
    assert parametros == ('Show Viernes - %',)


def test_verificar_nombre_sin_resultados_es_false(monkeypatch):
    """GU-UT-34: una fila en cero significa que el nombre está libre."""
    modelo = GuionModel()
    _db_mock(monkeypatch, modelo, fila={'total': 0})
    assert modelo.verificar_nombre('Libre') is False


def test_consultas_devuelven_vacio_si_la_bd_falla(monkeypatch):
    """GU-UT-35: las lecturas degradan a ``[]``/``None``/``0``, nunca revientan."""
    modelo = GuionModel()
    monkeypatch.setattr(
        modelo, '_get_db',
        lambda: (_ for _ in ()).throw(RuntimeError('BD caída')),
    )

    assert modelo.consultar() == []
    assert modelo.contar() == 0
    assert modelo.obtener_por_id(1) is None
    assert modelo.obtener_fechas(1) == []
    assert modelo.verificar_nombre('X') is False


# ---------------------------------------------------------------------------
# GU-UT-36 .. GU-UT-41 — modificar, eliminar y replicar
# ---------------------------------------------------------------------------

def test_modificar_actualiza_solo_campos_enviados(monkeypatch):
    """GU-UT-36: se construye un UPDATE dinámico con los campos presentes."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila={'id': 5})
    _transaccion_mock(monkeypatch, conexion)
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: {'id': 5})

    assert modelo.modificar(5, {'nombre': 'Nuevo', 'estado': 'publicado'}) == {'id': 5}
    sentencia, parametros = cursor.execute.call_args.args
    assert 'nombre = %s' in sentencia
    assert 'estado = %s' in sentencia
    assert 'tiempo_inning = %s' not in sentencia
    assert 'modificado_en = NOW()' in sentencia
    assert parametros == ['Nuevo', 'publicado', 5]


def test_modificar_sin_campos_no_ejecuta_update(monkeypatch):
    """GU-UT-37: un diccionario vacío no genera SQL."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila={'id': 5})
    _transaccion_mock(monkeypatch, conexion)
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: {'id': 5})

    assert modelo.modificar(5, {}) == {'id': 5}
    cursor.execute.assert_not_called()


def test_modificar_reemplaza_fechas(monkeypatch):
    """GU-UT-38: si llegan fechas, borra las anteriores y reinserta."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo, fila={'id': 5})
    _transaccion_mock(monkeypatch, conexion)
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: {'id': 5})

    modelo.modificar(5, {'fechas': ['2026-01-01', '2026-01-02']})

    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert any('DELETE FROM guion_fechas' in s for s in sentencias)
    assert sum('INSERT INTO guion_fechas' in s for s in sentencias) == 2


def test_eliminar_hace_borrado_logico(monkeypatch):
    """GU-UT-39: eliminar nunca destruye el histórico."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.eliminar(8) is True
    sentencia, parametros = cursor.execute.call_args.args
    assert sentencia == 'UPDATE guiones SET status = 0, modificado_en = NOW() WHERE id = %s'
    assert parametros == (8,)
    conexion.commit.assert_called_once_with()


def test_eliminar_error_devuelve_false(monkeypatch):
    """GU-UT-40: un fallo de BD en el borrado se reporta como False."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')
    _transaccion_mock(monkeypatch, conexion)

    assert modelo.eliminar(8) is False
    conexion.commit.assert_not_called()
    conexion.rollback.assert_called_once_with()


def test_replicar_copia_cabecera_fecha_y_elementos(monkeypatch):
    """GU-UT-41: replicar crea un guion por fecha y copia todos sus elementos."""
    modelo = GuionModel()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.lastrowid = 0
    # lastrowid cambia tras cada INSERT de cabecera
    ids = iter([101, 102])

    def _execute(*args, **kwargs):
        if 'INSERT INTO guiones' in args[0]:
            cursor.lastrowid = next(ids)
        return None

    cursor.execute.side_effect = _execute
    _transaccion_mock(monkeypatch, conexion)
    monkeypatch.setattr(
        modelo, 'obtener_por_id',
        lambda id_registro: {'id': 1, 'tiempo_inning': 600},
    )
    monkeypatch.setattr(
        ElementoGuionModel, 'consultar',
        lambda self, **filtros: [
            {'tipo': 'pregame', 'hora': time(18, 30), 'inning': None,
             'medio_inning': None, 'contenido': 'Himno', 'duracion_estimada': 60,
             'encargado': 'Keiver', 'orden': 1},
        ],
    )

    ids_creados = modelo.replicar(1, [date(2026, 12, 1), date(2026, 12, 2)], 'Copia')

    assert ids_creados == [101, 102]
    sentencias = [llamada.args[0] for llamada in cursor.execute.call_args_list]
    assert sum('INSERT INTO guiones' in s for s in sentencias) == 2
    assert sum('INSERT INTO guion_fechas' in s for s in sentencias) == 2
    assert sum('INSERT INTO elementos_guion' in s for s in sentencias) == 2
    assert conexion.commit.call_count == 1


def test_replicar_origen_inexistente_devuelve_lista_vacia(monkeypatch):
    """GU-UT-42: sin guion origen no se escribe nada."""
    modelo = GuionModel()
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: None)

    assert modelo.replicar(99, [date(2026, 1, 1)], 'Copia') == []


# ---------------------------------------------------------------------------
# GU-UT-43 .. GU-UT-50 — ElementoGuionModel
# ---------------------------------------------------------------------------

def _elemento_modelo():
    modelo = ElementoGuionModel()
    modelo.set_guion_id(1)
    modelo.set_tipo('pregame')
    modelo.set_contenido('Himno nacional')
    modelo.set_hora(time(18, 30))
    modelo.set_duracion_estimada(60)
    modelo.set_encargado('Keiver')
    modelo.set_orden(1)
    return modelo


def test_elemento_registrar_invalido_no_abre_conexion(monkeypatch):
    """GU-UT-43: la validación del elemento corta antes de la BD."""
    modelo = _elemento_modelo()
    modelo.set_contenido('')
    monkeypatch.setattr(modelo, '_get_db', lambda: pytest.fail('No debió abrir la BD'))

    assert modelo.confirmar_registro() is None


def test_elemento_registrar_inserta_y_devuelve_la_fila(monkeypatch):
    """GU-UT-44: inserta con estado NULL y luego relee el registro."""
    modelo = _elemento_modelo()
    conexion, cursor = _db_mock(monkeypatch, modelo, lastrowid=55)
    creado = {'id': 55, 'contenido': 'Himno nacional'}
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: creado)

    assert modelo.confirmar_registro() == creado
    sentencia, parametros = cursor.execute.call_args.args
    assert 'INSERT INTO elementos_guion' in sentencia
    assert parametros[0] == 1
    assert parametros[-1] is None          # estado nace NULL
    conexion.commit.assert_called_once_with()


def test_elemento_registrar_error_devuelve_none_sin_commit(monkeypatch):
    """GU-UT-45: un fallo de inserción se traga y no confirma."""
    modelo = _elemento_modelo()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    cursor.execute.side_effect = RuntimeError('BD caída')

    assert modelo.confirmar_registro() is None
    conexion.commit.assert_not_called()


def test_elemento_modificar_solo_campos_presentes(monkeypatch):
    """GU-UT-46: modificar arma el UPDATE con los campos enviados."""
    modelo = _elemento_modelo()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: {'id': 2})

    assert modelo.modificar(2, {'contenido': 'Corregido', 'orden': 3}) == {'id': 2}
    sentencia, parametros = cursor.execute.call_args.args
    assert sentencia == 'UPDATE elementos_guion SET contenido = %s, orden = %s WHERE id = %s'
    assert parametros == ['Corregido', 3, 2]
    conexion.commit.assert_called_once_with()


def test_elemento_modificar_sin_campos_no_escribe(monkeypatch):
    """GU-UT-47: sin campos no hay UPDATE ni commit."""
    modelo = _elemento_modelo()
    conexion, cursor = _db_mock(monkeypatch, modelo)
    monkeypatch.setattr(modelo, 'obtener_por_id', lambda id_registro: {'id': 2})

    assert modelo.modificar(2, {}) == {'id': 2}
    cursor.execute.assert_not_called()
    conexion.commit.assert_not_called()


def test_elemento_eliminar_es_fisico(monkeypatch):
    """GU-UT-48: los elementos se eliminan físicamente (no hay status)."""
    modelo = _elemento_modelo()
    conexion, cursor = _db_mock(monkeypatch, modelo)

    modelo.eliminar(9)
    sentencia, parametros = cursor.execute.call_args.args
    assert sentencia == 'DELETE FROM elementos_guion WHERE id = %s'
    assert parametros == (9,)
    conexion.commit.assert_called_once_with()


def test_elemento_obtener_ocupados_clasifica_horas_e_inning(monkeypatch):
    """GU-UT-49: horas de pregame e inning/medio de game, sin mezclarlos."""
    modelo = _elemento_modelo()
    monkeypatch.setattr(
        modelo, 'consultar',
        lambda **filtros: [
            {'tipo': 'pregame', 'hora': time(18, 30), 'inning': None,
             'medio_inning': None, 'id': 1},
            {'tipo': 'game', 'hora': None, 'inning': 3,
             'medio_inning': 'alta', 'id': 2},
        ],
    )

    horas, innings = modelo.obtener_ocupados(1)
    assert horas == {'18:30'}
    assert innings == {'3-alta': 2}


def test_elemento_obtener_ultimo_orden_y_consultar_excepto(monkeypatch):
    """GU-UT-50: el último orden arranca en 0 y el excepto filtra por id."""
    modelo = _elemento_modelo()
    _, cursor = _db_mock(monkeypatch, modelo, fila={'max_orden': 9})
    assert modelo.obtener_ultimo_orden(1, 'pregame') == 9

    _, cursor = _db_mock(monkeypatch, modelo, fila=None)
    assert modelo.obtener_ultimo_orden(1, 'pregame') == 0

    _, cursor = _db_mock(monkeypatch, modelo, filas=[{'id': 3}])
    assert modelo.consultar_excepto(1, 2) == [{'id': 3}]
    sentencia, parametros = cursor.execute.call_args.args
    assert 'id != %s' in sentencia
    assert parametros == (1, 2)
