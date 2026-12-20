#!/bin/sh
# 僅在已核准、專供 SpecFlow 的 Linux 主機上手動執行。
set -eu
umask 077
cd "$(dirname "$0")"
test "$(id -u)" = 0 || { echo '請使用 sudo 執行' >&2; exit 1; }
test -r specflow.tar
test -r compose.aws.yml
test -r SHA256SUMS
sha256sum -c SHA256SUMS
docker compose version >/dev/null
install -d -m 700 /etc/specflow
cfg=/etc/specflow/pilot.env
if [ ! -f "$cfg" ]; then
  if docker volume inspect specflow-pilot_records >/dev/null 2>&1; then
    echo '資料卷已存在，請先還原原始金鑰檔' >&2
    exit 1
  fi
  python3 - "$cfg" <<'PY'
import secrets, sys
with open(sys.argv[1], "x", encoding="ascii") as config:
    for name in ("SPEC_DB_PASSWORD", "SPEC_ADMIN_TOKEN"):
        print(name + "=" + secrets.token_hex(32), file=config)
PY
fi
chmod 600 "$cfg"
docker compose --env-file "$cfg" -f compose.aws.yml config --quiet
docker load -i specflow.tar
docker compose --env-file "$cfg" -f compose.aws.yml up -d --wait
docker compose --env-file "$cfg" -f compose.aws.yml exec -T web alembic check
echo '已啟動。服務只監聽主機 127.0.0.1:18080。'
