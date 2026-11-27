from app.model.rol_model import PERMISOS_CATALOGO, PERMISOS_POR_ROL


def test_permiso_de_reportes_en_catalogo():
    codigos = {permiso['codigo'] for permiso in PERMISOS_CATALOGO}
    assert 'reportes.view' in codigos


def test_administrador_recibe_permiso_de_reportes():
    assert 'reportes.view' in PERMISOS_POR_ROL['Administrador']


def test_catalogo_de_permisos_sin_codigos_repetidos():
    codigos = [permiso['codigo'] for permiso in PERMISOS_CATALOGO]
    assert len(codigos) == len(set(codigos))


def test_superadmin_recibe_todo_el_catalogo():
    assert set(PERMISOS_POR_ROL['Superadmin']) == {
        permiso['codigo'] for permiso in PERMISOS_CATALOGO
    }


def test_usuario_basico_no_recibe_permisos_de_administracion():
    assert 'rol.view' not in PERMISOS_POR_ROL['Usuario']
    assert 'reportes.generar' not in PERMISOS_POR_ROL['Usuario']
