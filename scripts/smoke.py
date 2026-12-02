#!/usr/bin/env python3
"""No printer, station, identity-provider login or outgoing job is used."""
import json, urllib.request, urllib.error
public = 'http://127.0.0.1:8080'
internal = 'http://127.0.0.1:8081'
with urllib.request.urlopen(public + '/health') as r:
    assert r.status == 200
with urllib.request.urlopen(public + '/.well-known/koinon-pylon') as r:
    discovery = json.load(r)
assert discovery['station_event_version'] == 2
assert discovery['principal'] and discovery['applications'] and discovery['endpoint_id']
for base, status in [(public, 404), (internal, 401)]:
    try:
        urllib.request.urlopen(base + '/api/scopes')
        raise AssertionError('unauthenticated API unexpectedly succeeded')
    except urllib.error.HTTPError as e:
        assert e.code == status, (base, e.code)
print('PASS: v2 discovery, health, public API isolation, internal authentication')
