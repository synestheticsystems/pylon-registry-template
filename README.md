# Run your own Pylon registry

Give your application a REST API for printers and USB scales connected to computers
running [Pylon](https://pylon.koinon.group/). Host the registry on your own server;
each station approves the application’s access to its devices.

This template includes two Rust programs:

- `registry` stores station registrations and provides the REST API.
- `requester` calls that API from the command line.

The registry uses the public [Pylon SDK](https://github.com/synestheticsystems/pylon-sdk)
at a fixed commit. Your application supplies its own user interface and sign-in flow.
For application-to-Pylon connections without a registry, use the SDK’s
[direct sender](https://github.com/synestheticsystems/pylon-sdk/tree/main/pylon/sender).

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

## Configure sign-in

Edit `.env` for your installation:

| Setting | Value to supply |
| --- | --- |
| `PYLON_SERVER_NAME` | The application name people see when approving access |
| `PYLON_APPLICATION_ADDRESS` | Your application/registry host, without scheme or path |
| `PYLON_OIDC_ISSUER` | Your provider's HTTPS issuer, without trailing slash |
| `PYLON_STATION_CLIENT_ID` | A public native OIDC client using authorization code + PKCE |
| `PYLON_STATION_REDIRECT_MODE` | `custom_scheme` for `group.koinon.pylon:/auth/callback`, or `loopback` for a desktop client accepting `http://127.0.0.1:<ephemeral-port>/auth/callback` |
| `PYLON_STATION_PUBLIC_CLIENT_SECRET` | Optional **public desktop-client** token parameter for Google. Deliberately published in discovery; never use a confidential web-client secret or service-account credential. Requires `loopback`. |
| `PYLON_WEB_CLIENT_IDS` | Comma-separated client IDs whose ID tokens your application exchanges for a registry session |
| `PYLON_DATABASE_URL` | `sqlite:data/registry.sqlite`, or your Postgres URL |
| `PYLON_RELAYS` | `iroh-public`, your relay URL, or `disabled` |
| `PYLON_ADVERTISED_ADDRESSES` | Optional comma-separated public `IP:UDP-port` addresses for direct reachability |

Register a public native client for station sign-in and separate clients for your
application. The identity provider must offer OpenID Connect discovery over HTTPS,
authorization code sign-in with S256 PKCE, and RS256 ID tokens containing `sub`, `iss`,
`aud`, `exp` and the requested `nonce`. Pylon requests `openid profile email`.
Choose the callback mode accepted by the native client’s provider configuration.

[Configure Google sign-in](docs/google-sign-in.md) for a complete example. When choosing
another provider, check its native-app documentation against these requirements and
validate the full sign-in and registration flow before deployment.

Your application owns its separate OIDC login and nonce validation. Its ID token must
be issued to a client listed in `PYLON_WEB_CLIENT_IDS` before it can be exchanged for
a registry session. Signing in on a station does not sign in your application’s user
interface.

## Run and validate without a printer

```sh
sh scripts/run.sh
# In another terminal:
python3 scripts/smoke.py
```

The smoke check uses the default local ports and needs no provider login. It checks
health and discovery, that public HTTP refuses the job API, and that the internal API
requires authentication. Then [connect a station](#connect-a-station) to verify sign-in
and device access.

The registry binds public discovery to TCP 8080, the internal API to **127.0.0.1:8081**,
and iroh to UDP 4433. Keep the API on loopback, or explicitly set `PYLON_API_BIND` to a
private interface with access controls. Never forward the entire internal API publicly.
The sample [Caddyfile](Caddyfile) exposes only discovery and health over HTTPS. Set its
hostname to match `PYLON_APPLICATION_ADDRESS`, then run Caddy on that host. Allow UDP 4433 if you
advertise a direct address; otherwise configure a reachable relay. The application host
must serve `/.well-known/koinon-pylon` before a station can register. The registry
generates this document from its configuration; keep the full response available
through the proxy, including its application statements and connection information.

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
withdraws that authority. Initial sign-in needs the provider and registry. A configured
local registry can serve jobs without the public Internet when the station remains reachable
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

Before using the registry for live work, verify sign-in, application approval, device
listing, one deliberate print or weighing request, retry behavior, and revocation with
your own provider, network, and hardware. Check the station’s name and devices, then
confirm that removing access prevents further requests.

This template hosts one application. Keep the internal API and `/ws` route on a private
network with access controls. REST requests are checked against scope membership;
`/ws` permits broad reads to authenticated clients and must not be exposed to browser
clients that require tenant isolation.

Token replay memory does not survive a registry restart, and connection admission has
no global rate limit. Apply network access controls and rate limits appropriate to your
installation. See the SDK’s [registry settings and limits](https://github.com/synestheticsystems/pylon-sdk#registry-settings-and-limits)
for details.
