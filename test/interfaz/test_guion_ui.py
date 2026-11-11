"""GU-UI — Pruebas de interfaz del módulo guion con Playwright.

Se ejecutan contra un servidor real (el `conftest.py` de esta carpeta lo
levanta) y contra la BD real configurada en `.env`. Por eso están aisladas:

    E2E=1 pytest test/interfaz -m ui
    E2E=EMAIL=... E2E_PASSWORD=... E2E=1 pytest test/interfaz

El login real usa las credenciales de las variables de entorno. Si no están
definidas, las pruebas se marcan como omitidas (no fallan la suite).
"""
import os
import re
import uuid

import pytest
from playwright.sync_api import Page, expect

EMAIL = os.environ.get('E2E_EMAIL')
PASSWORD = os.environ.get('E2E_PASSWORD')

pytestmark = [
    pytest.mark.ui,
    pytest.mark.skipif(
        not (EMAIL and PASSWORD),
        reason='Definir E2E_EMAIL y E2E_PASSWORD para ejecutar la interfaz de guion',
    ),
]


def _login(page: Page) -> None:
    """Login real leyendo el CAPTCHA del DOM (no se desactiva nada)."""
    page.goto('/auth/login')
    tiles = page.locator('.captcha-tile')
    expect(tiles).to_have_count(4)
    codigo = ''.join(texto.strip() for texto in tiles.all_text_contents())

    page.fill('#email', EMAIL)
    page.fill('#password', PASSWORD)
    page.fill('#captcha_text', codigo)
    page.click('#btnLogin')
    page.wait_for_url(re.compile(r'/dashboard'), timeout=30_000)


def _crear_guion_por_ui(page: Page) -> tuple[str, int]:
    """Crea un guion desde el formulario y devuelve (nombre, id)."""
    nombre = f'UI {uuid.uuid4().hex[:6]}'
    page.goto('/guiones/crear')
    page.fill('#nombre', nombre)
    page.fill('#tiempo_inning', '2,00')
    page.get_by_role('button', name=re.compile(r'Crear Gui[oó]n', re.I)).click()
    # el formulario confirma con SweetAlert antes de enviar
    page.get_by_role('button', name=re.compile(r'S[ií], crear', re.I)).click()
    page.wait_for_url(re.compile(r'/guiones/agregar-elemento/\d+'), timeout=15_000)

    guion_id = int(page.url.rstrip('/').rsplit('/', 1)[1])
    return nombre, guion_id


def test_dashboard_de_guiones_carga(page: Page):
    """GU-UI-01: un operador autenticado ve la gestión de guiones."""
    _login(page)
    page.goto('/guiones/')
    expect(page.get_by_role('heading', name=re.compile(r'Gesti[oó]n de Guiones', re.I))).to_be_visible()
    expect(page.get_by_role('link', name=re.compile(r'Nuevo Gui[oó]n', re.I))).to_be_visible()


def test_formulario_de_creacion_tiene_sus_campos(page: Page):
    """GU-UI-02: nombre y tiempo de inning están disponibles."""
    _login(page)
    page.goto('/guiones/crear')
    expect(page.locator('#nombre')).to_be_visible()
    expect(page.locator('#tiempo_inning')).to_be_visible()
    expect(page.get_by_role('button', name=re.compile(r'Crear Gui[oó]n', re.I))).to_be_visible()


def test_crear_guion_desde_la_interfaz(page: Page):
    """GU-UI-03: el formulario crea el guion y lleva a agregar elementos."""
    _login(page)
    nombre, guion_id = _crear_guion_por_ui(page)

    expect(page.locator('#tipoSelect')).to_be_visible()
    expect(page.locator('#contenido')).to_be_visible()
    assert nombre in page.content()

    # limpieza: borrado lógico del guion creado por la prueba
    page.goto(f'/guiones/eliminar/{guion_id}')
    page.wait_for_url(re.compile(r'/guiones/$'), timeout=15_000)
    expect(page.get_by_role('heading', name=re.compile(r'Gesti[oó]n de Guiones', re.I))).to_be_visible()


def test_previsualizar_un_guion_creado(page: Page):
    """GU-UI-04: la vista previa se abre desde la UI."""
    _login(page)
    nombre, guion_id = _crear_guion_por_ui(page)

    page.goto(f'/guiones/previsualizar/{guion_id}')
    expect(page.locator('body')).to_contain_text(nombre.split(' - ')[0])
    expect(page.get_by_role('link', name=re.compile(r'Volver', re.I))).to_be_visible()

    page.goto(f'/guiones/eliminar/{guion_id}')
    page.wait_for_url(re.compile(r'/guiones/$'), timeout=15_000)
