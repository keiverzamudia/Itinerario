"""CP-INV-UI-01: recorrido de inventario en navegador real."""

import re
import uuid

import pymysql

from soporte_pruebas import TEST_DBS, credenciales
from soporte_ui import login


def _id_del_recurso(nombre):
    conn = pymysql.connect(database=TEST_DBS['estadio_db'], **credenciales())
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT id FROM recursos WHERE nombre = %s', (nombre,))
            fila = cur.fetchone()
            return fila[0] if fila else None
    finally:
        conn.close()


def test_panel_de_inventario_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)

    respuesta = page.goto(f'{base_url}/inventario/')

    assert respuesta.status == 200
    assert 'Error interno' not in page.content()
    assert page.locator('body').inner_text().strip()


def test_crear_y_ver_un_recurso(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    nombre = f'Recurso UI {uuid.uuid4().hex[:6]}'

    page.goto(f'{base_url}/inventario/crear')
    page.fill("input[name='nombre']", nombre)
    page.fill("textarea[name='descripcion']", 'Recurso creado desde Playwright')
    tipo = page.locator("select[name='tipo_id']")
    if tipo.count() > 0:
        tipo.select_option(index=1)
    page.fill("input[name='fecha_compra']", '2026-01-15')
    page.fill("input[name='costo']", '250.00')
    page.click("button[type='submit'], input[type='submit']")

    page.wait_for_url(re.compile(r'/inventario/?$'), timeout=15_000)
    assert nombre in page.content()

    recurso_id = _id_del_recurso(nombre)
    assert recurso_id is not None

    detalle = page.goto(f'{base_url}/inventario/ver/{recurso_id}')
    assert detalle.status == 200
    assert nombre in page.content()


def test_gestion_de_asignaciones_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)

    respuesta = page.goto(f'{base_url}/inventario/gestion-asignaciones')

    assert respuesta.status == 200
    assert 'Error interno' not in page.content()
