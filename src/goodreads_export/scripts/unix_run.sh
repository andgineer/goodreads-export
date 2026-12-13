#!/bin/bash
set -euo pipefail

export GOODREADS_EXPORT_DATA_DIR={{DATA_DIR}}
export PATH="${HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH}"

log_dir={{LOG_DIR}}
log_file="${log_dir}/goodreads-export-$(date +%F).log"
mkdir -p "$log_dir"
find "$log_dir" -name 'goodreads-export-*.log' -mtime +30 -delete 2>/dev/null || true

{
  echo "$(date '+%F %T') ===== goodreads-export sync"
  result=0
  {{EXECUTABLE}} sync --scheduled || result=$?
  echo "===== RESULT: exit $result"
} >> "$log_file" 2>&1

exit "$result"
