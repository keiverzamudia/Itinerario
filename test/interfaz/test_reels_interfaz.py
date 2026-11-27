"""CP-REL-UI-01: panel y alta de reels en navegador real."""

import re
import uuid

from soporte_ui import login


def test_panel_de_reels_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)

    respuesta = page.goto(f'{base_url}/reels/')

    assert respuesta.status == 200
    assert 'Error interno' not in page.content()
    assert page.locator('body').inner_text().strip()


def test_formulario_de_reel_muestra_sus_campos(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/reels/crear')

    assert page.locator("input[name='nombre']").count() > 0
    assert page.locator("input[name='duracion_total']").count() > 0


def test_crear_un_reel_desde_la_interfaz(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    nombre = f'Reel UI {uuid.uuid4().hex[:6]}'

    page.goto(f'{base_url}/reels/crear')
    page.fill("input[name='nombre']", nombre)
    duracion = page.locator("input[name='duracion_total']")
    if duracion.count() > 0:
        duracion.evaluate("(el, v) => { el.value = v; }", '1,30')

    # La pantalla exige al menos un video antes de guardar el reel.
    page.locator('#agregarVideoBtn').click()
    fila = page.locator('.video-input-group').last
    fila.locator('.temp-nombre').fill('Video de prueba')
    fila.locator('.temp-duracion').evaluate("(el, v) => { el.value = v; }", '0,30')
    fila.locator('.agregar-temp-video').click()

    page.click("button[type='submit'], input[type='submit']")
    confirmar = page.locator('.swal2-confirm')
    if confirmar.count() > 0:
        confirmar.click()

    page.wait_for_url(re.compile(r'/reels/?$'), timeout=20_000)
    assert nombre in page.content()
