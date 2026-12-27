# 重跑顺序（路径按生成时的环境写死，换机器先改 S 与 OUT）
for s in "dzg.py" "coll.py" "fp3.py" "multi.py dry" "cite.py" "multi.py" "wild.py" "verify_fix.py" "index.py"; do echo "== $s"; python3 $s || exit 1; done
