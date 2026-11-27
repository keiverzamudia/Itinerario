"""CP-REL-HUM-01: el panel de reels y su listado AJAX están operativos."""


def test_reels_panel_carga(client, superadmin):
    respuesta = client.get('/reels/')

    assert respuesta.status_code == 200
    assert b'Error interno' not in respuesta.data


def test_reels_consultar_responde_json(client, superadmin):
    respuesta = client.post('/reels/', data={'consultar': '1'})

    assert respuesta.status_code == 200
    assert respuesta.is_json
    assert isinstance(respuesta.get_json(), list)


def test_formulario_de_creacion_carga(client, superadmin):
    respuesta = client.get('/reels/crear')

    assert respuesta.status_code == 200
