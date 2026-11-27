"""CP-REL-ACE-01: crear un reel, agregarle un video y eliminarlo."""

import uuid


def test_flujo_completo_de_un_reel(client, superadmin):
    nombre = f'Reel Aceptación {uuid.uuid4().hex[:6]}'

    creado = client.post('/reels/crear', data={
        'nombre': nombre,
        'duracion_total': '2,00',
        'videos_json': '[]',
    })
    assert creado.status_code == 302

    listado = client.post('/reels/', data={'consultar': '1'}).get_json()
    reel = next((r for r in listado if r['nombre'] == nombre), None)
    assert reel is not None, 'El reel recién creado no aparece en el listado'

    detalle = client.get(f'/reels/ver/{reel["id"]}')
    assert detalle.status_code == 200
    assert nombre in detalle.get_data(as_text=True)

    video = f'Video {uuid.uuid4().hex[:6]}'
    agregado = client.post(f'/reels/{reel["id"]}/agregar-video', data={
        'nombre': video,
        'duracion_segundos': '45',
    })
    assert agregado.status_code == 302

    detalle = client.get(f'/reels/ver/{reel["id"]}').get_data(as_text=True)
    assert video in detalle

    eliminado = client.post(f'/reels/eliminar/{reel["id"]}')
    assert eliminado.status_code == 302

    listado = client.post('/reels/', data={'consultar': '1'}).get_json()
    assert all(r['id'] != reel['id'] for r in listado)
