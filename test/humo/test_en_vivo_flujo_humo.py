"""EV-SM — Humo del módulo En Vivo.

Objetivo: confirmar en segundos que el índice, la vista en vivo y las APIs
responden sin 500. Las reglas de secuencia viven en integración/aceptación.
"""

import uuid
from datetime import date

import pytest

pytestmark = [pytest.mark.smoke, pytest.mark.db]


def test_en_vivo_carga_para_superadmin(client, superadmin):
    """EV-SM-01: el índice responde y no muestra error interno."""
    respuesta = client.get('/en-vivo/')
    assert respuesta.status_code == 200
    assert b'Error interno' not in respuesta.data


def test_iniciar_ver_y_finalizar_sin_500(client, superadmin, crear_guion_completo):
    """EV-SM-02: recorrido mínimo del show."""
    guion_id = crear_guion_completo(nombre=f'Humo Vivo {uuid.uuid4().hex[:6]}')

    inicio = client.get(f'/en-vivo/iniciar/{guion_id}')
    assert inicio.status_code == 302

    vista = client.get(f'/en-vivo/{guion_id}')
    assert vista.status_code == 200
    assert b'Error interno' not in vista.data

    estado = client.get(f'/en-vivo/api/estado-actual/{guion_id}')
    assert estado.status_code == 200
    assert 'estados' in estado.get_json()

    cierre = client.get(f'/en-vivo/finalizar/{guion_id}')
    assert cierre.status_code == 302
    assert client.get(f'/en-vivo/{guion_id}').status_code == 302


def test_apis_json_no_devuelven_500(client, superadmin):
    """EV-SM-03: estado, guiones por fecha y sincronización vacía."""
    assert client.get('/en-vivo/api/estado-actual/1').status_code == 200

    por_fecha = client.post(
        '/en-vivo/api/guiones-por-fecha', json={'fecha': date.today().isoformat()},
    )
    assert por_fecha.status_code == 200
    assert 'guiones' in por_fecha.get_json()

    sin_json = client.post('/en-vivo/api/sincronizar/1')
    assert sin_json.status_code < 500


def test_id_inexistente_redirige_sin_500(client, superadmin):
    """EV-SM-04: un guion inexistente vuelve al índice."""
    assert client.get('/en-vivo/99999999').status_code == 302
    assert client.get('/en-vivo/log/99999999').status_code == 302


def test_rutas_principales_no_devuelven_500(client, superadmin, crear_guion):
    """EV-SM-05: índice y bitácora de un guion real están de pie."""
    guion_id = crear_guion(nombre=f'Humo Log {uuid.uuid4().hex[:6]}')

    for ruta in ('/en-vivo/', f'/en-vivo/log/{guion_id}'):
        respuesta = client.get(ruta)
        assert respuesta.status_code in (200, 302), ruta
        assert b'Error interno' not in respuesta.data, ruta
