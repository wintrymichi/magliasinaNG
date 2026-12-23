#!/bin/sh
# Fold the newest saved list_events page into usage.json; with "fwd" also store its last_id as the next cursor.
# Another session: SWARM_KEY=terreno [PAGE=file] sh page_next.sh fwd  -> usage_terreno.json, cursor_terreno.txt
k=${SWARM_KEY:+_$SWARM_KEY}
S=/mnt/project-files/swarm_status
export SWARM_USAGE=$S/usage$k.json
f=${PAGE:-$(ls -t /tmp/claude-tool-results/*/* | head -1)}
d=$(dirname "$0")
python3 "$d/swarm_events.py" "$f"
python3 -c "
import sys;sys.path.insert(0,'$d');import swarm_events as s;p=s.page('$f');print('first',p['first_id'],'last',p['last_id'],'more',p.get('has_more'),p['data'][-1]['created_at'] if p['data'] else '')
if '$1'=='fwd' and p.get('last_id'): open('$S/cursor$k.txt','w').write(p['last_id'])"
cat $S/cursor$k.txt; echo
