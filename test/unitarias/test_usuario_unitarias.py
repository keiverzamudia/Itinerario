import pytest

from app.model.usuario_model import UsuarioModel


def _modelo():
    modelo = UsuarioModel()
    modelo.set_nombre('Usuario Prueba')
    modelo.set_email('usuario@prueba.com')
    modelo.set_cedula('12345678')
    modelo.set_rol('Usuario')
    return modelo


def test_usuario_valido():
    assert _modelo()._validar_datos_usuario() is True


def test_usuario_con_email_invalido():
    modelo = _modelo()
    modelo.set_email('correo-invalido')
    assert modelo._validar_datos_usuario() is False


def test_usuario_con_cedula_corta_es_invalido():
    modelo = _modelo()
    modelo.set_cedula('123')
    assert modelo._validar_datos_usuario() is False


def test_usuario_con_rol_invalido_lanza_error():
    modelo = _modelo()
    with pytest.raises(ValueError):
        modelo.set_rol('RolInexistente')


def test_usuario_con_telefono_corto_es_invalido():
    modelo = _modelo()
    modelo.set_telefono('123')
    assert modelo._validar_datos_usuario() is False
