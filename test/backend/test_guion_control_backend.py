"""GU-API — Pruebas de las rutas HTTP del módulo Guion.

Qué se prueba y por qué:
- Permisos: sin sesión y sin permiso no se entra; con Superadmin sí.
- Validación de servidor: los POST inválidos no deben escribir en la BD,
  aunque el navegador permita enviarlos.
- Contrato JSON de ``/guiones/verificar-nombre``, que consume el JS.
- Efectos reales: publicar, eliminar (lógico), replicar y bitácora.

Es caja negra: se llama a la ruta como lo haría el navegador y se verifica el
efecto en la base de prueba.
"""

import uuid
from datetime import date, time

import pytest

from app.database import Database

pytestmark = [pytest.mark.api, pytest.mark.db]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _db(esquema='estadio_db'):
    return Database.get_connection(esquema)


def _contar_guiones():
    with _db().cursor() as cur:
        cur.execute('SELECT COUNT(*) t FROM guiones WHERE status = 1')
        return cur.fetchone()['t']


def _elementos(guion_id):
    with _db().cursor() as cur:
        cur.execute(
            'SELECT * FROM elementos_guion WHERE guion_id = %s ORDER BY orden',
            (guion_id,),
        )
        return cur.fetchall()


def _elemento(guion_id, *, tipo='pregame', contenido='Himno nacional',
              hora='18:30', inning=None, medio=None, orden=1):
    from app.model.guion_model import ElementoGuionModel

    modelo = ElementoGuionModel()
    modelo.set_guion_id(guion_id)
    modelo.set_tipo(tipo)
    modelo.set_contenido(contenido)
    modelo.set_hora(time.fromisoformat(hora) if hora else None)
    modelo.set_inning(inning)
    modelo.set_medio_inning(medio)
    modelo.set_duracion_estimada(60)
    modelo.set_encargado('Keiver')
    modelo.set_orden(orden)
    return modelo.confirmar_registro()


def _dar_permiso(usuario, codigo):
    with _db('seguridad').cursor() as cur:
        cur.execute('SELECT id FROM permisos WHERE codigo = %s', (codigo,))
        permiso_id = cur.fetchone()['id']
        cur.execute(
            'INSERT INTO usuario_permiso (usuario_id, permiso_id, fecha_asignacion) '
            'VALUES (%s, %s, NOW())',
            (usuario.id, permiso_id),
        )


# ---------------------------------------------------------------------------
# GU-API-01 .. GU-API-08 — acceso y permisos
# ---------------------------------------------------------------------------

def test_anonimo_get_redirige_al_login(client):
    """GU-API-01: el módulo no es público."""
    respuesta = client.get('/guiones/')
    assert respuesta.status_code == 302
    assert '/auth/login' in respuesta.headers['Location']


def test_anonimo_post_devuelve_401(client):
    """GU-API-02: un POST anónimo no se redirige silenciosamente."""
    respuesta = client.post('/guiones/crear', data={'nombre': 'Anónimo'})
    assert respuesta.status_code == 401
    assert respuesta.get_json()['error'] == 'No autenticado'


def test_usuario_sin_permiso_get_vuelve_al_dashboard(client, crear_usuario, login):
    """GU-API-03: rol sin permisos de guion no ve el módulo."""
    usuario = crear_usuario(rol='SinPermisos')
    login(usuario)

    respuesta = client.get('/guiones/')
    assert respuesta.status_code == 302
    assert '/dashboard' in respuesta.headers['Location']


def test_usuario_sin_permiso_post_devuelve_403(client, crear_usuario, login):
    """GU-API-04: el servidor rechaza la escritura aunque el navegador la envíe."""
    usuario = crear_usuario(rol='SinPermisos')
    login(usuario)

    respuesta = client.post('/guiones/crear', data={'nombre': 'Intento'})
    assert respuesta.status_code == 403
    assert respuesta.get_json()['error'] == 'No tienes permiso para esta accion'


