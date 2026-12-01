#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    printf '%s\n' "Usage: sh run.sh IMAGE NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi

source_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
output=$2
mkdir "$output"
container=$(docker create --network none --cap-add NET_ADMIN --cap-add SYS_ADMIN \
    --security-opt no-new-privileges=true --security-opt systempaths=unconfined \
    -e PYTHONDONTWRITEBYTECODE=1 \
    -e TZ=Europe/Moscow \
    --mount "type=bind,src=$source_dir/experiment.py,dst=/lab/experiment.py,readonly" \
    --mount "type=bind,src=$source_dir/topology.py,dst=/lab/topology.py,readonly" \
    "$1" sh -c 'mkdir /evidence && exec python experiment.py /evidence')
trap 'docker rm -f "$container" >/dev/null' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

status=0
docker start -a "$container" || status=$?
docker cp "$container:/evidence/." "$output"
exit "$status"
