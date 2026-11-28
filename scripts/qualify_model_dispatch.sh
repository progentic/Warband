#!/usr/bin/env bash
# Offline model-origin dispatch, ending at the same broker boundary as the Phase 3 gate.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(uname -mr)" = "6.8.0-142-generic x86_64"
source_tree() {
    git diff --quiet && test -z "$(git ls-files --others --exclude-standard)" &&
        test -z "$(git ls-files --others -- src cmd)" && git write-tree
}
tree=$(source_tree)
export LLVM_CONFIG=/usr/bin/llvm-config-19
out="$PWD/out/linux_amd64"
mkdir -p "$out/provider"
evidence=$(mktemp -d "$out/provider/model-dispatch-142.XXXXXXXX")
echo "Evidence directory: $evidence"
bash scripts/test_writer_open.sh linux_amd64 > "$evidence/store.log" 2>&1
bash scripts/build_custodian.sh > "$evidence/custodian.log" 2>&1
bash scripts/build_reconcile.sh > "$evidence/runtime.log" 2>&1
bash scripts/build_provider_transport.sh > "$evidence/provider.log" 2>&1
export ODIN_ROOT="$PWD/.local/toolchains/odin-linux_amd64"
export PATH="$ODIN_ROOT:$("$LLVM_CONFIG" --bindir):$PATH"
sqlite="$PWD/.local/dependencies/sqlite/555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76/linux_amd64"
dest=$(sudo mktemp -d /var/lib/warband-dispatch.XXXXXXXX)
trap 'sudo rm -f "$dest"/{normal,proof}/{model-request,transport-normal,provider_handoff.py}; sudo rmdir "$dest"/{normal,proof} "$dest"' EXIT
sudo chmod 755 "$dest"
sudo install -d -m755 "$dest"/{normal,proof}
for variant in normal proof; do
    binary="$out/reconcile/model-dispatch-$variant"
    proof=false
    if [[ $variant == proof ]]; then proof=true; fi
    odin build cmd/model-request -target:linux_amd64 -vet -warnings-as-errors -define:WARBAND_MODEL_DISPATCH=true \
        "-define:WARBAND_MARKER_GATE_PROOF=$proof" "-collection:warband_sqlite=$sqlite" "-extra-linker-flags:-L$out/reconcile" "-out:$binary"
    sudo install -m555 "$binary" "$dest/$variant/model-request"
    sudo install -m555 "$out/provider/transport-normal" scripts/provider_handoff.py "$dest/$variant/"
    sha256sum "$dest/$variant"/* > "$evidence/$variant-identity.txt"
done
mkdir "$evidence/traces"
sudo systemd-run --quiet --scope -p MemoryMax=256M -p MemorySwapMax=0 unshare --mount --propagation private --net \
    strace -ff -qq -o "$evidence/traces/trace" -e trace=process /usr/bin/python3 -u \
    tests/integration/linux/test_issuer_handoff.py --dispatch "$dest" "$evidence" > "$evidence/model.jsonl" 2> "$evidence/model-stderr.log"
sudo systemd-run --quiet --scope -p MemoryMax=256M -p MemorySwapMax=0 /usr/bin/python3 -c '
import sys
sys.path.insert(0,"tests/integration/linux")
from test_marker_dispatch import run
run()
' > "$evidence/marker.jsonl" 2> "$evidence/marker-stderr.log"
test "$(source_tree)" = "$tree"
python3 scripts/grade_phase4_negatives.py --seal-dispatch "$evidence" "$tree"
