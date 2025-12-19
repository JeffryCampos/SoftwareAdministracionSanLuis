import os
from mysql.connector.constants import ClientFlag

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CA_PATH = os.path.join(BASE_DIR, 'database', 'certs', 'ca-cert.pem')

SSL_CA_PATH = os.environ.get('DB_SSL_CA', DEFAULT_CA_PATH)

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', '822499'),
    'database': os.environ.get('DB_DATABASE', 'estacionamiento_db'),
    'port': int(os.environ.get('DB_PORT', 3307)),
    'raise_on_warnings': True,
    'use_pure': True
}

if SSL_CA_PATH and os.path.exists(SSL_CA_PATH):
    print(f"Habilitando conexión SSL usando: {SSL_CA_PATH}")
    DB_CONFIG['ssl_ca'] = SSL_CA_PATH
    DB_CONFIG['ssl_verify_cert'] = True
    DB_CONFIG['client_flags'] = [ClientFlag.SSL]
else:
    print("ADVERTENCIA: Conexión sin cifrar (SSL inactivo). Configure DB_SSL_CA para producción.")

APP_TITLE = "Gestión de Estacionamiento"