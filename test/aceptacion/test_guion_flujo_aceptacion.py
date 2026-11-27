"""GU-AT — Aceptación del módulo Guion.

Representa lo que hace el operador un día de juego:
crear guion -> cargar pregame y game -> previsualizar -> publicar ->
iniciar EN VIVO -> avanzar -> retroceder -> finalizar.

Si estas pruebas pasan, el módulo cumple el recorrido de negocio completo.
"""

import uuid

import pytest

from app.database import Database

pytestmark = [pytest.mark.acceptance, pytest.mark.db]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _db(esquema='estadio_db'):
    return Database.get_connection(esquema)


def _elementos(guion_id):
    from app.model.guion_model import ElementoGuionModel

    pregame, game = ElementoGuionModel().obtener_por_guion_ordenados(guion_id)
    return pregame + game


def _estados(guion_id):
    with _db().cursor() as cur:
        cur.execute(
            'SELECT id, estado FROM elementos_guion WHERE guion_id = %s ORDER BY id',
            (guion_id,),
        )
        return {fila['id']: fila['estado'] for fila in cur.fetchall()}


def _cerrar_guiones_en_vivo():
    with _db().cursor() as cur:
        cur.execute(
            "UPDATE guiones SET estado = 'finalizado', inicio_show = NULL "
            "WHERE estado = 'en_vivo'"
        )


# ---------------------------------------------------------------------------
# GU-AT-01 — recorrido completo
# ---------------------------------------------------------------------------

def test_flujo_completo_del_guion(client, superadmin, app):
    """GU-AT-01: recorrido de negocio de punta a punta."""
    nombre = f'Aceptacion {uuid.uuid4().hex[:6]}'

    # 1. Crear el guion desde la ruta real.
    creado = client.post('/guiones/crear', data={
        'nombre': nombre, 'tiempo_inning': '2,00',
    })
    assert creado.status_code == 302
    guion_id = int(creado.headers['Location'].rstrip('/').rsplit('/', 1)[1])

    # 2. Cargar dos pregame y dos game, como en la pantalla de elementos.
    elementos = [
        {'tipo': 'pregame', 'hora': '18:30', 'contenido': 'Himno nacional',
         'duracion_estimada': '1,30', 'encargado': 'Keiver'},
        {'tipo': 'pregame', 'hora': '18:45', 'contenido': 'Saludo del animador',
         'duracion_estimada': '1,00', 'encargado': 'Maria'},
        {'tipo': 'game', 'inning': '1', 'medio_inning': 'alta',
         'contenido': 'Promo del patrocinador', 'duracion_estimada': '2,00',
         'encargado': 'Keiver'},
        {'tipo': 'game', 'inning': '1', 'medio_inning': 'baja',
         'contenido': 'Dinámica con el público', 'duracion_estimada': '1,30',
         'encargado': 'Maria'},
    ]
    for datos in elementos:
        respuesta = client.post(f'/guiones/agregar-elemento/{guion_id}', data=datos)
        assert respuesta.status_code == 302

    secuencia = _elementos(guion_id)
    assert len(secuencia) == 4
    assert [e['tipo'] for e in secuencia] == ['pregame', 'pregame', 'game', 'game']

    # 3. Previsualizar: el operador ve los cuatro elementos.
    preview = client.get(f'/guiones/previsualizar/{guion_id}')
    html = preview.get_data(as_text=True)
    assert preview.status_code == 200
    assert 'Himno nacional' in html
    assert 'Dinámica con el público' in html

    # 4. Publicar: el guion queda listo para el show.
    assert client.post(f'/guiones/publicar/{guion_id}').status_code == 302
    from app.model.guion_model import GuionModel
    assert GuionModel().obtener_por_id(guion_id)['estado'] == 'publicado'

    # 5. Iniciar EN VIVO (cerrando cualquier show anterior de la suite).
    _cerrar_guiones_en_vivo()
    from app.model.en_vivo_model import EnVivoModel
    assert EnVivoModel().iniciar(guion_id) is True

    vista = client.get(f'/en-vivo/{guion_id}')
    assert vista.status_code == 200
    assert 'EN VIVO' in vista.get_data(as_text=True)

    estados = _estados(guion_id)
    activos = [eid for eid, estado in estados.items() if estado == 'en_curso']
    assert len(activos) == 1
    actual = activos[0]
    assert actual in [e['id'] for e in secuencia]

    # 6. Avanzar: completar el actual y poner en curso el siguiente.
    ids = [e['id'] for e in secuencia]
    siguiente = ids[ids.index(actual) + 1]
    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': actual, 'estado': 'completado', 'accion': 'completar'},
        {'id': siguiente, 'estado': 'en_curso'},
    ]})
    estados = _estados(guion_id)
    assert estados[actual] == 'completado'
    assert estados[siguiente] == 'en_curso'

    # 7. Retroceder: el operador marcó mal y aún debe ejecutar el anterior.
    client.post(f'/en-vivo/api/sincronizar/{guion_id}', json={'estados': [
        {'id': actual, 'estado': 'en_curso', 'accion': 'reiniciar'},
        {'id': siguiente, 'estado': 'pendiente', 'accion': 'reiniciar'},
    ]})
    estados = _estados(guion_id)
    assert estados[actual] == 'en_curso'
    assert estados[siguiente] == 'pendiente'

    # 8. Finalizar: el show se cierra y se limpian los relojes.
    assert client.get(f'/en-vivo/finalizar/{guion_id}').status_code == 302
    assert client.get(f'/en-vivo/{guion_id}').status_code == 302

    with _db().cursor() as cur:
        cur.execute('SELECT estado, inicio_show FROM guiones WHERE id = %s', (guion_id,))
        cerrado = cur.fetchone()
        assert cerrado['estado'] == 'finalizado'
        assert cerrado['inicio_show'] is None

        cur.execute(
            'SELECT COUNT(*) t FROM elementos_guion '
            'WHERE guion_id = %s AND inicio_curso IS NOT NULL',
            (guion_id,),
        )
        assert cur.fetchone()['t'] == 0


