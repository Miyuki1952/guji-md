i=${1%@*}; b=${1#*@}
for n in 1 2 3; do D=/tmp/claude-0/s/904275036739/scratchpad/src/br2/$1~$n; if GIT_TERMINAL_PROMPT=0 timeout 120 git clone -q --depth 1 --single-branch -b $b https://github.com/kanripo/$i $D 2>/dev/null; then echo "OK $1 $n $(git -C $D rev-parse HEAD)"; exit; fi; sleep $((n*4)); done; echo "FAIL $1"
