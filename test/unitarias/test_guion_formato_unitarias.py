# python -m pytest "Pruebas de modulo de guion y en vivo/unitarias/test_guion_unitaria.py" -v

"""Pruebas unitarias del modulo guion (formato balance).

Se prueba la logica pura de validacion y conversion, mas algunos metodos de
lectura del modelo con una conexion simulada (MagicMock).
"""
from unittest.mock import MagicMock

import pytest

from app.model.guion_model import (
    ElementoGuionModel,
    GuionModel,
    _parsear_duracion,
)


def _db_mock(monkeypatch, modelo, fila=None, filas=None):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fila
    cursor.fetchall.return_value = [] if filas is None else filas
    monkeypatch.setattr(modelo, '_get_db', lambda: conexion)
    return conexion, cursor


def _elemento(**cambios):
    modelo = ElementoGuionModel()
    modelo.set_guion_id(cambios.get('guion_id', 1))
    modelo.set_tipo(cambios.get('tipo', 'pregame'))
    modelo.set_contenido(cambios.get('contenido', 'Himno nacional'))
    modelo.set_hora(cambios.get('hora', '18:30:00'))
    modelo.set_inning(cambios.get('inning'))
    modelo.set_medio_inning(cambios.get('medio_inning'))
    modelo.set_duracion_estimada(cambios.get('duracion_estimada', 120))
    modelo.set_encargado(cambios.get('encargado', 'Keiver'))
    modelo.set_orden(cambios.get('orden', 1))
    return modelo


@pytest.mark.parametrize(
    'entrada, esperado',
    [
        (None, 0),
        ('', 0),
        (0, 0),
        ('0,0', 0),
        ('1,30', 90),
        ('2,05', 125),
        ('1,', 60),
        (',30', 30),
        ('90', 5400),
        (' 45 ', 2700),
        ('abc', 0),
    ],
)
def test_parsear_duracion_convierte_a_segundos(entrada, esperado):
    assert _parsear_duracion(entrada) == esperado


def test_parsear_duracion_segundo_de_un_digito_se_rellena():
    assert _parsear_duracion('2,5') == 170


def test_parsear_duracion_texto_basura_no_explota():
    assert _parsear_duracion('1:30') == 0


def test_guion_rechaza_nombre_vacio_o_corto():
    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict({'nombre': '', 'fecha': '2026-01-01'}) is False
    assert modelo._validar_datos_guion_dict({'nombre': 'ab', 'fecha': '2026-01-01'}) is False


def test_guion_rechaza_nombre_demasiado_largo():
    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict({'nombre': 'x' * 51, 'fecha': '2026-01-01'}) is False
    assert modelo._validar_datos_guion_dict({'nombre': 'x' * 50, 'fecha': '2026-01-01'}) is True


def test_guion_rechaza_sin_fecha():
    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict({'nombre': 'Guion valido', 'fecha': None}) is False


def test_guion_valida_con_setters_publicos():
    modelo = GuionModel()
    modelo.set_nombre('Show Viernes')
    modelo.set_fecha('2026-01-01')
    assert modelo._validar_datos_guion() is True
    modelo.set_nombre('ab')
    assert modelo._validar_datos_guion() is False
    assert modelo.tiene_errores()


def test_elemento_exige_guion_tipo_y_contenido():
    assert _elemento(guion_id=None)._validar_datos_elemento() is False
    assert _elemento(tipo=None)._validar_datos_elemento() is False
    assert _elemento(contenido=None)._validar_datos_elemento() is False


def test_elemento_exige_contenido_entre_5_y_500():
    assert _elemento(contenido='Hola')._validar_datos_elemento() is False
    assert _elemento(contenido='x' * 501)._validar_datos_elemento() is False
    assert _elemento(contenido='12345')._validar_datos_elemento() is True
    assert _elemento(contenido='x' * 500)._validar_datos_elemento() is True


