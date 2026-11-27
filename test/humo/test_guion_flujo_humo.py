"""GU-SM — Humo del módulo Guion.

Objetivo: en segundos, confirmar que las vistas principales están de pie y que
ninguna ruta devuelve 500. No sustituye a integración ni a aceptación.
"""

import uuid

import pytest

pytestmark = [pytest.mark.smoke, pytest.mark.db]


def test_guion_carga_para_superadmin(client, superadmin):
    """GU-SM-01: el dashboard responde y no muestra error interno."""
    respuesta = client.get('/guiones/')
    assert respuesta.status_code == 200
    assert b'Error interno' not in respuesta.data


def test_rutas_get_principales_no_devuelven_500(client, superadmin, crear_guion):
    """GU-SM-02: todas las vistas del ciclo de vida están de pie."""
    guion_id = crear_guion(nombre=f'Humo {uuid.uuid4().hex[:6]}')

    for ruta in (
        '/guiones/',
        '/guiones/crear',
        f'/guiones/editar/{guion_id}',
        f'/guiones/previsualizar/{guion_id}',
        f'/guiones/publicar/{guion_id}',
        f'/guiones/agregar-elemento/{guion_id}',
        f'/guiones/replicar/{guion_id}',
    ):
        respuesta = client.get(ruta)
        assert respuesta.status_code in (200, 302), ruta
        assert b'Error interno' not in respuesta.data, ruta


def test_id_inexistente_redirige_sin_500(client, superadmin):
    """GU-SM-03: un id que no existe vuelve al dashboard, no explota."""
    respuesta = client.get('/guiones/previsualizar/99999999')
    assert respuesta.status_code == 302
    assert '/guiones/' in respuesta.headers['Location']


def test_post_vacio_no_devuelve_500(client, superadmin):
    """GU-SM-04: formularios vacíos se responden con validación."""
    respuesta = client.post('/guiones/crear', data={})
    assert respuesta.status_code < 500


def test_verificar_nombre_responde_json(client, superadmin):
    """GU-SM-05: el endpoint que consume el JS está disponible."""
    respuesta = client.post('/guiones/verificar-nombre', data={'nombre': 'Humo'})
    assert respuesta.status_code == 200
    assert 'existe' in respuesta.get_json()


def test_crear_minimo_y_previsualizar(client, superadmin):
    """GU-SM-06: recorrido mínimo crear -> previsualizar."""
    respuesta = client.post(
        '/guiones/crear',
        data={'nombre': f'Humo Flujo {uuid.uuid4().hex[:6]}'},
    )
    assert respuesta.status_code == 302

    destino = respuesta.headers['Location']
    assert '/guiones/agregar-elemento/' in destino
    assert client.get(destino).status_code == 200
