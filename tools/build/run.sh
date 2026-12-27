cd /tmp/claude-0/s/904275036739/scratchpad/work
for s in "dzg.py" "coll.py" "fp3.py" "multi.py" "verify_fix.py" "index.py"; do echo "== $s $(date +%T)"; python3 $s || { echo "FAILED $s"; exit 1; }; done; echo "ALLDONE $(date +%T)"
