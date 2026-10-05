#!/bin/sh
# Resmî imajla aynı: ilk argüman `minio` değilse önüne eklenir (compose: `command: server /data ...`).
if [ "${1}" != "minio" ] && [ -n "${1}" ]; then
  set -- minio "$@"
fi
exec "$@"