def test_usuario_solo_lectura_puede_ver_pero_no_crear(
    client, crear_usuario, login,
):
    """GU-API-05: ``guion.view`` abre la vista; ``guion.create`` falta."""
    usuario = crear_usuario(rol='SoloVerGuion')
    _dar_permiso(usuario, 'guion.view')
    login(usuario)

    assert client.get('/guiones/').status_code == 200
    assert client.post('/guiones/crear', data={'nombre': 'No permitido'}).status_code == 403


def test_superadmin_entra_al_dashboard(client, superadmin):
    """GU-API-06: con ``guion.view`` la vista responde 200."""
    respuesta = client.get('/guiones/')
    assert respuesta.status_code == 200
    assert 'Gestión de Guiones' in respuesta.get_data(as_text=True)


def test_superadmin_puede_crear_post(client, superadmin):
    """GU-API-07: el permiso de creación deja pasar el POST."""
    respuesta = client.post(
        '/guiones/crear',
        data={'nombre': f'Permiso {uuid.uuid4().hex[:6]}'},
    )
    assert respuesta.status_code == 302


def test_guion_inexistente_redirige(client, superadmin):
    """GU-API-08: un id inexistente no debe devolver 500."""
    respuesta = client.get('/guiones/previsualizar/99999999')
    assert respuesta.status_code == 302
    assert '/guiones/' in respuesta.headers['Location']


# ---------------------------------------------------------------------------
# GU-API-09 .. GU-API-14 — crear y verificar nombre
# ---------------------------------------------------------------------------

def test_crear_guion_vacio_no_escribe(client, superadmin):
    """GU-API-09: nombre vacío vuelve al formulario y no crea nada."""
    antes = _contar_guiones()
    respuesta = client.post('/guiones/crear', data={'nombre': ''})

    assert respuesta.status_code == 200
    assert _contar_guiones() == antes


def test_crear_guion_con_nombre_demasiado_largo_no_escribe(client, superadmin):
    """GU-API-10: el modelo frena el nombre que pasa de 50."""
    antes = _contar_guiones()
    respuesta = client.post('/guiones/crear', data={'nombre': 'x' * 60})

    assert respuesta.status_code == 200
    assert _contar_guiones() == antes


def test_crear_guion_redirige_a_agregar_elementos(client, superadmin):
    """GU-API-11: el flujo natural continúa en la pantalla de elementos."""
    respuesta = client.post(
        '/guiones/crear',
        data={'nombre': f'API Flujo {uuid.uuid4().hex[:6]}', 'tiempo_inning': '2,00'},
        follow_redirects=False,
    )
    assert respuesta.status_code == 302
    destino = respuesta.headers['Location']
    assert '/guiones/agregar-elemento/' in destino

    pagina = client.get(destino)
    assert pagina.status_code == 200
    assert 'Agregar Elemento' in pagina.get_data(as_text=True)


def test_verificar_nombre_detecta_duplicado(client, superadmin, crear_guion):
    """GU-API-12: el JS avisa antes de crear un duplicado."""
    base = f'Duplicado {uuid.uuid4().hex[:6]}'
    crear_guion(nombre=f'{base} - 2099-01-01')

    respuesta = client.post('/guiones/verificar-nombre', data={'nombre': base})
    assert respuesta.status_code == 200
    assert respuesta.get_json() == {'existe': True}


def test_verificar_nombre_libre_responde_false(client, superadmin):
    """GU-API-13: un nombre nuevo no bloquea el formulario."""
    respuesta = client.post(
        '/guiones/verificar-nombre',
        data={'nombre': f'Libre {uuid.uuid4().hex[:8]}'},
    )
    assert respuesta.get_json() == {'existe': False}


def test_verificar_nombre_vacio_responde_false(client, superadmin):
    """GU-API-14: campo vacío no consulta la BD ni rompe el JSON."""
    respuesta = client.post('/guiones/verificar-nombre', data={'nombre': ''})
    assert respuesta.get_json() == {'existe': False}


# ---------------------------------------------------------------------------
# GU-API-15 .. GU-API-21 — elementos
# ---------------------------------------------------------------------------

