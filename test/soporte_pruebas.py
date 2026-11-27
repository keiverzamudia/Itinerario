"""Acceso directo a las bases de prueba para los E2E.

El servidor de Playwright corre en otro proceso, así que algunas pruebas
necesitan preparar o limpiar datos en ``estadio_db_test`` / ``seguridad_test``
sin pasar por la app.
"""
import os

TEST_DBS = {'estadio_db': 'estadio_db_test', 'seguridad': 'seguridad_test'}


def credenciales():
    """Credenciales de MySQL, no de la aplicación."""
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'charset': 'utf8mb4',
    }
