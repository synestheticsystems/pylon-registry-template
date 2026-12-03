# Run your own Pylon registry

Connect your business software to printers and USB scales beside a Mac running
[Pylon 0.1.1](https://pylon.koinon.group/). This template creates two small Rust programs:
`registry`, a durable Ankurah node with station registration and a REST gateway, and
`requester`, a command-line HTTP caller. No web UI is included.

The registry uses the public [Pylon SDK](https://github.com/synestheticsystems/pylon-sdk)
at a fixed commit. It speaks `koinon/pylon/2` and retains compatibility for existing
version-1 registrations. Direct connections use `koinon/pylon/direct/1`; this starter
uses the registry gateway. It does not include a direct-pairing CLI.

## Generate and check

Install Rust 1.99.1 or newer, Python 3, OpenSSL and cargo-generate. On Linux, building
requires a C compiler, pkg-config and OpenSSL development headers.

```sh
cargo install cargo-generate --locked
cargo generate --git https://github.com/synestheticsystems/pylon-registry-template --name my-registry
cd my-registry
cargo build --locked
python3 scripts/init.py
```

`init.py` writes a mode-0600 `.env` with newly generated persistent endpoint and RSA
session keys, plus a `data/` directory. It refuses to overwrite `.env`. Keep both the
keys and database backed up together; replacing the endpoint key requires stations to
approve the new identity. The generated project ignores these files. Never commit them.

Edit `.env` for your installation:

| Setting | Value to supply |
| --- | --- |
| `PYLON_SERVER_NAME` | The application name people see when approving access |
| `PYLON_APPLICATION_ADDRESS` | Your application/registry host, without scheme or path |
| `PYLON_OIDC_ISSUER` | Your provider's HTTPS issuer, without trailing slash |
| `PYLON_STATION_CLIENT_ID` | A public native OIDC client using authorization code + PKCE |
| `PYLON_STATION_REDIRECT_MODE` | `custom_scheme` for `group.koinon.pylon:/auth/callback`, or `loopback` for a desktop client accepting `http://127.0.0.1:<ephemeral-port>/auth/callback` |
| `PYLON_STATION_PUBLIC_CLIENT_SECRET` | Optional **public desktop-client** token parameter for Google. Deliberately published in discovery; never use a confidential web-client secret or service-account credential. Requires `loopback`. |
| `PYLON_WEB_CLIENT_IDS` | Comma-separated client IDs whose ID tokens your back office exchanges for a registry session |
| `PYLON_DATABASE_URL` | `sqlite:data/registry.sqlite`, or your Postgres URL |
| `PYLON_RELAYS` | `iroh-public`, your relay URL, or `disabled` |
| `PYLON_ADVERTISED_ADDRESSES` | Optional comma-separated public `IP:UDP-port` addresses for direct reachability |

The provider must issue RS256 ID tokens with `sub`, `iss`, `aud`, `exp` and `nonce`.
Pylon requests `openid profile email`. Register your own clients; this template contains
no Koinon service credentials. Your business software owns its OIDC login and nonce
validation. A station's sign-in alone does not create your back-office session.

For direct Google sign-in, follow [Google desktop sign-in](docs/google-sign-in.md).
Loopback requires a Pylon build that supports that callback mode; the original 0.1.1
build 7 uses only the custom URL callback. Keep `custom_scheme` for existing integrations.

## Run and validate without a printer

```sh
sh scripts/run.sh
# In another terminal:
python3 scripts/smoke.py
```

The local smoke check needs no provider login. It checks health, version-2 discovery,
that public HTTP refuses the job API, and that the internal API requires authentication.
It does not prove a station can sign in or that a printer works.

The registry binds public discovery to TCP 8080, the internal API to **127.0.0.1:8081**,
and iroh to UDP 4433. Keep the API on loopback, or explicitly set `PYLON_API_BIND` to a
private interface with access controls. Never forward the entire internal API publicly.
The sample Caddyfile exposes only discovery and health over HTTPS. Set its hostname to
match `PYLON_APPLICATION_ADDRESS`, then run Caddy on that host. Allow UDP 4433 if you
advertise a direct address; otherwise configure a reachable relay. The application host
must serve `/.well-known/koinon-pylon` before a station can register.

## Connect a station

1. Install the [Mac app](https://koinon.cloud/downloads/Pylon.dmg).
2. In Pylon, add your application host, complete your provider's sign-in, and approve
   sharing with the application whose name and address Pylon displays.
3. Choose or create the scope for that station. Use the same person's provider account
   for the first back-office session so it can see that scope.
4. Configure the printer's loaded stock. `catalog.json` contains one illustrative stock
   and no driver mappings. Add mappings only for printer languages your hardware supports,
   for example `{"driver_text":"Your ZPL driver", "document_formats":["application/x-zpl2"]}`
   in `fingerprints`, then restart the registry and reconnect the station. Raw printing
   requires a matching driver mapping; PDF support follows the installed print driver.

An application approval grants printing, weighing, listing and delegation. Removing it
withdraws that authority. Existing version-1 registrations do not silently acquire the
new permissions. Initial sign-in needs the provider and registry; a configured local
registry can serve jobs without the public Internet when the station remains reachable
and the caller's credential remains valid. Relay-only connections need their relay.

## Call the API

The requester reads POST JSON from stdin, uses `PYLON_API_URL` (default
`http://127.0.0.1:8081`) and `PYLON_TOKEN` for the bearer. It never follows redirects.
Successful response JSON goes to stdout; HTTP errors exit unsuccessfully.

Exchange an ID token from your application's OIDC authorization-code flow, with that
flow's nonce, for a session. Keep token-bearing files private and remove them afterward:

```sh
cargo run --locked --bin requester -- POST /api/session < session-request.json
```

`session-request.json` contains `{"id_token":"YOUR_ID_TOKEN","nonce":"YOUR_LOGIN_NONCE"}`.
Set `PYLON_TOKEN` to the response's `token`, through your shell's secure input or secret
manager. Do not put credentials in command history. Then:

```sh
cargo run --locked --bin requester -- GET /api/scopes
# If a scope is needed before station registration:
printf '%s' '{"name":"Warehouse"}' | cargo run --locked --bin requester -- POST /api/scopes
# Replace SCOPE_ID with a scope the person belongs to:
printf '%s' '{"name":"Warehouse service"}' | cargo run --locked --bin requester -- POST /api/scopes/SCOPE_ID/keys
```

Save the returned `secret` securely; the server shows it once. Set `PYLON_TOKEN` to
that API key for service calls. `GET /api/scopes` lists reachable stations and devices.
The `id` of a listed device is the value sent in a job:

```sh
printf '%s' '{"device":"SCALE_ID"}' | cargo run --locked --bin requester -- POST /api/weigh
cargo run --locked --bin requester -- POST /api/print < print-request.json
```

A print request contains:

```json
{
  "device": "PRINTER_ID",
  "job_id": "order-42-label",
  "name": "Order 42",
  "asked_by": "warehouse-operator",
  "document_format": "application/pdf",
  "copies": 1,
  "document": "BASE64_OF_YOUR_REAL_DOCUMENT"
}
```

Use one stable job ID per intended print. Reuse it for retries of the same request;
changing the ID can print again. Check the returned job state and failure, not just HTTP
success. The example intentionally contains no printable payload.

## Validation and deployment limits

The SDK's tests exercise simulated station registration, access control, signed jobs,
legacy exchanges and revocation. Template CI generates a fresh project, builds its
locked dependencies, starts the registry and runs the no-device smoke check. For a real
installation, separately verify provider login, approval, device listing, one deliberate
print/weigh, retry behavior and revocation. Native window automation and LAN discovery
were not verified in the Pylon 0.1.1 delivery; this template makes no stronger claim.

This starter hosts one application. No application UI, container orchestration or direct
requester is supplied. The internal `/ws` route has the delivered broad authenticated
read policy; keep it private and do not use it for tenant-isolated browser access.
The REST gateway checks scope membership. Token replay memory does not survive a restart;
connection admission has no global rate limit. See the SDK README for these limits.
