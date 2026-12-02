#!/bin/sh
set -eu
. ./.env
exec cargo run --locked --bin registry
