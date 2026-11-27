"""CP-AUTH-ACE-01: recorrido completo de acceso y cierre de sesión."""


def test_flujo_completo_de_acceso(client, crear_usuario, login):
    usuario = crear_usuario(rol='Administrador')

    respuesta = login(usuario)
    assert respuesta.status_code == 302
    assert '/dashboard' in respuesta.headers['Location']

    panel = client.get('/dashboard')
    assert panel.status_code == 200

    salida = client.get('/auth/logout')
    assert salida.status_code == 302
    assert '/auth/login' in salida.headers['Location']

    # Después de salir, el panel vuelve a exigir autenticación.
    assert client.get('/dashboard').status_code == 401


def test_login_con_next_interno_respeta_el_destino(client, crear_usuario, login):
    usuario = crear_usuario(rol='Administrador')

    respuesta = login(usuario, next_page='/balance/')

    assert respuesta.status_code == 302
    assert respuesta.headers['Location'].endswith('/balance/')
