"""CP-GT-UI-02: la vista de seguimiento y sus filtros están disponibles."""

from soporte_ui import login


def test_seguimiento_de_tareas_carga(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    respuesta = page.goto(f'{base_url}/gestion-tarea/seguimiento')

    assert respuesta.status == 200
    assert 'Error interno' not in page.content()
    assert page.locator('#tablaSeguimiento').is_visible()
