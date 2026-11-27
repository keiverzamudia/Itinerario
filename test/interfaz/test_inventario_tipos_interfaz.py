"""CP-INV-UI-02: gestión de tipos de recurso desde el modal."""

from soporte_ui import login


def test_modal_de_tipos_se_abre(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/inventario/')
    page.wait_for_load_state('networkidle')

    disparador = page.locator("[data-bs-target='#formulario_tipo_activo']").first
    assert disparador.count() > 0
    disparador.click()

    modal = page.locator('#formulario_tipo_activo')
    page.wait_for_selector('#formulario_tipo_activo.show', timeout=10_000)
    assert modal.is_visible()
    assert modal.locator('#nombre_tipo_activo').count() > 0
    assert modal.locator('#descripcion_tipo_activo').count() > 0


def test_tabla_de_tipos_se_renderiza(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/inventario/')

    tabla = page.locator('#tablaTiposActivo, table').first
    assert tabla.count() > 0
    assert 'Error interno' not in page.content()
