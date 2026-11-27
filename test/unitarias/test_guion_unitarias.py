"""GU-UT — Pruebas unitarias del módulo Guion (caja blanca, sin MySQL).

Qué se prueba y por qué:
- ``_parsear_duracion``: convierte lo que escribe el operador ("min,seg" o
  minutos sueltos) a segundos. Un error aquí descuadra cronómetros y totales.
- ``_validar_datos_guion_dict`` / ``_validar_datos_elemento``: última barrera
  del servidor antes del INSERT. Si se relajan, entran datos basura.
- ``verificar_nombre``: contrato del nombre compuesto "nombre - fecha".

Estas pruebas no piden ``app`` ni ``client``, así que deben pasar con
``pytest -m unit`` incluso con MySQL apagado.
"""

from datetime import time

import pytest

from app.model.guion_model import (
    ElementoGuionModel,
    GuionModel,
    _parsear_duracion,
)

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# GU-UT-01 .. GU-UT-05 — _parsear_duracion
# ---------------------------------------------------------------------------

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
        ('90', 5400),        # sin coma se interpreta como minutos
        (' 45 ', 2700),
        ('abc', 0),
        ('1:30', 0),
    ],
)
def test_parsear_duracion_convierte_a_segundos(entrada, esperado):
    """GU-UT-01: contrato real de la conversión duración -> segundos."""
    assert _parsear_duracion(entrada) == esperado


def test_parsear_duracion_segundo_de_un_digito_se_rellena():
    """GU-UT-02: "2,5" se lee como 2 min 50 s (se rellena a dos dígitos)."""
    assert _parsear_duracion('2,5') == 170


def test_parsear_duracion_texto_basura_no_explota():
    """GU-UT-03: un valor inesperado devuelve 0, nunca lanza excepción."""
    assert _parsear_duracion('1:30') == 0
    assert _parsear_duracion(object()) == 0


def test_parsear_duracion_segundos_mayores_a_sesenta():
    """GU-UT-04: el parser no valida el rango; documenta el contrato real."""
    assert _parsear_duracion('1,90') == 150


def test_parsear_duracion_tipos_numericos():
    """GU-UT-05: acepta enteros; los decimales se convierten a texto y fallan."""
    assert _parsear_duracion(2) == 120
    assert _parsear_duracion(1.5) == 0


# ---------------------------------------------------------------------------
# GU-UT-06 .. GU-UT-11 — validación de la cabecera del guion
# ---------------------------------------------------------------------------

def test_guion_rechaza_nombre_vacio_o_corto():
    """GU-UT-06: el nombre es obligatorio y tiene mínimo 3 caracteres."""
    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict({'nombre': '', 'fecha': '2026-01-01'}) is False
    assert modelo._validar_datos_guion_dict({'nombre': 'ab', 'fecha': '2026-01-01'}) is False
    assert modelo._validar_datos_guion_dict({'nombre': '   ', 'fecha': '2026-01-01'}) is False


def test_guion_rechaza_nombre_demasiado_largo():
    """GU-UT-07: el máximo son 50 caracteres."""
    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict({'nombre': 'x' * 51, 'fecha': '2026-01-01'}) is False
    assert modelo._validar_datos_guion_dict({'nombre': 'x' * 50, 'fecha': '2026-01-01'}) is True


def test_guion_rechaza_sin_fecha():
    """GU-UT-08: sin fecha no hay guion."""
    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict({'nombre': 'Guion válido', 'fecha': None}) is False
    assert modelo._validar_datos_guion_dict({'nombre': 'Guion válido'}) is False


def test_guion_valida_con_setters_publicos():
    """GU-UT-09: la ruta de setters valida igual que la ruta de diccionario."""
    modelo = GuionModel()
    modelo.set_nombre('Show Viernes')
    modelo.set_fecha('2026-01-01')
    assert modelo._validar_datos_guion() is True
    assert modelo.tiene_errores() is False

    modelo.set_nombre('ab')
    assert modelo._validar_datos_guion() is False
    assert modelo.tiene_errores()


def test_guion_limpiar_errores_entre_validaciones():
    """GU-UT-10: cada validación parte de una lista de errores limpia."""
    modelo = GuionModel()
    modelo._validar_datos_guion_dict({'nombre': '', 'fecha': None})
    assert modelo.tiene_errores()

    assert modelo._validar_datos_guion_dict(
        {'nombre': 'Guion correcto', 'fecha': '2026-01-01'}
    ) is True
    assert modelo.get_errores() == []


def test_guion_acepta_fecha_como_texto_o_date():
    """GU-UT-11: la fecha solo se exige truthy; el formato es de la vista."""
    from datetime import date

    modelo = GuionModel()
    assert modelo._validar_datos_guion_dict(
        {'nombre': 'Guion con date', 'fecha': date(2026, 1, 1)}
    ) is True
    assert modelo._validar_datos_guion_dict(
        {'nombre': 'Guion con texto', 'fecha': '2026-01-01'}
    ) is True


# ---------------------------------------------------------------------------
# GU-UT-12 .. GU-UT-20 — validación de elementos
# ---------------------------------------------------------------------------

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


def test_elemento_exige_guion_tipo_y_contenido():
    """GU-UT-12: los tres campos base son obligatorios."""
    assert _elemento(guion_id=None)._validar_datos_elemento() is False
    assert _elemento(tipo=None)._validar_datos_elemento() is False
    assert _elemento(contenido=None)._validar_datos_elemento() is False
    assert _elemento(contenido='   ')._validar_datos_elemento() is False


