#!/usr/bin/env python3
"""Create local persistent keys; never overwrite an existing configuration."""
import os, pathlib, secrets, shlex, subprocess
path = pathlib.Path('.env')
key = subprocess.check_output(['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:3072'], stderr=subprocess.DEVNULL).decode()
values = {
    'PYLON_MODE': 'production',
    'PYLON_SERVER_NAME': 'My application',
    'PYLON_APPLICATION_ADDRESS': 'registry.example.com',
    'PYLON_DATABASE_URL': 'sqlite:data/registry.sqlite',
    'PYLON_IROH_SECRET_KEY': secrets.token_hex(32),
    'PYLON_SESSION_SIGNING_KEY': key,
    'PYLON_OIDC_ISSUER': 'https://identity.example.com',
    'PYLON_STATION_REDIRECT_MODE': 'custom_scheme',
    'PYLON_STATION_CLIENT_ID': 'replace-with-your-native-client-id',
    'PYLON_WEB_CLIENT_IDS': 'replace-with-your-application-client-id',
    'PYLON_RELAYS': 'iroh-public',
    'PYLON_HTTP_PORT': '8080',
    'PYLON_API_BIND': '127.0.0.1:8081',
    'PYLON_CATALOG_FILE': 'catalog.json',
}
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as f:
    for name, value in values.items():
        f.write('export ' + name + '=' + shlex.quote(value) + '\n')
pathlib.Path('data').mkdir(mode=0o700, exist_ok=True)
print('Created .env with persistent keys. Edit the example identity and address settings before connecting a station.')
