"""CP-BAL-UI-01: balance en escritorio y móvil."""

from soporte_ui import login


def test_balance_carga_y_elementos(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/balance/')

    assert page.locator('body').is_visible()
    assert page.title() != ''
    assert page.locator('body').inner_text().strip()


def test_balance_responsivo_movil(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{base_url}/balance/')

    desborda = page.evaluate(
        '() => document.documentElement.scrollWidth > window.innerWidth'
    )
    assert not desborda


def test_balance_escritorio_fullhd(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.set_viewport_size({'width': 1920, 'height': 1080})
    page.goto(f'{base_url}/balance/')

    assert page.locator('body').is_visible()