def test_elemento_exige_contenido_entre_5_y_500():
    """GU-UT-13: ni una palabra suelta ni un texto desmedido."""
    assert _elemento(contenido='Hola')._validar_datos_elemento() is False
    assert _elemento(contenido='x' * 501)._validar_datos_elemento() is False
    assert _elemento(contenido='12345')._validar_datos_elemento() is True
    assert _elemento(contenido='x' * 500)._validar_datos_elemento() is True


def test_pregame_exige_hora():
    """GU-UT-14: un pregame sin hora no se puede programar."""
    assert _elemento(tipo='pregame', hora=None)._validar_datos_elemento() is False
    assert _elemento(tipo='pregame', hora='18:30:00')._validar_datos_elemento() is True


def test_game_exige_inning_y_medio():
    """GU-UT-15: un game necesita inning y mitad (alta/baja)."""
    assert _elemento(tipo='game', inning=1, medio_inning=None)._validar_datos_elemento() is False
    assert _elemento(tipo='game', inning=None, medio_inning='alta')._validar_datos_elemento() is False
    assert _elemento(tipo='game', inning=1, medio_inning='alta')._validar_datos_elemento() is True


def test_elemento_acepta_inning_cero_como_invalido():
    """GU-UT-16: inning 0 se trata como ausente (no existe inning 0)."""
    assert _elemento(tipo='game', inning=0, medio_inning='alta')._validar_datos_elemento() is False


@pytest.mark.parametrize('tipo', ['pregame', 'game', 'otro', 'HACKEADO'])
def test_modelo_no_restringe_el_enum_de_tipo(tipo):
    """GU-UT-17: el enum pregame/game lo valida el controlador, no el modelo.

    Se documenta el contrato real para que nadie asuma una validación que no
    existe en la capa de datos.
    """
    if tipo == 'game':
        assert _elemento(tipo=tipo, inning=1, medio_inning='alta')._validar_datos_elemento() is True
    else:
        assert _elemento(tipo=tipo)._validar_datos_elemento() is True


def test_elemento_pregame_ignora_inning_y_game_ignora_hora():
    """GU-UT-18: cada tipo solo exige su propia programación."""
    assert _elemento(tipo='pregame', hora='18:30', inning=None,
                     medio_inning=None)._validar_datos_elemento() is True
    assert _elemento(tipo='game', hora=None, inning=3,
                     medio_inning='baja')._validar_datos_elemento() is True


def test_elemento_valida_orden_por_defecto_y_duracion_cero():
    """GU-UT-19: duración y orden no se validan en el modelo (los pone la vista)."""
    modelo = _elemento(duracion_estimada=0, orden=0)
    assert modelo._validar_datos_elemento() is True


def test_elemento_guion_id_cero_es_invalido():
    """GU-UT-20: guion 0 se trata como ausente."""
    assert _elemento(guion_id=0)._validar_datos_elemento() is False


# ---------------------------------------------------------------------------
# GU-UT-21 .. GU-UT-22 — helpers puros del modelo
# ---------------------------------------------------------------------------

def test_obtener_por_guion_ordenados_ordena_pregame_por_hora(monkeypatch):
    """GU-UT-21: pregame se ordena por hora y game por inning/medio."""
    modelo = ElementoGuionModel()

    def consultar(**filtros):
        if filtros.get('tipo') == 'pregame':
            return [
                {'id': 2, 'tipo': 'pregame', 'hora': '20:00', 'inning': None,
                 'medio_inning': None, 'contenido': 'Segundo', 'orden': 2},
                {'id': 1, 'tipo': 'pregame', 'hora': '18:30', 'inning': None,
                 'medio_inning': None, 'contenido': 'Primero', 'orden': 1},
            ]
        return [
            {'id': 4, 'tipo': 'game', 'hora': None, 'inning': 2,
             'medio_inning': 'alta', 'contenido': 'Cuarto', 'orden': 4},
            {'id': 3, 'tipo': 'game', 'hora': None, 'inning': 1,
             'medio_inning': 'baja', 'contenido': 'Tercero', 'orden': 3},
        ]

    monkeypatch.setattr(modelo, 'consultar', consultar)
    pregame, game = modelo.obtener_por_guion_ordenados(1)

    assert [e['id'] for e in pregame] == [1, 2]
    assert [e['id'] for e in game] == [3, 4]


def test_obtener_por_guion_ordenados_pregame_sin_hora_va_al_final(monkeypatch):
    """GU-UT-22: un pregame sin hora se ordena como '23:59', no revienta."""
    modelo = ElementoGuionModel()
    monkeypatch.setattr(
        modelo, 'consultar',
        lambda **filtros: [
            {'id': 1, 'tipo': 'pregame', 'hora': None, 'inning': None,
             'medio_inning': None, 'contenido': 'Sin hora', 'orden': 1},
            {'id': 2, 'tipo': 'pregame', 'hora': time(18, 30), 'inning': None,
             'medio_inning': None, 'contenido': 'Con hora', 'orden': 2},
        ] if filtros.get('tipo') == 'pregame' else [],
    )
    pregame, game = modelo.obtener_por_guion_ordenados(1)
    assert [e['id'] for e in pregame] == [2, 1]
    assert game == []
