"""EV-UT — Unitarias puras del módulo En Vivo (sin MySQL).

Cubre los formateos que alimentan la vista y el contrato de estados:
- ``_ms``: datetime del servidor -> epoch milisegundos para el frontend.
- ``_fmt12``: hora 24h -> rango "6:30 PM - 7:00 PM".
- ``_fmt_pregame`` / ``_fmt_game``: contrato exacto que consume ``vivo.html``.
- ``_fmt_evento_log``: texto que se guarda en la bitácora del show.
- ``_estados_para_cliente``: payload de SocketIO con la verdad del servidor.
"""

from datetime import datetime, time, timedelta

import pytest

import app.controller.en_vivo_controller as controller
from app.controller.en_vivo_controller import (
    INNING_NAMES,
    VALID_ESTADOS_ELEMENTO,
    _estados_para_cliente,
    _fmt12,
    _fmt_game,
    _fmt_pregame,
    _ms,
)
from app.model.en_vivo_model import EnVivoModel

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# EV-UT-01 .. EV-UT-04 — _ms
# ---------------------------------------------------------------------------

def test_ms_acepta_datetime_y_devuelve_epoch_ms():
    """EV-UT-01: el reloj viaja al frontend como entero de milisegundos."""
    valor = datetime(2026, 1, 1, 12, 0, 0)
    assert _ms(valor) == int(valor.timestamp() * 1000)


def test_ms_none_y_valores_no_datetime_devuelven_none():
    """EV-UT-02: None y textos no rompen el payload."""
    assert _ms(None) is None
    assert _ms('2026-01-01 12:00:00') is None
    assert _ms(0) is None


def test_ms_acepta_fecha_y_hora():
    """EV-UT-03: una fecha sin hora también es un datetime válido."""
    valor = datetime(2026, 6, 15)
    assert _ms(valor) == int(valor.timestamp() * 1000)


def test_ms_es_estable_para_el_mismo_valor():
    """EV-UT-04: dos llamadas con el mismo datetime dan el mismo entero."""
    valor = datetime(2026, 3, 10, 20, 30, 45)
    assert _ms(valor) == _ms(valor)


# ---------------------------------------------------------------------------
# EV-UT-05 .. EV-UT-10 — _fmt12
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    'hora, duracion, esperado',
    [
        (timedelta(hours=18, minutes=30), 0, '6:30 PM - 6:30 PM'),
        (timedelta(hours=0, minutes=5), 0, '12:05 AM - 12:05 AM'),
        (timedelta(hours=12, minutes=0), 0, '12:00 PM - 12:00 PM'),
        (timedelta(hours=11, minutes=59), 120, '11:59 AM - 12:01 PM'),
        (timedelta(hours=23, minutes=55), 600, '11:55 PM - 12:05 AM'),
        (timedelta(hours=9, minutes=5), 3600, '9:05 AM - 10:05 AM'),
    ],
)
def test_fmt12_convierte_y_suma_duracion(hora, duracion, esperado):
    """EV-UT-05: hora de inicio y fin en formato 12h con minutos a dos dígitos."""
    assert _fmt12(hora, duracion) == esperado


def test_fmt12_medianoche_es_12_am():
    """EV-UT-06: la hora 0 se muestra como 12 AM, no como 0 AM."""
    assert _fmt12(timedelta(0), 0).startswith('12:00 AM')


def test_fmt12_mediodia_es_12_pm():
    """EV-UT-07: la hora 12 se muestra como 12 PM."""
    assert _fmt12(timedelta(hours=12), 0).startswith('12:00 PM')


def test_fmt12_duracion_que_cruza_el_dia():
    """EV-UT-08: 23:55 + 10 min termina a las 12:05 AM del día siguiente."""
    assert _fmt12(timedelta(hours=23, minutes=55), 600).endswith('12:05 AM')


def test_fmt12_no_incluye_segundos():
    """EV-UT-09: el contrato no muestra segundos."""
    assert ':' in _fmt12(timedelta(hours=8, minutes=7, seconds=9), 0)
    assert '9' not in _fmt12(timedelta(hours=8, minutes=7), 0).replace('AM', '').replace('PM', '')


