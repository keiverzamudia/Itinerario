"""CP-INV-UI-01: recorrido de inventario en navegador real."""

from soporte_ui import login


def test_panel_de_inventario_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)

    respuesta = page.goto(f'{base_url}/inventario/')

    assert respuesta.status == 200
    assert 'Error interno' not in page.content()
    assert page.locator('body').inner_text().strip()


def test_formulario_de_recurso_muestra_sus_campos(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/inventario/crear')

    assert page.locator("input[name='nombre']").is_visible()
    assert page.locator("select[name='tipo_id']").is_visible()
    assert page.locator("input[name='costo']").is_visible()


def test_gestion_de_asignaciones_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)

    respuesta = page.goto(f'{base_url}/inventario/gestion-asignaciones')

    assert respuesta.status == 200
    assert 'Error interno' not in page.content()