def test_agregar_pregame_por_post(client, superadmin, crear_guion):
    """GU-API-15: alta de pregame y conversión de duración."""
    guion_id = crear_guion()
    respuesta = client.post(f'/guiones/agregar-elemento/{guion_id}', data={
        'tipo': 'pregame',
        'hora': '18:30',
        'contenido': 'Himno nacional',
        'duracion_estimada': '90',
        'encargado': 'Keiver',
    })

    assert respuesta.status_code == 302
    elementos = _elementos(guion_id)
    assert len(elementos) == 1
    assert elementos[0]['duracion_estimada'] == 5400   # "90" se lee como minutos


def test_agregar_pregame_con_hora_ocupada_rechazado(client, superadmin, crear_guion):
    """GU-API-16: no se pisan dos pregame a la misma hora."""
    guion_id = crear_guion()
    datos = {
        'tipo': 'pregame', 'hora': '18:30', 'contenido': 'Himno nacional',
        'duracion_estimada': '1,30', 'encargado': 'Keiver',
    }
    client.post(f'/guiones/agregar-elemento/{guion_id}', data=datos)

    respuesta = client.post(
        f'/guiones/agregar-elemento/{guion_id}',
        data={**datos, 'contenido': 'Otro pregame'},
        follow_redirects=True,
    )
    assert 'Esa hora ya esta ocupada' in respuesta.get_data(as_text=True)
    assert len(_elementos(guion_id)) == 1


def test_agregar_game_sin_inning_rechazado(client, superadmin, crear_guion):
    """GU-API-17: el game exige inning y medio."""
    guion_id = crear_guion()
    respuesta = client.post(
        f'/guiones/agregar-elemento/{guion_id}',
        data={
            'tipo': 'game', 'inning': '', 'medio_inning': 'alta',
            'contenido': 'Promo especial', 'duracion_estimada': '1,00',
            'encargado': 'Keiver',
        },
        follow_redirects=True,
    )

    assert 'Para Game debes seleccionar inning y medio' in respuesta.get_data(as_text=True)
    assert len(_elementos(guion_id)) == 0


def test_agregar_tipo_invalido_rechazado(client, superadmin, crear_guion):
    """GU-API-18: el enum pregame/game se valida en el controlador."""
    guion_id = crear_guion()
    respuesta = client.post(
        f'/guiones/agregar-elemento/{guion_id}',
        data={'tipo': 'hackeado', 'contenido': 'Contenido válido', 'encargado': 'Keiver'},
        follow_redirects=True,
    )

    assert 'Tipo de elemento inválido' in respuesta.get_data(as_text=True)
    assert len(_elementos(guion_id)) == 0


def test_editar_elemento_actualiza_contenido(client, superadmin, crear_guion):
    """GU-API-19: la edición conserva el elemento y cambia sus datos."""
    guion_id = crear_guion()
    elemento = _elemento(guion_id, contenido='Texto original')

    respuesta = client.post(
        f'/guiones/editar-elemento/{guion_id}/{elemento["id"]}',
        data={
            'tipo': 'pregame', 'hora': '18:30', 'contenido': 'Texto corregido',
            'duracion_estimada': '2,00', 'encargado': 'Maria',
        },
    )

    assert respuesta.status_code == 302
    from app.model.guion_model import ElementoGuionModel
    actualizado = ElementoGuionModel().obtener_por_id(elemento['id'])
    assert actualizado['contenido'] == 'Texto corregido'
    assert actualizado['encargado'] == 'Maria'


def test_editar_elemento_de_otro_guion_redirige(client, superadmin, crear_guion):
    """GU-API-20: un elemento solo se edita desde su guion."""
    guion_a = crear_guion(nombre=f'Guion A {uuid.uuid4().hex[:6]}')
    guion_b = crear_guion(nombre=f'Guion B {uuid.uuid4().hex[:6]}')
    elemento = _elemento(guion_a)

    respuesta = client.get(f'/guiones/editar-elemento/{guion_b}/{elemento["id"]}')
    assert respuesta.status_code == 302
    assert '/guiones/' in respuesta.headers['Location']


def test_eliminar_elemento_lo_borra_de_la_tabla(client, superadmin, crear_guion):
    """GU-API-21: los elementos sí se eliminan físicamente."""
    guion_id = crear_guion()
    elemento = _elemento(guion_id)

    respuesta = client.get(f'/guiones/eliminar-elemento/{guion_id}/{elemento["id"]}')
    assert respuesta.status_code == 302

    from app.model.guion_model import ElementoGuionModel
    assert ElementoGuionModel().obtener_por_id(elemento['id']) is None


