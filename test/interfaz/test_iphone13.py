"""CP-UI-MOV-01: las vistas principales no desbordan en un móvil."""

from soporte_ui import login


def test_dashboard_no_desborda_en_movil(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{base_url}/dashboard')

    desborda = page.evaluate(
        '() => document.documentElement.scrollWidth > window.innerWidth'
    )
    assert not desborda


def test_inventario_no_desborda_en_movil(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{base_url}/inventario/')

    desborda = page.evaluate(
        '() => document.documentElement.scrollWidth > window.innerWidth'
    )
    assert not desborda
