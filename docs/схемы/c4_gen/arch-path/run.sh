#!/bin/bash
# usage: run.sh d1|d2 [scale]
set -e
cd "$(dirname "$0")"
n=$1; sc=${2:-1}
read W H < <(python3 $n.py ../out/$n.html | tail -1)
python3 $n.py ../out/$n.html | grep CHECK || true
node shot.js "$PWD/../out/$n.html" ../out/$n.png $W $H --check --scale $sc | python3 -c "
import json,sys
r=json.load(sys.stdin)
for o in r['overflow']: print('OVF',o['id'],o['box'],o['content'])
for o in r['overlaps']: print('OVL',o)
"
echo "$W $H"
