# python -m pytest "Pruebas de modulo de guion y en vivo/interface/test_guion_interface.py" -v --headed
# Requiere: python run.py en otra terminal, E2E=1, E2E_EMAIL y E2E_PASSWORD.

"""Pruebas de interfaz del modulo guion con Playwright (formato balance)."""
import re
import uuid

from playwright.sync_api import Page, expect


def _login(page: Page, base_url: str, credenciales):
    email, password = credenciales
    page.goto(f'{base_url}/auth/login')
    tiles = page.locator('.captcha-tile')
    expect(tiles).to_have_count(4)
    codigo = ''.join(texto.strip() for texto in tiles.all_text_contents())

    page.fill('#email', email)
    page.fill('#password', password)
    page.fill('#captcha_text', codigo)
    page.click('#btnLogin')
    page.wait_for_url(re.compile(r'/dashboard'), timeout=30_000)


def _crear_guion_por_ui(page: Page, base_url: str):
    nombre = f'UI {uuid.uuid4().hex[:6]}'
    page.goto(f'{base_url}/guiones/crear')
    page.fill('#nombre', nombre)
    page.fill('#tiempo_inning', '2')
    page.get_by_role('button', name=re.compile(r'Crear Gui[oó]n', re.IGNORECASE)).click()
    page.get_by_role('button', name=re.compile(r'S[ií], crear', re.IGNORECASE)).click()
    page.wait_for_url(re.compile(r'/guiones/agregar-elemento/\d+'), timeout=15_000)
    guion_id = int(page.url.rstrip('/').rsplit('/', 1)[1])
    return nombre, guion_id


def test_dashboard_de_guiones_carga(page: Page, base_url, credenciales):
    _login(page, base_url, credenciales)
    page.goto(f'{base_url}/guiones/')
    expect(page.get_by_role('heading', name=re.compile(r'Gesti[oó]n de Guiones', re.IGNORECASE))).to_be_visible()
    expect(page.get_by_role('link', name=re.compile(r'Nuevo Gui[oó]n', re.IGNORECASE))).to_be_visible()


def test_formulario_de_creacion_tiene_sus_campos(page: Page, base_url, credenciales):
    _login(page, base_url, credenciales)
    page.goto(f'{base_url}/guiones/crear')
    expect(page.locator('#nombre')).to_be_visible()
    expect(page.locator('#tiempo_inning')).to_be_visible()
    expect(page.get_by_role('button', name=re.compile(r'Crear Gui[oó]n', re.IGNORECASE))).to_be_visible()


def test_crear_guion_desde_la_interfaz(page: Page, base_url, credenciales):
    _login(page, base_url, credenciales)
    nombre, guion_id = _crear_guion_por_ui(page, base_url)

    expect(page.locator('#tipoSelect')).to_be_visible()
    expect(page.locator('#contenido')).to_be_visible()
    assert nombre in page.content()

    page.goto(f'{base_url}/guiones/eliminar/{guion_id}')
    page.wait_for_url(re.compile(r'/guiones/$'), timeout=15_000)


def test_previsualizar_un_guion_creado(page: Page, base_url, credenciales):
    _login(page, base_url, credenciales)
    nombre, guion_id = _crear_guion_por_ui(page, base_url)

    page.goto(f'{base_url}/guiones/previsualizar/{guion_id}')
    expect(page.locator('body')).to_contain_text(nombre.split(' - ')[0])
    expect(page.get_by_role('link', name=re.compile(r'Volver', re.IGNORECASE))).to_be_visible()

    page.goto(f'{base_url}/guiones/eliminar/{guion_id}')
    page.wait_for_url(re.compile(r'/guiones/$'), timeout=15_000)


def test_responsivo_movil_sin_desbordamiento(page: Page, base_url, credenciales):
    _login(page, base_url, credenciales)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{base_url}/guiones/')
    expect(page.locator('body')).to_be_visible()
    assert not page.evaluate(
        '() => document.documentElement.scrollWidth > window.innerWidth'
    ), 'La interfaz de guiones desborda horizontalmente en movil'


def test_escritorio_fullhd(page: Page, base_url, credenciales):
    _login(page, base_url, credenciales)
    page.set_viewport_size({'width': 1920, 'height': 1080})
    page.goto(f'{base_url}/guiones/')
    expect(page.locator('body')).to_be_visible()