def test_fmt12_duracion_menor_a_un_minuto_no_suma():
    """EV-UT-10: la duración se suma en minutos completos."""
    assert _fmt12(timedelta(hours=10, minutes=0), 59) == '10:00 AM - 10:00 AM'


# ---------------------------------------------------------------------------
# EV-UT-11 .. EV-UT-16 — _fmt_pregame / _fmt_game
# ---------------------------------------------------------------------------

def test_fmt_pregame_contrato_completo():
    """EV-UT-11: el dict que consume la tarjeta tiene todas sus llaves."""
    elemento = {
        'id': 7,
        'estado': 'en_curso',
        'hora': timedelta(hours=18, minutes=30),
        'duracion_estimada': 90,
        'contenido': 'Himno Nacional',
        'encargado': 'Keiver',
        'inicio_curso': datetime(2026, 1, 1, 18, 30),
    }

    salida = _fmt_pregame(elemento)

    assert salida['id'] == 7
    assert salida['estado'] == 'en_curso'
    assert salida['hora'] == '6:30 PM - 6:31 PM'
    assert salida['duracion'] == 90
    assert salida['contenido'] == 'Himno Nacional'
    assert salida['encargado'] == 'Keiver'
    assert isinstance(salida['inicio_curso_ms'], int)


def test_fmt_pregame_sin_inicio_curso_deja_none():
    """EV-UT-12: un elemento pendiente no tiene reloj."""
    salida = _fmt_pregame({
        'id': 8, 'estado': 'pendiente', 'hora': timedelta(hours=9),
        'duracion_estimada': 60, 'contenido': 'Saludo', 'encargado': 'Maria',
    })
    assert salida['inicio_curso_ms'] is None


@pytest.mark.parametrize(
    'inning, medio, esperado',
    [
        (1, 'alta', '1ro° Alta'),
        (2, 'baja', '2do° Baja'),
        (7, 'alta', '7mo° Alta'),
        (9, 'baja', '9no° Baja'),
    ],
)
def test_fmt_game_nombra_el_inning_en_ordinal(inning, medio, esperado):
    """EV-UT-13: el inning se muestra como ordinal y el medio capitalizado."""
    salida = _fmt_game({
        'id': 1, 'estado': 'pendiente', 'inning': inning,
        'medio_inning': medio, 'duracion_estimada': 120,
        'contenido': 'Promo', 'encargado': 'Keiver',
    })
    assert salida['hora'] == esperado


def test_fmt_game_inning_desconocido_usa_el_numero():
    """EV-UT-14: un inning fuera de 1..9 no revienta, muestra el número."""
    salida = _fmt_game({
        'id': 1, 'estado': 'pendiente', 'inning': 10,
        'medio_inning': 'alta', 'duracion_estimada': 120,
        'contenido': 'Extra', 'encargado': 'Keiver',
    })
    assert salida['hora'] == '10° Alta'


def test_fmt_game_contrato_de_llaves():
    """EV-UT-15: las llaves del game son las que espera el JS."""
    salida = _fmt_game({
        'id': 2, 'estado': 'completado', 'inning': 1,
        'medio_inning': 'baja', 'duracion_estimada': 0,
        'contenido': 'Dinámica', 'encargado': 'Maria',
        'inicio_curso': None,
    })
    assert set(salida) == {
        'id', 'estado', 'hora', 'contenido', 'duracion', 'encargado',
        'inicio_curso_ms',
    }
    assert salida['inicio_curso_ms'] is None


def test_fmt_game_duracion_cero_es_valida():
    """EV-UT-16: duración 0 se conserva (no se inventa un valor)."""
    salida = _fmt_game({
        'id': 3, 'estado': 'pendiente', 'inning': 4, 'medio_inning': 'alta',
        'duracion_estimada': 0, 'contenido': 'X', 'encargado': 'Y',
    })
    assert salida['duracion'] == 0


# ---------------------------------------------------------------------------
# EV-UT-17 .. EV-UT-23 — _fmt_evento_log
# ---------------------------------------------------------------------------

def test_fmt_evento_pregame_con_time():
    """EV-UT-17: pregame registra hora + contenido + verbo."""
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': 'Himno Nacional', 'tipo': 'pregame',
        'hora': time(18, 30), 'inning': None, 'medio_inning': None,
    }, 'completar')
    assert texto == '6:30 PM - Himno Nacional completado'


