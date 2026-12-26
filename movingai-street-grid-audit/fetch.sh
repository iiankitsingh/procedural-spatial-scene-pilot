#!/bin/sh
set -eu
mkdir -p data
for city in Berlin Boston London; do
  host=www.movingai.com
  if [ "$city" = Berlin ]; then host=movingai.com; fi
  for suffix in map.zip map-scen.zip; do
    name="${city}_0_256.${suffix}"
    curl -fLsS --retry 2 --max-time 45 "https://${host}/benchmarks/street/${name}" -o "data/${name}"
  done
done
(cd data && sha256sum -c SOURCES.sha256)
