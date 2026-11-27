"""EV-UI — Interfaz real del módulo En Vivo con Playwright.

Se activa solo con ``E2E=1``. Demuestra el recorrido del operador en Chromium:
doble clic para avanzar, botón ↩ para retroceder y Finalizar. También comprueba
que el layout móvil no desborda.

No usa fixtures de base de datos: crea el guion por la interfaz real y lo
publica, igual que lo haría el operador. Así el E2E no compite con la clonación
de bases del servidor de pruebas.
"""

import re
import uuid

import pytest
from playwright.sync_api import expect

from soporte_ui import login

pytestmark = [pytest.mark.ui]


def _confirmar_sweetalert(page):
    confirmar = page.locator('.swal2-confirm')
    expect(confirmar).to_be_visible(timeout=10_000)
    confirmar.click()


def _cerrar_show_si_hay(page):
    page.goto('/en-vivo/')
    finalizar = page.locator('a[href*="/en-vivo/finalizar/"]')
    if finalizar.count():
        page.goto(finalizar.first.get_attribute('href'))
        page.wait_for_load_state('domcontentloaded')


def _crear_guion_publicado(page, nombre, horas=('18:30', '18:45')):
    """Crea un guion con un pregame por hora y lo publica por la UI."""
    page.goto('/guiones/crear')
    page.fill('#nombre', nombre)
    page.fill('#tiempo_inning', '2,00')
    page.click('button[type="submit"]')
    _confirmar_sweetalert(page)
    page.wait_for_url(re.compile(r'/guiones/agregar-elemento/\d+'))
    guion_id = int(page.url.rstrip('/').rsplit('/', 1)[1])

    for indice, hora in enumerate(horas, start=1):
        page.select_option('#tipoSelect', 'pregame')
        page.fill('#horaInput', hora)
        page.fill('#contenido', f'Elemento UI {indice}')
        page.fill('#duracion_estimada', '60')
        page.click('button[name="submit"]')
        _confirmar_sweetalert(page)
        page.wait_for_load_state('domcontentloaded')
        expect(page.locator('body')).to_contain_text(f'Elemento UI {indice}')

    page.goto(f'/guiones/publicar/{guion_id}')
    page.click('button[type="submit"]')
    page.wait_for_url(re.compile(r'/guiones/$'))
    return guion_id


def test_en_vivo_carga_para_un_operador(page, e2e_credenciales):
    """EV-UI-01: el índice carga con sesión real."""
    login(page, e2e_credenciales)

    respuesta = page.goto('/en-vivo/')
    assert respuesta.status == 200
    assert page.title()
    expect(page.locator('body')).to_contain_text('En Vivo')
    assert 'Error interno' not in page.content()


def test_operador_avanza_retrocede_y_finaliza(page, e2e_credenciales):
    """EV-UI-02: doble clic avanza; ↩ retrocede; Finalizar cierra."""
    login(page, e2e_credenciales)
    _cerrar_show_si_hay(page)
    guion_id = _crear_guion_publicado(page, f'UI Vivo {uuid.uuid4().hex[:6]}')

    page.goto(f'/en-vivo/iniciar/{guion_id}')
    page.wait_for_url(re.compile(rf'/en-vivo/{guion_id}$'))

    hero = page.locator('.elemento[data-estado="en_curso"]')
    expect(hero).to_have_count(1)
    expect(page.locator('body')).to_contain_text('EN VIVO')
    expect(page.locator('body')).to_contain_text('Elemento UI 1')

    # Doble clic = avanzar exactamente un elemento.
    hero.dblclick()
    expect(page.locator('.elemento[data-estado="completado"]')).to_have_count(
        1, timeout=15_000,
    )
    expect(page.locator('.elemento[data-estado="en_curso"]')).to_have_count(
        1, timeout=15_000,
    )
    expect(page.locator('.elemento[data-estado="en_curso"]')).to_contain_text(
        'Elemento UI 2',
    )

    # ↩ sobre el completado = cascada: vuelve a en_curso y el siguiente a pendiente.
    page.locator('.elemento[data-estado="completado"] .undo-btn').click()
    expect(page.locator('.elemento[data-estado="completado"]')).to_have_count(
        0, timeout=15_000,
    )
    expect(page.locator('.elemento[data-estado="en_curso"]')).to_have_count(1)
    expect(page.locator('.elemento[data-estado="en_curso"]')).to_contain_text(
        'Elemento UI 1',
    )

    # Finalizar pide confirmación (SweetAlert) y vuelve al índice.
    page.click('#btnFinalizar')
    _confirmar_sweetalert(page)
    page.wait_for_url(re.compile(r'/en-vivo/$'), timeout=15_000)


def test_en_vivo_movil_sin_desbordamiento(page, e2e_credenciales):
    """EV-UI-03: en 390x844 la vista en vivo no desborda horizontalmente."""
    login(page, e2e_credenciales)
    _cerrar_show_si_hay(page)
    guion_id = _crear_guion_publicado(
        page, f'UI Movil {uuid.uuid4().hex[:6]}', horas=('19:00',),
    )

    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'/en-vivo/iniciar/{guion_id}')
    page.wait_for_url(re.compile(rf'/en-vivo/{guion_id}$'))

    desborda = page.evaluate(
        '() => document.documentElement.scrollWidth > window.innerWidth'
    )
    assert not desborda
    assert 'Error interno' not in page.content()