# ---------------------------------------------------------------------------
# GU-API-22 .. GU-API-27 — ciclo de vida
# ---------------------------------------------------------------------------

def test_previsualizar_muestra_los_elementos(client, superadmin, crear_guion):
    """GU-API-22: la vista previa responde y pinta el contenido."""
    guion_id = crear_guion(nombre='Guion Preview')
    _elemento(guion_id, contenido='Himno nacional')

    respuesta = client.get(f'/guiones/previsualizar/{guion_id}')
    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert 'Himno nacional' in html
    assert 'Guion Preview' in html


def test_publicar_get_muestra_confirmacion(client, superadmin, crear_guion):
    """GU-API-23: el GET de publicar no cambia el estado por sí solo."""
    guion_id = crear_guion(nombre='Guion Publicar')
    respuesta = client.get(f'/guiones/publicar/{guion_id}')
    assert respuesta.status_code == 200

    from app.model.guion_model import GuionModel
    assert GuionModel().obtener_por_id(guion_id)['estado'] == 'borrador'


def test_publicar_cambia_el_estado(client, superadmin, crear_guion):
    """GU-API-24: publicar deja el guion listo para EN VIVO."""
    guion_id = crear_guion(nombre='Guion Publicar')
    respuesta = client.post(f'/guiones/publicar/{guion_id}')
    assert respuesta.status_code == 302

    from app.model.guion_model import GuionModel
    assert GuionModel().obtener_por_id(guion_id)['estado'] == 'publicado'


def test_eliminar_guion_es_borrado_logico(client, superadmin, crear_guion):
    """GU-API-25: eliminar no destruye el histórico."""
    guion_id = crear_guion(nombre='Guion Eliminar')
    respuesta = client.get(f'/guiones/eliminar/{guion_id}')
    assert respuesta.status_code == 302

    with _db().cursor() as cur:
        cur.execute('SELECT status FROM guiones WHERE id = %s', (guion_id,))
        assert cur.fetchone()['status'] == 0


def test_replicar_por_post_crea_un_guion_por_fecha(client, superadmin, crear_guion):
    """GU-API-26: replicar acepta una lista CSV de fechas."""
    base = f'Replica API {uuid.uuid4().hex[:6]}'
    origen_id = crear_guion(nombre='Guion Replicar')
    _elemento(origen_id, contenido='Elemento replicado')

    respuesta = client.post(f'/guiones/replicar/{origen_id}', data={
        'nombre_base': base,
        'fechas': '2026-12-01,2026-12-02',
    })
    assert respuesta.status_code == 302

    with _db().cursor() as cur:
        cur.execute(
            "SELECT id, nombre FROM guiones WHERE nombre LIKE %s AND status = 1",
            (f'{base} - %',),
        )
        creados = cur.fetchall()
    assert len(creados) == 2
    assert {c['nombre'] for c in creados} == {
        f'{base} - 2026-12-01', f'{base} - 2026-12-02',
    }


def test_replicar_sin_fechas_no_crea_nada(client, superadmin, crear_guion):
    """GU-API-27: sin fechas se vuelve al formulario, no se escribe."""
    origen_id = crear_guion(nombre='Guion Sin Fechas')
    antes = _contar_guiones()

    respuesta = client.post(
        f'/guiones/replicar/{origen_id}',
        data={'nombre_base': 'Replica Vacia', 'fechas': ''},
    )
    assert respuesta.status_code == 200
    assert _contar_guiones() == antes


def test_bitacora_registra_la_creacion(client, superadmin):
    """GU-API-28: una escritura deja rastro en seguridad.actividad_usuario."""
    client.post('/guiones/crear', data={'nombre': f'Bitacora {uuid.uuid4().hex[:6]}'})

    with _db('seguridad').cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) t FROM actividad_usuario "
            "WHERE usuario_id = %s AND modulo = 'guion' AND accion = 'Crear guion'",
            (superadmin.id,),
        )
        assert cur.fetchone()['t'] >= 1
