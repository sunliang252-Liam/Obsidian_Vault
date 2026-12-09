#!/bin/bash
# inspect_snapshot.sh — 只做“体检”：看快照压缩包里是什么、镜像怎么分区、PG 版本与数据目录
# 用法: wsl -d Ubuntu -u root -e bash /mnt/d/Workspace/Obsidian_Vault/tools/inspect_snapshot.sh
set -uo pipefail
DIR=/mnt/f/vps_snapshot
ARCH="$DIR/snapshot.tar.gz"

echo "== 1) 文件与 md5 =="
ls -lh "$ARCH"
echo -n "md5: "; md5sum "$ARCH" | awk '{print $1}'
echo "预期: 0a9775e9a6c25187cd0c4f3782f0cc22"

echo "== 2) 压缩包内容（前 20 条） =="
tar tzf "$ARCH" 2>/dev/null | head -20
echo "总条目: $(tar tzf "$ARCH" 2>/dev/null | wc -l)"

echo "== 3) 解压（若尚未解压） =="
mkdir -p "$DIR/extract"
if [ -z "$(ls -A "$DIR/extract" 2>/dev/null)" ]; then
  tar xzf "$ARCH" -C "$DIR/extract"
  echo "解压完成"
else
  echo "已有解压内容，跳过"
fi
ls -lh "$DIR/extract"

echo "== 4) 识别镜像格式 =="
for f in "$DIR"/extract/*; do
  [ -f "$f" ] || continue
  echo "--- $f"
  file "$f"
done

echo "== 5) 找 ext4 镜像并尝试挂载 =="
IMG=$(ls "$DIR"/extract/*.img 2>/dev/null | head -1)
if [ -z "$IMG" ]; then
  IMG=$(find "$DIR/extract" -maxdepth 2 -type f -size +100M | head -1)
fi
echo "候选镜像: $IMG"
if [ -n "$IMG" ]; then
  # 判断是整盘还是单分区
  fdisk -l "$IMG" 2>/dev/null | head -20
  LOOP=$(losetup -fP --show "$IMG" 2>/dev/null) && echo "已挂 loop: $LOOP" || echo "losetup 失败"
  if [ -n "${LOOP:-}" ]; then
    lsblk "$LOOP" 2>/dev/null
    MNT=/mnt/snapshot
    mkdir -p "$MNT"
    for part in "$LOOP"p* "$LOOP"; do
      [ -b "$part" ] || continue
      if mount -o ro "$part" "$MNT" 2>/dev/null; then
        echo "已挂载 $part -> $MNT"
        break
      fi
    done
    echo "== 6) 系统识别 =="
    [ -f "$MNT/etc/os-release" ] && grep -E "^(PRETTY_NAME|VERSION_ID)" "$MNT/etc/os-release"
    echo "== 7) PostgreSQL =="
    ls "$MNT/usr/lib/postgresql" 2>/dev/null || \
      ls "$MNT"/usr/pgsql-* 2>/dev/null || echo "  (未找到 pg 二进制目录)"
    echo "-- 数据目录 --"
    du -sh "$MNT"/var/lib/postgresql/*/main 2>/dev/null
    du -sh "$MNT"/var/lib/pgsql/* 2>/dev/null
    echo "-- datadir 版本 --"
    cat "$MNT"/var/lib/postgresql/*/main/PG_VERSION 2>/dev/null
    echo "== 8) 库列表 =="
    [ -f "$MNT/etc/systemd/system/ro-sql.service" ] && echo "  有 ro-sql.service" || echo "  无 ro-sql.service"
    echo "== 9) 磁盘占用 =="
    df -h / /mnt/f 2>/dev/null | tail -3
  fi
fi
echo "== 完 =="
