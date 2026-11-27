from app.model.bitacora_model import ActividadModel


def test_extraer_detalle_texto():
    assert ActividadModel()._extraer_detalle('Cambio aplicado') == 'Cambio aplicado'


def test_extraer_detalle_dict():
    resultado = ActividadModel()._extraer_detalle({'detalle': 'Cambio aplicado'})
    assert 'Cambio aplicado' in resultado


def test_extraer_detalle_none():
    assert ActividadModel()._extraer_detalle(None) is None


def test_extraer_detalle_dict_sin_clave():
    resultado = ActividadModel()._extraer_detalle({'accion': 'crear'})
    assert 'crear' in resultado


def test_extraer_detalle_json_anidado():
    resultado = ActividadModel()._extraer_detalle('{"detalle": "Cambio aplicado"}')
    assert 'Cambio aplicado' in resultado
