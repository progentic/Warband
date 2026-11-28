#!/usr/bin/env bash
# Qualification-only profiles on the isolated preproduction kernel.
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
evidence=$(mktemp -d "$out/provider/model-completion-142.XXXXXXXX")
echo "Evidence directory: $evidence"
bash scripts/test_writer_open.sh linux_amd64 > "$evidence/store.log" 2>&1
bash scripts/build_custodian.sh > "$evidence/custodian.log" 2>&1
bash scripts/build_reconcile.sh > "$evidence/runtime.log" 2>&1
bash scripts/build_provider_transport.sh > "$evidence/provider.log" 2>&1
export ODIN_ROOT="$PWD/.local/toolchains/odin-linux_amd64"
export PATH="$ODIN_ROOT:$("$LLVM_CONFIG" --bindir):$PATH"
sqlite="$PWD/.local/dependencies/sqlite/555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76/linux_amd64"
dest=$(sudo mktemp -d /var/lib/warband-model-completion.XXXXXXXX)
variants=(normal fault binding race commit15 commit16 commit17)
cleanup() {
    for variant in "${variants[@]}"; do
        if [[ -d $dest/$variant ]]; then
            sudo rm -f "$dest/$variant"/{model-request,transport-normal,provider_handoff.py}
            sudo rmdir "$dest/$variant"
        fi
    done
    sudo rmdir "$dest"
}
trap cleanup EXIT
sudo chmod 755 "$dest"
for variant in "${variants[@]}"; do
    flags=()
    case "$variant" in
        fault) flags+=(-define:WARBAND_COMPLETION_PROOF=true) ;;
        binding) flags+=(-define:WARBAND_MODEL_ACCEPT_BINDING_STOP=true) ;;
        race) flags+=(-define:WARBAND_COMPLETION_ACCEPT_BARRIER=true) ;;
        commit*) flags+=("-define:WARBAND_COMPLETION_COMMIT_STOP=${variant#commit}") ;;
    esac
    binary="$out/reconcile/model-complete-$variant"
    odin build cmd/model-request -target:linux_amd64 -vet -warnings-as-errors -define:WARBAND_MODEL_COMPLETION=true \
        "${flags[@]}" "-collection:warband_sqlite=$sqlite" "-extra-linker-flags:-L$out/reconcile" "-out:$binary"
    sudo install -d -m755 "$dest/$variant"
    sudo install -m555 "$binary" "$dest/$variant/model-request"
    sudo install -m555 scripts/provider_handoff.py "$out/provider/transport-normal" "$dest/$variant/"
    sha256sum "$dest/$variant"/* > "$evidence/$variant-identity.txt"
done
sha256sum "$out/reconcile"/{marker-approval,marker-worker,marker-supervisor,marker-supervisor-proof} > "$evidence/worker-identity.txt"
mkdir "$evidence/traces"
scope=(sudo systemd-run --quiet --scope -p MemoryMax=256M -p MemorySwapMax=0)
"${scope[@]}" unshare --mount --propagation private --net strace -ff -qq -y -o "$evidence/traces/trace" \
    -e trace=process,openat,fsync,close,socket,connect /usr/bin/python3 -u \
    tests/integration/linux/test_issuer_handoff.py --completion "$dest" "$evidence" > "$evidence/model.jsonl" 2> "$evidence/model-stderr.log"
"${scope[@]}" /usr/bin/python3 -u tests/integration/linux/test_marker_completion.py > "$evidence/marker.log" 2>&1
test "$(source_tree)" = "$tree"
python3 scripts/grade_phase4_negatives.py --seal-completion "$evidence" "$tree"
