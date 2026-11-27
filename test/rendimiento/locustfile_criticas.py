"""Locust para rutas criticas (no lo ejecuta pytest).

Uso:
    PERF_EMAIL=perf@prueba.com PERF_PASSWORD=Clave1234 \
    locust -f test/rendimiento/locustfile_criticas.py --host http://127.0.0.1:5002

El servidor debe estar levantado contra las bases de prueba y el usuario debe
existir en ``seguridad_test``. Sin credenciales se miden solo rutas públicas.
"""

import os
import re

from locust import HttpUser, between, task

CSRF = re.compile(r'name="csrf_token"[^>]*value="([^"]+)"')
CAPTCHA = re.compile(r'class="captcha-tile"[^>]*>([^<]+)<')

EMAIL = os.getenv('PERF_EMAIL') or os.getenv('E2E_EMAIL')
PASSWORD = os.getenv('PERF_PASSWORD') or os.getenv('E2E_PASSWORD')


class UsuarioCritico(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        if not (EMAIL and PASSWORD):
            return
        login = self.client.get('/auth/login')
        token = CSRF.search(login.text)
        codigo = ''.join(CAPTCHA.findall(login.text))
        if not token or len(codigo) != 4:
            return
        self.client.post('/auth/login', data={
            'csrf_token': token.group(1),
            'email': EMAIL,
            'password': PASSWORD,
            'captcha_text': codigo,
        })

    @task(3)
    def dashboard(self):
        self.client.get('/dashboard', name='/dashboard')

    @task(2)
    def guiones(self):
        self.client.get('/guiones/', name='/guiones/')

    @task(2)
    def en_vivo(self):
        self.client.get('/en-vivo/', name='/en-vivo/')

    @task(1)
    def balance(self):
        self.client.get('/balance/', name='/balance/')

    @task(1)
    def reportes(self):
        self.client.get('/reportes/', name='/reportes/')

    @task(1)
    def login(self):
        self.client.get('/auth/login', name='/auth/login')
