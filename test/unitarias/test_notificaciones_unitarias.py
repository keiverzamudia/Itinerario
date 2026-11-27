from app.model.notificacion_model import TIPOS_VALIDOS, NotificacionModel


def test_tipos_validos():
    assert 'tarea_asignada' in TIPOS_VALIDOS
    assert 'tarea_completada' in TIPOS_VALIDOS


def test_tipo_invalido_no_escribe():
    assert NotificacionModel().crear(1, 'otro', 'Titulo', 'Mensaje') is None


def test_tipos_validos_son_cadenas_no_vacias():
    assert TIPOS_VALIDOS
    assert all(isinstance(tipo, str) and tipo.strip() for tipo in TIPOS_VALIDOS)


def test_crear_rechaza_tipo_vacio_sin_tocar_la_bd():
    assert NotificacionModel().crear(1, '', 'Titulo', 'Mensaje') is None
