from app.model.rol_model import MODULOS_DASHBOARD, MODULO_PERMISO_MAP


def test_modulos_del_dashboard():
    assert 'guion' in MODULOS_DASHBOARD
    assert 'balance' in MODULOS_DASHBOARD


def test_permiso_de_balance():
    assert MODULO_PERMISO_MAP['balance'] == 'balance.view'


def test_todos_los_modulos_del_dashboard_tienen_permiso():
    faltantes = [m for m in MODULOS_DASHBOARD if m not in MODULO_PERMISO_MAP]
    assert not faltantes


def test_mapeo_de_permisos_usa_codigos_validos():
    assert all('.' in codigo for codigo in MODULO_PERMISO_MAP.values())
