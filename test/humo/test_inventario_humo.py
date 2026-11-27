"""CP-INV-HUM-01: el inventario carga y sus consultas AJAX responden."""


def test_inventario_carga_para_superadmin(client, superadmin):
    respuesta = client.get('/inventario/')

    assert respuesta.status_code == 200
    assert b'Error interno' not in respuesta.data


def test_inventario_consultar_tipos_responde_json(client, superadmin):
    respuesta = client.post('/inventario/', data={'consultar_tipos': '1'})

    assert respuesta.status_code == 200
    assert respuesta.is_json
    assert isinstance(respuesta.get_json(), list)


def test_gestion_de_asignaciones_carga(client, superadmin):
    respuesta = client.get('/inventario/gestion-asignaciones')

    assert respuesta.status_code == 200
