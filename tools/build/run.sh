cd /tmp/claude-0/s/904275036739/scratchpad/work
# ngram.py 只在对勘结果有变时需要重跑; undo.pkl 须先清掉
rm -f undo.pkl
for s in "dzg.py" "zh.py" "chkzh.py" "coll.py" "fp3.py" "multi.py dry" "cite.py" "multi.py" "ngram.py" "decide.py" "ding.py" "wild.py" "verify_fix.py" "index.py"; do echo "== $s $(date +%T)"; python3 $s || { echo "FAILED $s"; exit 1; }; done; echo "ALLDONE $(date +%T)"
