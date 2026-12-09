#!/bin/sh
# Run with Python 3.11 and an environment that provides Atheris 2.2.2.
set -eu
if [ "$#" -ne 2 ]; then
    echo "Usage: sh reproduce.sh SEEDED_PROJECT FIXED_PROJECT" >&2
    exit 2
fi
before=$(cd "$1" && pwd)
after=$(cd "$2" && pwd)
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
python=${PYTHON:-python3.11}
work=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1
echo "Run directory: $work"
cd "$work"
mkdir seeds-pre seeds-post
printf '\001' > seeds-pre/one
printf '\144' > seeds-pre/one-yuan
printf '\377\377\177' > seeds-pre/large
cp seeds-pre/* seeds-post/
status=0
LAB4_PROJECT="$before" "$python" "$here/fuzz_money.py" seeds-pre \
    -seed=20261209 -runs=10000 -max_len=3 -print_final_stats=1 \
    -exact_artifact_path=counterexample.bin > before.log 2>&1 || status=$?
cat before.log
[ "$status" -eq 77 ] && [ -s counterexample.bin ] &&
    grep -q ZeroDivisionError before.log || {
        echo "The expected seeded failure was not observed (exit $status)." >&2
        exit 1
    }
LAB4_PROJECT="$after" "$python" "$here/fuzz_money.py" counterexample.bin \
    -runs=1 -max_len=3 -seed=20261209 > after-replay.log 2>&1
cat after-replay.log
LAB4_PROJECT="$after" "$python" "$here/fuzz_money.py" seeds-post \
    -seed=20261209 -runs=10000 -max_len=3 -print_final_stats=1 > after-fuzz.log 2>&1
cat after-fuzz.log
