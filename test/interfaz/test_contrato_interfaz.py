"""CP-CON-UI-01: contratos en navegador real."""

from soporte_ui import login


def test_contrato_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/contratos/')

    assert page.locator('body').is_visible()
    assert 'Internal Server Error' not in page.content()
    assert 'Traceback' not in page.content()


def test_contrato_muestra_elementos(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/contratos/')

    assert page.locator('table, h1, h2').first.is_visible()


def test_contrato_accion_consultar(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/contratos/')

    boton = page.locator("button:has-text('Consultar'), input[type='submit']").first
    if boton.count() > 0:
        boton.click()
        assert page.locator('body').is_visible()
        assert 'Internal Server Error' not in page.content()
