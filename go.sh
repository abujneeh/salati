git add -A; git commit -qm "Measure the hiding delay"; git push -q origin HEAD:refs/heads/claude/band-test 2>&1|tail -1; sleep 8
for i in $(seq 25); do sleep 6; ID=$(gh run list --branch claude/band-test -L1 --json databaseId,status -q '.[0]|"\(.databaseId) \(.status)"'); [ "${ID#* }" = completed ] && break; done
for J in $(gh run view ${ID% *} --json jobs -q '.jobs[].databaseId'); do gh api repos/abujneeh/salati/actions/jobs/$J/logs | cut -c30- | grep -aE "^[1-7]-.* bar|^hidden|RESULT|Error|Trace|line "; done
