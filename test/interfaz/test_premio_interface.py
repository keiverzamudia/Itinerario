"""CP-PRE-UI-01: catálogo de premios en escritorio y móvil."""

from soporte_ui import login


def test_premio_escritorio_y_elementos_clave(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.set_viewport_size({'width': 1920, 'height': 1080})
    page.goto(f'{base_url}/premio/')
    page.wait_for_load_state('networkidle')

    assert page.locator('#kpi-pendientes').is_visible()
    assert page.locator('#kpi-entregados').is_visible()
    assert page.locator('#pos-buscador').is_visible()
    assert page.locator('#contenedor-catalogo').count() > 0

    page.locator('#btnNuevoPremio').click()
    page.wait_for_selector('#modalPremio.show', timeout=10_000)
    assert page.locator('#modalPremio').is_visible()


def test_premio_responsivo_movil(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{base_url}/premio/')

    desborda = page.evaluate(
        '() => document.documentElement.scrollWidth > document.documentElement.clientWidth'
    )
    assert not desborda