# ---------------------------------------------------------------------------
# GU-AT-02 — programar el mismo show en varias fechas
# ---------------------------------------------------------------------------

def test_flujo_de_replicar_un_guion_en_varias_fechas(client, superadmin):
    """GU-AT-02: un guion base se programa en dos fechas con sus elementos."""
    base = f'Serie {uuid.uuid4().hex[:6]}'
    creado = client.post('/guiones/crear', data={'nombre': base})
    guion_id = int(creado.headers['Location'].rstrip('/').rsplit('/', 1)[1])

    assert client.post(f'/guiones/agregar-elemento/{guion_id}', data={
        'tipo': 'pregame', 'hora': '18:30', 'contenido': 'Himno nacional',
        'duracion_estimada': '1,30', 'encargado': 'Keiver',
    }).status_code == 302

    respuesta = client.post(f'/guiones/replicar/{guion_id}', data={
        'nombre_base': base,
        'fechas': '2026-12-01,2026-12-02',
    })
    assert respuesta.status_code == 302

    from app.model.guion_model import ElementoGuionModel, GuionModel
    with _db().cursor() as cur:
        cur.execute(
            "SELECT id FROM guiones WHERE nombre IN (%s, %s) AND status = 1 ORDER BY id",
            (f'{base} - 2026-12-01', f'{base} - 2026-12-02'),
        )
        ids = [fila['id'] for fila in cur.fetchall()]

    assert len(ids) == 2
    for nuevo_id in ids:
        assert GuionModel().obtener_por_id(nuevo_id)['estado'] == 'borrador'
        assert len(ElementoGuionModel().consultar(guion_id=nuevo_id)) == 1
