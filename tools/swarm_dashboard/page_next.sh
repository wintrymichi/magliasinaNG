#!/bin/sh
# Fold the newest saved list_events page into usage.json; with "fwd" also store its last_id as the next cursor.
f=$(ls -t /tmp/claude-tool-results/*/mcp-*list_events*.txt | head -1)
d=$(dirname "$0")
python3 "$d/swarm_events.py" "$f"
python3 -c "
import sys;sys.path.insert(0,'$d');import swarm_events as s;p=s.page('$f');print('first',p['first_id'],'last',p['last_id'],'more',p['has_more'],p['data'][-1]['created_at'] if p['data'] else '')
if '$1'=='fwd' and p.get('last_id'): open('/mnt/project-files/swarm_status/cursor.txt','w').write(p['last_id'])"
cat /mnt/project-files/swarm_status/cursor.txt; echo
