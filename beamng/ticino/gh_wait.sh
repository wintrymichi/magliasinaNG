#!/bin/bash
# gh_wait.sh N: wait until the workflow token has at least N API requests left in this hour (GitHub gives all jobs of a repository
# 1000 an hour together; asking costs none). 2026-12-28: the swap of 87 zones and their slices in the same hour used them up, eight slices lost.
need=${1:-50}
for _ in $(seq 40); do
  read -r left reset < <(gh api rate_limit --jq '.resources.core | "\(.remaining) \(.reset)"' 2>/dev/null) || { sleep 20; continue; }
  [ "${left:-0}" -ge "$need" ] && exit 0
  s=$((reset - $(date +%s) + 5 + RANDOM % 40)); [ $s -lt 10 ] && s=10
  echo "$left API requests left, $need wanted: waiting $s s"; sleep $s
done
