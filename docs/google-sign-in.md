# Sign in with Google

Use Google as the identity provider for stations connecting to your registry. Pylon
opens Google sign-in in the system browser, then returns to the app so the person can
approve device access. This uses OpenID Connect (OIDC): Google supplies an ID token,
and the registry verifies it before accepting the sign-in.

You need [Pylon 0.1.2 or later](https://pylon.koinon.group/), a Google Cloud project you
can configure, and a registry generated from the [README](../README.md#generate-and-check).
The registry needs an HTTPS hostname and a reachable iroh connection for stations.

## Register the Google clients

1. In [Google Auth Platform](https://console.cloud.google.com/auth/overview), select
   your project and configure the application’s branding and audience. If an external
   application is still in testing, add the accounts that will sign in as test users.
2. Create an OAuth client with application type **Desktop app** for Pylon stations.
   Copy its client ID and the client secret Google assigns to that desktop client.
3. Use `openid`, `profile`, and `email` for sign-in. Pylon does not need Gmail or Drive
   permissions.
4. Register a separate client for your application’s own login flow. For a web
   application, use a **Web application** client and configure its authorized callback
   URL. Keep its secret on your backend.

Pylon uses PKCE and a temporary loopback callback such as
`http://127.0.0.1:54321/auth/callback`. The port changes for each sign-in. The station
client must be a **Desktop app**, not a web client registered with one fixed port.
See Google’s [desktop OAuth guide](https://developers.google.com/identity/protocols/oauth2/native-app)
for native-client registration and its [OpenID Connect guide](https://developers.google.com/identity/openid-connect/openid-connect)
for your application’s login flow.

### The desktop client-secret parameter is public

Google labels the desktop client’s token parameter `client_secret`, but installed
applications cannot keep it confidential. Pylon distributes this value in registry
discovery and sends it during the token exchange. PKCE protects the authorization code;
this parameter is not a substitute for it. Google explains the distinction in its
[installed-application overview](https://developers.google.com/identity/protocols/oauth2#installed).

**Use only the value assigned to the Desktop app client. Never put a web-application
secret, service-account key, or other confidential credential in
`PYLON_STATION_PUBLIC_CLIENT_SECRET`.**

## Configure the registry

After running `python3 scripts/init.py`, edit these entries in `.env`:

```sh
export PYLON_SERVER_NAME='My application'
export PYLON_APPLICATION_ADDRESS='registry.your-domain.example'
export PYLON_OIDC_ISSUER='https://accounts.google.com'
export PYLON_STATION_CLIENT_ID='YOUR_DESKTOP_CLIENT_ID.apps.googleusercontent.com'
export PYLON_STATION_REDIRECT_MODE='loopback'
export PYLON_STATION_PUBLIC_CLIENT_SECRET='YOUR_PUBLIC_DESKTOP_CLIENT_VALUE'
export PYLON_WEB_CLIENT_IDS='YOUR_APPLICATION_CLIENT_ID.apps.googleusercontent.com'
```

`PYLON_WEB_CLIENT_IDS` lists the clients whose ID tokens your application may exchange
for a registry session. Use the client ID for your application’s own login flow. If you
are checking station sign-in before implementing that flow, you can set it to the
desktop client ID temporarily. Station sign-in does not create an application session;
see [Call the API](../README.md#call-the-api) for that exchange.

Replace the example hostname with a host you control. Keep the generated endpoint key,
signing key, and database. Follow the README’s [deployment instructions](../README.md#run-and-validate-without-a-printer)
to expose discovery over HTTPS while keeping the job API private.

## Check the discovery documents

Your registry serves `https://YOUR_REGISTRY_HOST/.well-known/koinon-pylon`. Pylon uses
this public document to find the registry and its sign-in configuration. The registry
generates it; you do not need to write or maintain a separate JSON file.

Check that its `station_sign_in` field contains your settings:

```json
{
  "station_sign_in": {
    "redirect_mode": "loopback",
    "issuer": "https://accounts.google.com",
    "client_id": "YOUR_DESKTOP_CLIENT_ID.apps.googleusercontent.com",
    "public_client_secret": "YOUR_PUBLIC_DESKTOP_CLIENT_VALUE",
    "oidc_scopes": ["openid", "profile", "email"]
  }
}
```

This example shows only the sign-in field. Serve the complete generated document,
including the registry identity, application statements, and network addresses.
The desktop value above is deliberately public; your registry’s private signing keys
and your web client’s secret must never appear here.

Google separately serves `https://accounts.google.com/.well-known/openid-configuration`.
Pylon uses that document to discover Google’s authorization and token endpoints;
the registry uses Google’s published signing keys to verify ID tokens. You do not put
Google’s endpoint URLs into your registry document.

## Connect and verify a station

1. Start the registry and run the README’s [smoke check](../README.md#run-and-validate-without-a-printer).
   Confirm that public discovery contains your hostname, issuer, client ID, and loopback
   settings.
2. In Pylon’s **Sharing** tab, enter your registry host and a station name such as
   **Packing bench**. Choose **Sign in**.
3. Complete Google sign-in in the browser on the same computer as Pylon, then return
   to the app.
4. Review the application name and address in Pylon. Choose or create a scope and approve
   registration. Confirm that both the application and registry show **Connected**.
5. Sign in to your application with the same Google account and use
   [the API example](../README.md#call-the-api) to confirm that the registered station
   and its devices are listed.

Also check cancellation and refusal: cancelling a sign-in or declining access must not
register a new station. Keep tokens, authorization codes, invitation text, and account
details out of shared screenshots and logs. Use separate keys and data for test and
production registries.

## Troubleshooting

- **Redirect mismatch:** confirm that the station’s Google client is a Desktop app and
  registry discovery says `loopback`. Check the running registry’s configuration if
  discovery still shows an older setting.
- **Client secret is missing:** set `PYLON_STATION_PUBLIC_CLIENT_SECRET` to the value
  assigned to the Desktop app client and confirm that discovery includes it. Never
  substitute a confidential web-client secret.
- **Access blocked:** check the consent-screen audience, test-user list, and any Google
  Workspace administrator policy that applies to the account.
- **Browser cannot connect after login:** complete sign-in on the same computer within
  ten minutes. Cancelling in Pylon closes the temporary callback listener; start a new
  sign-in if it has closed.
- **Browser finishes but registration fails:** check that the registry can reach
  Google’s discovery and signing-key endpoints and that Pylon can reach the registry
  over iroh. The token must match the configured issuer, desktop client ID, and nonce.
  Keep these checks enabled; browser completion alone does not confirm registration.
