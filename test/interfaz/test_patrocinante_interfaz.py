"""CP-PAT-UI-01: patrocinadores en navegador real."""

from soporte_ui import login


def test_patrocinador_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/patrocinador/')

    assert page.locator('body').is_visible()
    assert 'Internal Server Error' not in page.content()
    assert 'Traceback' not in page.content()


def test_patrocinador_muestra_elementos(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/patrocinador/')

    assert page.locator('table, h1, h2').first.is_visible()


def test_patrocinador_accion_consultar(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/patrocinador/')

    boton = page.locator("button:has-text('Consultar'), input[type='submit']").first
    if boton.count() > 0:
        boton.click()
        assert page.locator('body').is_visible()
        assert 'Internal Server Error' not in page.content()