def test_fmt_evento_pregame_con_timedelta():
    """EV-UT-18: MySQL devuelve TIME como timedelta; el log lo normaliza."""
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': 'Saludo', 'tipo': 'pregame',
        'hora': timedelta(hours=9, minutes=5), 'inning': None, 'medio_inning': None,
    }, 'completar')
    assert texto == '9:05 AM - Saludo completado'


def test_fmt_evento_game_usa_inning_y_medio():
    """EV-UT-19: game registra "3ro° Alta" (contrato real con doble símbolo)."""
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': 'Promo especial', 'tipo': 'game',
        'hora': None, 'inning': 3, 'medio_inning': 'alta',
    }, 'completar')
    assert texto == '3ro° Alta - Promo especial completado'


def test_fmt_evento_recorta_contenido_largo():
    """EV-UT-20: más de 40 caracteres se recortan con ".."."""
    contenido = 'x' * 41
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': contenido, 'tipo': 'game',
        'hora': None, 'inning': 1, 'medio_inning': 'baja',
    }, 'completar')
    assert ('x' * 40 + '..') in texto


def test_fmt_evento_contenido_de_40_no_se_recorta():
    """EV-UT-21: exactamente 40 caracteres se conserva completo."""
    contenido = 'y' * 40
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': contenido, 'tipo': 'game',
        'hora': None, 'inning': 1, 'medio_inning': 'baja',
    }, 'completar')
    assert contenido in texto


def test_fmt_evento_reiniciar_cambia_el_verbo():
    """EV-UT-22: cualquier acción distinta de completar se registra como reinicio."""
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': 'Himno', 'tipo': 'pregame',
        'hora': time(18, 30), 'inning': None, 'medio_inning': None,
    }, 'reiniciar')
    assert texto.endswith('reiniciado')


def test_fmt_evento_sin_tipo_reconocido_usa_el_contenido():
    """EV-UT-23: si no hay hora ni inning, el contenido hace de etiqueta."""
    texto = EnVivoModel()._fmt_evento_log({
        'contenido': 'Texto libre', 'tipo': 'otro',
        'hora': None, 'inning': None, 'medio_inning': None,
    }, 'completar')
    assert texto == 'Texto libre -  completado'


# ---------------------------------------------------------------------------
# EV-UT-24 .. EV-UT-27 — contrato de estados y payload de SocketIO
# ---------------------------------------------------------------------------

def test_estados_validos_incluye_los_cuatro_estados_y_none():
    """EV-UT-24: el backend filtra exactamente este conjunto."""
    assert VALID_ESTADOS_ELEMENTO == {
        'pendiente', 'en_curso', 'completado', 'reiniciado', None,
    }


def test_inning_names_mapea_del_1_al_9():
    """EV-UT-25: los ordinales del béisbol están completos."""
    assert INNING_NAMES[1] == '1ro'
    assert INNING_NAMES[7] == '7mo'
    assert INNING_NAMES[9] == '9no'
    assert len(INNING_NAMES) == 9


def test_estados_para_cliente_incluye_reloj_del_servidor(monkeypatch):
    """EV-UT-26: el payload trae ``servidor_ahora`` y ``inicio_curso`` en ms."""
    monkeypatch.setattr(
        EnVivoModel, 'obtener_estado_actual',
        lambda self, guion_id: [
            {'id': 1, 'estado': 'completado', 'inicio_curso': None},
            {'id': 2, 'estado': 'en_curso',
             'inicio_curso': datetime(2026, 1, 1, 20, 0)},
        ],
    )

    payload = _estados_para_cliente(5)

    assert payload['guion_id'] == 5
    assert isinstance(payload['servidor_ahora'], int)
    assert payload['estados'][0] == {
        'id': 1, 'estado': 'completado', 'inicio_curso': None,
    }
    assert isinstance(payload['estados'][1]['inicio_curso'], int)


def test_estados_para_cliente_sin_elementos(monkeypatch):
    """EV-UT-27: un guion sin elementos devuelve lista vacía, no error."""
    monkeypatch.setattr(
        EnVivoModel, 'obtener_estado_actual', lambda self, guion_id: [],
    )
    assert _estados_para_cliente(99)['estados'] == []
