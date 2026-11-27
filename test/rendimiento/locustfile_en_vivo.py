# python -m locust -f "Pruebas de modulo de guion y en vivo/rendimiento/locustfile_envivo.py" \
#   --headless -u 30 -r 5 -t 60s --host http://127.0.0.1:5001
# Requiere: python run.py levantado, PERF_EMAIL / PERF_PASSWORD (o E2E_*) y
# PERF_GUION_ID apuntando a un guion EN VIVO.

import os
import re

from locust import HttpUser, between, task

EMAIL = os.environ.get('PERF_EMAIL') or os.environ.get('E2E_EMAIL')
PASSWORD = os.environ.get('PERF_PASSWORD') or os.environ.get('E2E_PASSWORD')
GUION_ID = os.environ.get('PERF_GUION_ID')

CAPTCHA = re.compile(r'class="captcha-tile"[\s\S]*?>\s*([A-Za-z0-9])\s*</span>')
CSRF = re.compile(r'name="csrf_token"[^>]*value="([^"]+)"')


class EnVivoUser(HttpUser):
    wait_time = between(1, 2)

    def on_start(self):
        if not (EMAIL and PASSWORD):
            raise RuntimeError('Definir PERF_EMAIL y PERF_PASSWORD para la prueba de carga')
        if not GUION_ID:
            raise RuntimeError('Definir PERF_GUION_ID con un guion en vivo')

        login = self.client.get('/auth/login')
        token = CSRF.search(login.text)
        codigo = ''.join(CAPTCHA.findall(login.text))
        if not token or len(codigo) != 4:
            raise RuntimeError('No se pudo leer CSRF/CAPTCHA del login')

        respuesta = self.client.post('/auth/login', data={
            'csrf_token': token.group(1),
            'email': EMAIL,
            'password': PASSWORD,
            'captcha_text': codigo,
        })
        if '/dashboard' not in respuesta.url:
            raise RuntimeError('Login fallido: revisar credenciales')

    @task(3)
    def index_en_vivo(self):
        self.client.get('/en-vivo/', name='/en-vivo/')

    @task(4)
    def estado_actual(self):
        self.client.get(
            f'/en-vivo/api/estado-actual/{GUION_ID}',
            name='/en-vivo/api/estado-actual/[id]',
        )

    @task(1)
    def log_en_vivo(self):
        self.client.get(f'/en-vivo/log/{GUION_ID}', name='/en-vivo/log/[id]')
