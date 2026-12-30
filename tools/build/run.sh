cd "${GUJI_SCRATCH:-/tmp/claude-0/s/904275036739/scratchpad}/work"
# 从源文件重建全部成品。multi.py、seg.py sum、coll.py 会直接改写正文, 不能单独重跑, 要重跑须从 dzg.py 开始;
# decide.py 只读 cand.pkl, 可反复单跑。fp3.py(第三方配对)会重写 wit.json。seg.py find 只在有书由整部改归篇段时需要。
# 可选残码增强(需已有 pua.pkl / best.json / wild.csv): 先运行 python3 pua_multi.py 与 python3 kr_gaiji_infer.py, 再从 kr.py/dzg.py 重建。
rm -f undo.pkl zh.pkl cand/*.pkl
for s in "dzg.py" "zh.py" "chkzh.py" "coll.py" "fp3.py" "multi.py dry" "seg.py find" "seg.py sites" "cite.py" "multi.py" "seg.py sum" "ngram.py" "decide.py" "ding.py" "wild.py" "verify_fix.py" "index.py" "lk.py"; do echo "== $s $(date +%T)"; python3 $s || { echo "FAILED $s"; exit 1; }; done; echo "ALLDONE $(date +%T)"
