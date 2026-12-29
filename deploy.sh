#!/usr/bin/env bash
# 考研助手 · 一键容器化部署（单容器：后端 + 前端产物；数据库用现成的 PG）
#
# 数据库连接读取顺序：
#   1) 环境变量 DATABASE_URL（本次执行时显式传入）
#   2) backend/.env 里的 DATABASE_URL（推荐：线上 PG 信息就配在那里）
#   3) 兜底默认 host.docker.internal:5432（连宿主机发布的 PG）
#
# 用法：
#   ./deploy.sh                      # 常规部署，端口 28080
#   PORT=3000 ./deploy.sh            # 换宿主机端口
#   DATABASE_URL=postgres://... ./deploy.sh   # 临时覆盖数据库
set -e
cd "$(dirname "$0")"

NAME=kaoyan-copilot
PORT="${PORT:-28080}"

# 从 backend/.env 提取配置（存在则用）
ENV_FILE="backend/.env"
DB_URL="${DATABASE_URL:-}"
if [ -z "$DB_URL" ] && [ -f "$ENV_FILE" ]; then
  DB_URL=$(grep -E '^DATABASE_URL=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"' || true)
  echo "==> 使用 $ENV_FILE 中的数据库配置"
fi
[ -z "$DB_URL" ] && DB_URL="postgresql+psycopg://root:root@host.docker.internal:5432/kaoyan" && echo "==> 未找到数据库配置，默认连宿主机 host.docker.internal:5432"

# 容器视角修正：localhost/127.0.0.1 在容器内指向容器自身，须换成宿主机地址
# （线上 .env 配真实 PG 地址时不受影响）
case "$DB_URL" in
  *"@localhost:"*|*"@127.0.0.1:"*)
    DB_URL=$(echo "$DB_URL" | sed -E 's/@(localhost|127\.0\.0\.1):/@host.docker.internal:/')
    echo "==> 已把 localhost 转为 host.docker.internal（容器内无法访问宿主机的 localhost）"
    ;;
esac

VITE_BASE="${VITE_BASE:-/}"
echo "==> 构建镜像 $NAME（国内源：npm 淘宝 / pip 清华，base=$VITE_BASE）"
docker build --build-arg VITE_BASE="$VITE_BASE" -t "$NAME" .

# 数据库初始化 SQL：四个考试域的数据基线（题目/卷子/考点/词汇/知识卡）
#   —— backend/data-sql/ 下按「域目录 → 表文件 → ~8MB 分片」拆开的明文 INSERT（随 git 走，
#   由 scripts/export_data_sql.py 从本地库导出），这里用一次性容器把它灌进数据库。
#   **不需要 data/raw，也不需要 pg_dump 迁移**：空库 ~10 秒灌满；已有数据的库上是 no-op
#   （ON CONFLICT DO NOTHING + setval）。整次导入一个事务，失败整体回滚。
#   放在停旧容器之前：导入失败不影响正在跑的站点。跳过：SKIP_DATA_SQL=1（环境变量或 backend/.env）
#   **目标库已有数据且 id 空间与本地不一致时**（例如服务器上已有由管线建好的域），必须在 .env 写
#   SKIP_DATA_SQL=1，数据更新改走 scripts/select_data_sql.py 选择性导入（见 docs/RUN.md「已有库怎么灌」）。
SKIP_DATA_SQL="${SKIP_DATA_SQL:-}"
if [ -z "$SKIP_DATA_SQL" ] && [ -f "$ENV_FILE" ]; then
  SKIP_DATA_SQL=$(grep -E '^SKIP_DATA_SQL=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"' || true)
fi
if [ "$SKIP_DATA_SQL" != "1" ] && [ -d backend/data-sql ]; then
  echo "==> 导入数据库初始化 SQL（幂等，空库 ~10 秒）"
  if ! docker run --rm --network "${NETWORK:-bridge}" \
       --add-host=host.docker.internal:host-gateway \
       -e DATABASE_URL="$DB_URL" \
       -v "$(pwd)/backend/data-sql:/app/data-sql:ro" \
       "$NAME" python -I scripts/import_data_sql.py ; then
    echo "⚠️  初始化 SQL 导入失败：已有数据的站点仍可用；若是空库会是空站，请查上方报错" >&2
  fi
fi

echo "==> 停掉旧容器（若有）"
docker rm -f "$NAME" >/dev/null 2>&1 || true

VOL_ARGS=()
HOST_ASSETS="${HOST_ASSETS_DIR:-$(pwd)/data/assets}"
if [ -d "$HOST_ASSETS" ]; then
  VOL_ARGS+=(-v "$HOST_ASSETS:/app/data/assets:ro")
  echo "==> 挂载原卷切片/图表: $HOST_ASSETS"
else
  echo "==> 提示：$HOST_ASSETS 不存在，原卷切片/图表将不可用（不影响答题判分）"
