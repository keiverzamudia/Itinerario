"""CP-GT-UI-01: panel, modales y vistas de tareas en navegador real."""

from soporte_ui import login


def test_panel_de_tareas_y_modales(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)
    page.goto(f'{base_url}/gestion-tarea/')

    assert page.locator('#tablaTareas').is_visible()
    assert page.locator('[data-bs-target="#modalCrearTarea"]').is_visible()
    assert page.locator('[data-bs-target="#modalAsignarTarea"]').is_visible()

    page.locator('[data-bs-target="#modalCrearTarea"]').click()
    page.wait_for_selector('#modalCrearTarea.show', timeout=10_000)
    modal = page.locator('#modalCrearTarea')
    assert modal.locator('input[name="Nombre_Tarea"]').is_visible()
    assert modal.locator('textarea[name="Instruccion"]').is_visible()
    page.goto(f'{base_url}/gestion-tarea/')
    page.locator('[data-bs-target="#modalAsignarTarea"]').click()
    page.wait_for_selector('#modalAsignarTarea.show', timeout=10_000)
    asignar = page.locator('#modalAsignarTarea')
    assert asignar.locator('select[name="id_tarea"]').is_visible()
    assert asignar.locator('#asig_usuarios').is_visible()


def test_mis_tareas_y_seguimiento_cargan(page, base_url, e2e_credenciales):
    login(page, e2e_credenciales)

    mis_tareas = page.goto(f'{base_url}/gestion-tarea/mis-tareas')
    assert mis_tareas.status == 200
    assert 'Error interno' not in page.content()

    seguimiento = page.goto(f'{base_url}/gestion-tarea/seguimiento')
    assert seguimiento.status == 200
    assert page.locator('#tablaSeguimiento').count() > 0