def test_pregame_exige_hora():
    assert _elemento(tipo='pregame', hora=None)._validar_datos_elemento() is False
    assert _elemento(tipo='pregame', hora='18:30:00')._validar_datos_elemento() is True


def test_game_exige_inning_y_medio():
    assert _elemento(tipo='game', inning=1, medio_inning=None)._validar_datos_elemento() is False
    assert _elemento(tipo='game', inning=None, medio_inning='alta')._validar_datos_elemento() is False
    assert _elemento(tipo='game', inning=1, medio_inning='alta')._validar_datos_elemento() is True


def test_elemento_acepta_inning_cero_como_invalido():
    assert _elemento(tipo='game', inning=0, medio_inning='alta')._validar_datos_elemento() is False


def test_modelo_no_restringe_el_enum_de_tipo():
    assert _elemento(tipo='otro')._validar_datos_elemento() is True


def test_verificar_nombre_usa_like_y_detecta_duplicado(monkeypatch):
    modelo = GuionModel()
    _, cursor = _db_mock(monkeypatch, modelo, fila={'total': 1})
    assert modelo.verificar_nombre('Show Viernes') is True
    sentencia, parametros = cursor.execute.call_args.args
    assert 'LIKE %s' in sentencia
    assert parametros == ('Show Viernes - %',)


def test_verificar_nombre_sin_coincidencias(monkeypatch):
    modelo = GuionModel()
    _db_mock(monkeypatch, modelo, fila={'total': 0})
    assert modelo.verificar_nombre('Show Sabado') is False


def test_verificar_nombre_error_bd_devuelve_false(monkeypatch):
    modelo = GuionModel()
    monkeypatch.setattr(modelo, '_get_db', lambda: (_ for _ in ()).throw(RuntimeError('BD caida')))
    assert modelo.verificar_nombre('Show Viernes') is False


def test_consultar_mapea_filas_y_ordena(monkeypatch):
    modelo = GuionModel()
    filas = [{'id': 1, 'nombre': 'A'}, {'id': 2, 'nombre': 'B'}]
    _, cursor = _db_mock(monkeypatch, modelo, filas=filas)
    assert modelo.consultar() == filas
    assert 'ORDER BY creado_en DESC' in cursor.execute.call_args.args[0]


def test_consultar_error_bd_devuelve_lista_vacia(monkeypatch):
    modelo = GuionModel()
    monkeypatch.setattr(modelo, '_get_db', lambda: (_ for _ in ()).throw(RuntimeError('BD caida')))
    assert modelo.consultar() == []


def test_elemento_consultar_filtra_por_guion_y_ordena(monkeypatch):
    modelo = ElementoGuionModel()
    filas = [{'id': 1, 'contenido': 'Uno'}]
    _, cursor = _db_mock(monkeypatch, modelo, filas=filas)
    assert modelo.consultar(guion_id=3) == filas
    sentencia, parametros = cursor.execute.call_args.args
    assert 'guion_id = %s' in sentencia
    assert 'ORDER BY orden' in sentencia
    assert parametros == [3]


def test_elemento_obtener_ultimo_orden_sin_filas_devuelve_cero(monkeypatch):
    modelo = ElementoGuionModel()
    _db_mock(monkeypatch, modelo, fila=None)
    assert modelo.obtener_ultimo_orden(1, 'pregame') == 0


def test_elemento_obtener_ocupados_clasifica_pregame_y_game(monkeypatch):
    modelo = ElementoGuionModel()
    monkeypatch.setattr(modelo, 'consultar', lambda **filtros: [
        {'id': 1, 'tipo': 'pregame', 'hora': '18:30:00', 'inning': None, 'medio_inning': None},
        {'id': 2, 'tipo': 'game', 'hora': None, 'inning': 1, 'medio_inning': 'alta'},
    ])
    horas, innings = modelo.obtener_ocupados(1)
    assert horas == {'18:30'}
    assert innings == {'1-alta': 2}