fi

# 管理员凭据：从 .env 读取并注入容器（避免使用仓库默认值建号）
AUTH_U="${AUTH_USERNAME:-}"
AUTH_P="${AUTH_PASSWORD:-}"
if [ -z "$AUTH_U" ] && [ -f "$ENV_FILE" ]; then
  AUTH_U=$(grep -E '^AUTH_USERNAME=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"' || true)
  AUTH_P=$(grep -E '^AUTH_PASSWORD=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"' || true)
fi
if [ -z "$AUTH_U" ] || [ -z "$AUTH_P" ]; then
  echo "错误：缺少 AUTH_USERNAME/AUTH_PASSWORD（backend/.env 或环境变量），拒绝以默认凭据部署" >&2
  exit 1
fi

NETWORK="${NETWORK:-}"
NET_ARGS=()
if [ -n "$NETWORK" ]; then
  NET_ARGS+=(--network "$NETWORK")
  echo "==> 加入 Docker 网络: $NETWORK"
fi

echo "==> 启动容器（端口 $PORT）"
docker run -d --name "$NAME" \
  "${NET_ARGS[@]}" \
  -p "${PORT}:28080" \
  -e DATABASE_URL="$DB_URL" \
  -e AUTH_USERNAME="$AUTH_U" \
  -e AUTH_PASSWORD="$AUTH_P" \
  -e APP_PREFIX="${APP_PREFIX:-}" \
  --add-host=host.docker.internal:host-gateway \
  "${VOL_ARGS[@]}" \
  --restart unless-stopped \
  "$NAME" >/dev/null

echo -n "==> 等待健康检查"
PREFIX="${APP_PREFIX:-}"
for i in $(seq 1 30); do
  # 健康检查必须带 APP_PREFIX（子路径部署时 /api/health 不存在，会误报超时）
  if curl -sf "http://localhost:${PORT}${PREFIX}/api/health" >/dev/null 2>&1; then
    echo " OK"
    break
  fi
  echo -n "."
  sleep 1
done
if ! curl -sf "http://localhost:${PORT}${PREFIX}/api/health" >/dev/null 2>&1; then
  echo " 超时！查看日志：docker logs $NAME" >&2
  exit 1
fi

# 软考四科（分析师/架构师/网规师/规管师）数据重建管线
#   ——「部署全自动（无需手动同步数据库/传数据）」的最后一块：
#   题库走随 git 走的 fixture（scripts/fixtures/ruankao_*.json），
#   管线在容器内跑一次即可把四科的数据重建到最新口径。
# 幂等：已是最新的库上跑是 no-op（~30 秒）。
# 失败不阻断部署（数据是上一次部署的版本，站点仍可用）。
if [ "${SKIP_DATA_PIPELINE:-}" != "1" ]; then
  echo "==> 重建软考四科数据（幂等）"
  if ! docker exec "$NAME" python -I scripts/import_soft_exams.py --pipeline ; then
    echo "⚠️  软考数据管线失败（不影响站点可用性），查看日志：docker logs $NAME" >&2
  fi
fi

# 原卷配图素材（案例计算题的表格/网络图、公式图选项）
#   —— 素材不入 git（体积大 + 涉版权），服务器上也没有 data/raw 可重解析，
#   所以只能**部署时按上游 URL 拉一遍**。
#   用一次性容器跑（不是 exec）：主容器的 /app/data/assets 是**只读挂载**，
#   一次性容器把它挂成可写 → 拉下来的图落到宿主的 assets 目录，
#   下次部署直接复用（已存在的文件跳过 → 幂等、几乎不耗流量）。
# 出口：代理可用就走代理，否则直连（app/core/fetch_net.py）。
#   软考四科图源在境内站点（rkpass/chaiding/lightsoft/qicoder）→ 直连通常通；
#   高项图源在 GitHub raw → 服务器拉不动时手动从本地同步（见 docs/RUN.md）。
if [ "${SKIP_ASSET_FETCH:-}" != "1" ] && [ -d "$HOST_ASSETS" ]; then
  echo "==> 拉取原卷配图素材（按上游 URL，已存在的跳过）"
  for SCRIPT in scripts/fetch_soft_images.py scripts/fetch_gaoxiang_images.py; do
    if ! docker run --rm --network "${NETWORK:-bridge}" \
         -v "$HOST_ASSETS:/app/data/assets" \
         "$NAME" python -I "$SCRIPT" ; then
      echo "⚠️  $SCRIPT 拉取失败（题目文字仍可正常作答，仅图片缺失）" >&2
    fi
  done
fi

echo ""
echo "部署完成 ✅  http://localhost:${PORT}${PREFIX}   （局域网：http://<本机IP>:${PORT}${PREFIX}）"
echo "数据库：$DB_URL"
echo "查看日志：docker logs -f $NAME"
exit 0
