# Google desktop sign-in

This exercises your own registry with Google as its identity provider. Auth0 is not
required. Use a Pylon build that supports loopback callbacks; the original Pylon 0.1.1
build 7 does not. Existing custom-scheme sign-ins keep working with the default setting.

## Register a desktop client

In [Google Auth Platform](https://console.cloud.google.com/auth/overview), select a
project for your application and configure its branding and audience. For an external
application still in testing, add the Google accounts you will use as test users.
Request only `openid`, `profile`, and `email`; this registry needs no Gmail or Drive access.
Create an OAuth client with application type **Desktop app** and copy its client ID
and the client secret Google assigns to that **desktop** client.

Pylon opens the system browser and uses PKCE. It binds a temporary listener to
`127.0.0.1` before opening the page and sends Google a redirect such as
`http://127.0.0.1:54321/auth/callback`. The port changes each time. Do not register a
Web application client with one fixed callback port for this flow.

Google requires its desktop client-secret parameter during token exchange. For installed
apps, Google explicitly treats this as a publicly distributed value, not a confidential
credential. Pylon publishes it as `public_client_secret` in registry discovery and sends
it only in the token POST, never in the browser authorization URL. PKCE still protects
the authorization code. **Never put a web-application secret, service-account key, or
other confidential credential in this setting.**

Google's [desktop OAuth instructions](https://developers.google.com/identity/protocols/oauth2/native-app)
describe the loopback flow and native-client registration. Its
[installed-application overview](https://developers.google.com/identity/protocols/oauth2#installed)
explains why this client parameter is not treated as confidential.

## Configure and expose the registry

After generating the project and running `python3 scripts/init.py`, edit these entries
in the generated `.env`:

```sh
export PYLON_SERVER_NAME='Foo Corp'
export PYLON_APPLICATION_ADDRESS='registry.your-domain.example'
export PYLON_OIDC_ISSUER='https://accounts.google.com'
export PYLON_STATION_CLIENT_ID='YOUR_DESKTOP_CLIENT_ID.apps.googleusercontent.com'
export PYLON_STATION_REDIRECT_MODE='loopback'
export PYLON_STATION_PUBLIC_CLIENT_SECRET='YOUR_PUBLIC_DESKTOP_CLIENT_VALUE'
```

The example hostname is a placeholder; use a host you control. Keep the generated
endpoint key, signing key, and database. Follow the README's Caddy/reverse-proxy setup
so the host serves `/.well-known/koinon-pylon` over HTTPS. The registry generates this
JSON; you do not write Google's endpoints into it manually.

`PYLON_WEB_CLIENT_IDS` is the allowlist for your business software's login tokens.
For a station-only test you may set it to the desktop client ID as well. For an actual
web application, register its own Google web client and put that ID in this allowlist.
This starter does not include a web login page or automatically create a back-office
session when a station signs in.

The public discovery document must contain this fragment:

```json
"station_sign_in": {
  "redirect_mode": "loopback",
  "issuer": "https://accounts.google.com",
  "client_id": "YOUR_DESKTOP_CLIENT_ID.apps.googleusercontent.com",
  "public_client_secret": "YOUR_PUBLIC_DESKTOP_CLIENT_VALUE",
  "oidc_scopes": ["openid", "profile", "email"]
}
```

Retain the rest of the generated document: registry key, application statement,
addresses, and other fields. Pylon follows Google's own
`/.well-known/openid-configuration` to obtain its authorization and token endpoints.

## Validate the complete flow

1. Run the normal build and smoke checks in the README. They do not authenticate.
2. Fetch your public discovery document and verify the issuer, client ID, callback mode,
   registry name, and host are your own test settings.
3. In Pylon's Sharing tab, enter your registry host and a station name such as
   **Packing bench**. Choose **Sign in**.
4. Complete Google sign-in in the browser on the same computer as Pylon. The completion
   page tells you to return to Pylon. This page alone does not prove registration worked.
5. In Pylon, check the application name and address, choose or create a scope, and approve
   registration. Confirm the new registry is connected and its devices appear.
6. Cancel another sign-in and confirm it ends without registering. A declined Google
   request should also end without a grant. Keep the existing Koinon connection intact.

No printer job is necessary for this authentication test. To test your back office,
complete its separate OIDC login and follow the README's authenticated API example.
Keep tokens, authorization codes, invitation text, and account details out of public
screenshots or logs. A temporary test registry should use its own persisted keys and
data; do not reuse production identities.

## Troubleshooting

- **Redirect mismatch:** check that the Google client is a Desktop app and the public
  discovery document says `loopback`. A cached copy can still advertise old settings.
- **Client secret is missing:** set `PYLON_STATION_PUBLIC_CLIENT_SECRET` to the value
  assigned to this Desktop app client, and verify the running registry advertises it.
  This value is public; it is never a confidential web-client credential.
- **Access blocked:** verify the account is permitted by your consent-screen audience,
  test-user list, and any Google Workspace administrator policy.
- **Browser cannot connect after login:** use the same computer and finish within ten
  minutes. Cancelling in Pylon closes the local callback listener. Start sign-in again.
- **Browser finishes but registration fails:** check the registry's provider/JWKS access
  and its iroh reachability. The token must be issued by Google for the configured
  desktop client and carry the nonce Pylon requested. Do not disable these checks.
