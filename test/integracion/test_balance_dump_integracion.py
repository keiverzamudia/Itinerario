"""Verifica que el dump de ejemplo deje solo pagos activos (estado = 0)."""


def test_dump_de_ejemplo_solo_trae_pagos_activos(db):
    with db.cursor() as cur:
        cur.execute(
            'SELECT COUNT(*) AS total FROM pagos '
            'WHERE id_pago BETWEEN 1 AND 8 AND estado = 1'
        )
        assert cur.fetchone()['total'] == 0

        cur.execute(
            'SELECT COUNT(*) AS total, COALESCE(SUM(monto), 0) AS monto '
            'FROM pagos WHERE id_pago BETWEEN 1 AND 8 AND estado = 0'
        )
        fila = cur.fetchone()
    assert fila['total'] == 8
    assert float(fila['monto']) == 141000.00
