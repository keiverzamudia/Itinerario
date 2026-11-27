from werkzeug.security import generate_password_hash
from app.model.auth_model import Usuario


def test_superadmin_tiene_permiso():
    assert Usuario(rol='Superadmin').tiene_permiso('reportes.view')


def test_password_hash_y_verificacion():
    usuario = Usuario()
    usuario.password_hash = generate_password_hash('Clave1234')
    assert usuario.check_password('Clave1234')
    assert not usuario.check_password('incorrecta')


def test_superadmin_tiene_cualquier_permiso():
    assert Usuario(rol='Superadmin').tiene_permiso('cualquier.permiso')


def test_set_password_genera_hash_verificable():
    usuario = Usuario()
    usuario.set_password('OtraClave123')
    assert usuario.password_hash != 'OtraClave123'
    assert usuario.check_password('OtraClave123')
    assert not usuario.check_password('OtraClave124')


def test_es_admin_incluye_administrador_y_superadmin():
    assert Usuario(rol='Administrador').is_admin()
    assert Usuario(rol='Superadmin').is_admin()
    assert not Usuario(rol='Usuario').is_admin()
