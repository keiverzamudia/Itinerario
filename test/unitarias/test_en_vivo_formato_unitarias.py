# python -m pytest "Pruebas de modulo de guion y en vivo/unitarias/test_envivo_unitaria.py" -v

"""Pruebas unitarias del modulo EN VIVO (formato balance).

Se prueban las funciones de formato/reloj del controlador y el contrato que
arma el estado para el frontend, sin tocar MySQL.
"""
from datetime import datetime, timedelta

from app.controller.en_vivo_controller import (
    _estados_para_cliente,
    _fmt12,
    _fmt_game,
    _fmt_pregame,
    _ms,
)
from app.model.en_vivo_model import EnVivoModel


def test_ms_none_devuelve_none():
    assert _ms(None) is None


def test_ms_datetime_devuelve_epoch_en_milisegundos():
    valor = datetime(2026, 1, 1, 12, 0, 0)
    assert _ms(valor) == int(valor.timestamp() * 1000)


def test_ms_texto_inesperado_devuelve_none():
    assert _ms('2026-01-01') is None


def test_fmt12_manana_sin_duracion():
    assert _fmt12(timedelta(hours=11, minutes=5), 0) == '11:05 AM - 11:05 AM'


def test_fmt12_tarde_con_duracion():
    assert _fmt12(timedelta(hours=18, minutes=30), 90) == '6:30 PM - 6:31 PM'


def test_fmt12_medianoche_cruza_al_dia_siguiente():
    assert _fmt12(timedelta(0), 3600) == '12:00 AM - 1:00 AM'


def test_fmt_pregame_mapea_campos_y_reloj():
    elemento = {
        'id': 1,
        'estado': 'pendiente',
        'hora': timedelta(hours=18, minutes=30),
        'duracion_estimada': 120,
        'contenido': 'Himno nacional',
        'encargado': 'Keiver',
        'inicio_curso': None,
    }
    data = _fmt_pregame(elemento)
    assert data['id'] == 1
    assert data['hora'] == '6:30 PM - 6:32 PM'
    assert data['duracion'] == 120
    assert data['inicio_curso_ms'] is None


def test_fmt_game_mapea_inning_y_reloj():
    inicio = datetime(2026, 1, 1, 19, 0, 0)
    elemento = {
        'id': 2,
        'estado': 'en_curso',
        'inning': 1,
        'medio_inning': 'alta',
        'duracion_estimada': 90,
        'contenido': 'Promo especial',
        'encargado': 'Maria',
        'inicio_curso': inicio,
    }
    data = _fmt_game(elemento)
    assert data['hora'] == '1ro\u00b0 Alta'
    assert data['inicio_curso_ms'] == int(inicio.timestamp() * 1000)


def test_estados_para_cliente_expone_contrato(monkeypatch):
    monkeypatch.setattr(
        EnVivoModel,
        'obtener_estado_actual',
        lambda self, guion_id: [
            {'id': 1, 'estado': 'en_curso', 'inicio_curso': None},
            {'id': 2, 'estado': 'pendiente', 'inicio_curso': None},
        ],
    )
    data = _estados_para_cliente(9)
    assert data['guion_id'] == 9
    assert isinstance(data['servidor_ahora'], int)
    assert data['estados'] == [
        {'id': 1, 'estado': 'en_curso', 'inicio_curso': None},
        {'id': 2, 'estado': 'pendiente', 'inicio_curso': None},
    ]


def test_estados_para_cliente_convierte_inicio_curso_a_ms(monkeypatch):
    inicio = datetime(2026, 1, 1, 20, 0, 0)
    monkeypatch.setattr(
        EnVivoModel,
        'obtener_estado_actual',
        lambda self, guion_id: [
            {'id': 3, 'estado': 'en_curso', 'inicio_curso': inicio},
        ],
    )
    data = _estados_para_cliente(9)
    assert data['estados'][0]['inicio_curso'] == int(inicio.timestamp() * 1000)

