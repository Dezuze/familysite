#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Kollamparambil Family - Daily PostgreSQL & Media Backup Script
# Retention: 7 days in /var/backups/familysite
# ==============================================================================

APP_DIR="${APP_DIR:-/opt/familysite}"
BACKUP_ROOT="${BACKUP_ROOT:-/var/backups/familysite}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"

mkdir -p "$BACKUP_ROOT"

if [ -f "$APP_DIR/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "$APP_DIR/.env"
  set +a
fi

DB_USER_VAL="${POSTGRES_USER:-${DB_USER:-family_user}}"
DB_NAME_VAL="${POSTGRES_DB:-${DB_NAME:-family_db}}"

echo "[$(date -Iseconds)] Starting PostgreSQL backup..."
docker exec familysite-db pg_dump -U "$DB_USER_VAL" "$DB_NAME_VAL" | gzip > "$BACKUP_ROOT/db_${TIMESTAMP}.sql.gz"

echo "[$(date -Iseconds)] Starting media backup..."
tar -czf "$BACKUP_ROOT/media_${TIMESTAMP}.tar.gz" -C "$APP_DIR/Backend" media

echo "[$(date -Iseconds)] Pruning backups older than ${RETENTION_DAYS} days..."
find "$BACKUP_ROOT" -type f \( -name 'db_*.sql.gz' -o -name 'media_*.tar.gz' \) -mtime +"$RETENTION_DAYS" -delete

echo "[$(date -Iseconds)] Backup complete: $BACKUP_ROOT/db_${TIMESTAMP}.sql.gz"
