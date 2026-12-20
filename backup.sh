#!/usr/bin/env bash
# Vibe-Trading 数据备份：agent.env + 全部 named volumes → mounts/vibe-trading/backups
# 保留最近 KEEP 份；由 launchd 每周日 21:00 触发（com.yanghai.vibe-trading-backup）
set -euo pipefail

CONTAINER_DIR="$HOME/Documents/docker/containers/vibe-trading"
BACKUP_DIR="$HOME/Documents/docker/mounts/vibe-trading/backups"
IMAGE="vibe-trading-vibe-trading:latest"   # 复用项目镜像里的 tar，不额外拉取
KEEP=8
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$BACKUP_DIR/backup.log"

mkdir -p "$BACKUP_DIR"
exec >> "$LOG" 2>&1
echo "=== $(date '+%F %T') 开始备份 ==="

# 1) 配置文件
cp "$CONTAINER_DIR/agent/.env" "$BACKUP_DIR/agent.env.$STAMP"
echo "  配置已备份: agent.env.$STAMP"

# 2) named volumes（只读挂载，tar 打包）
for vol in $(docker volume ls --format '{{.Name}}' | grep '^vibe-trading_'); do
  out="$BACKUP_DIR/${vol}.${STAMP}.tar.gz"
  docker run --rm --user 0 --entrypoint tar \
    -v "$vol:/data:ro" -v "$BACKUP_DIR:/backup" "$IMAGE" \
    czf "/backup/$(basename "$out")" -C /data .
  echo "  卷已备份: $(basename "$out") ($(du -h "$out" | cut -f1))"
done

# 3) 只保留最近 KEEP 份
ls -1t "$BACKUP_DIR"/agent.env.* 2>/dev/null | tail -n +$((KEEP + 1)) | xargs rm -f
for vol in $(docker volume ls --format '{{.Name}}' | grep '^vibe-trading_'); do
  ls -1t "$BACKUP_DIR/${vol}."*.tar.gz 2>/dev/null | tail -n +$((KEEP + 1)) | xargs rm -f
done

echo "=== $(date '+%F %T') 备份完成 ==="
