import os

SERVICE_URL = os.getenv('SERVICE_URL', 'http://127.0.0.1:8004')
JWT_SECRET_KEY = os.environ['JWT_SECRET_KEY']
API = f'{SERVICE_URL}/api/v1/ugc-content'

PG_HOST = os.getenv('TEST_PG_HOST', 'postgres')
PG_PORT = int(os.getenv('TEST_PG_PORT', '5432'))
PG_USER = os.getenv('TEST_PG_USER', 'ugc_content_admin')
PG_PASSWORD = os.getenv('TEST_PG_PASSWORD', 'secret_ugc_admin')
PG_DB = os.getenv('TEST_PG_DB', 'ugc_content_db')
PG_SCHEMA = os.getenv('TEST_PG_SCHEMA', 'ugc_content')
