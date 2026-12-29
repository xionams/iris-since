#!/usr/bin/env bash
# Take one snapshot per IRIS version: ./collect.sh 2026.1 2026.2 2026.3
# A version whose built-in Community license has expired will not start and is skipped.
set -u
cd "$(dirname "$0")"; mkdir -p snapshots
for v in "$@"; do
  name="since-$v"
  echo "== $v"
  docker rm -f "$name" >/dev/null 2>&1
  # Start IRIS ourselves: the container only has to live for one session.
  docker run -d --name "$name" --entrypoint sleep "intersystemsdc/iris-community:$v" infinity >/dev/null || continue
  if docker exec "$name" iris start IRIS quietly && docker exec "$name" iris list | grep -q running; then
    docker cp -q src/Since/Extract.cls "$name:/tmp/Extract.cls"
    docker exec -i "$name" iris session IRIS -U USER <<'OS'
do $system.OBJ.Load("/tmp/Extract.cls","ck")
do ##class(Since.Extract).Run("/tmp/snapshot.jsonl")
halt
OS
    docker cp -q "$name:/tmp/snapshot.jsonl" "snapshots/$v.jsonl" && wc -l "snapshots/$v.jsonl"
  else
    echo "$v did not start"
    docker exec "$name" tail -n 5 /usr/irissys/mgr/messages.log
  fi
  docker rm -f "$name" >/dev/null
done
