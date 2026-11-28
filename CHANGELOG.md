# Changelog

All notable changes to Warband are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and version numbers follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 0.2.12 - 2026-11-28

### Added

- Added offline model-origin marker completion through confined execution, independent observation and evaluation, and at-most-once acceptance. The acceptance transaction rechecks the consumed request, and a fresh finalizer can recover confirmed evidence without a live grant.

## 0.2.11 - 2026-11-28

### Added

- Added offline dispatch qualification for an approved model-origin marker proposal. Both gate checks verify the consumed request against custody. The qualification reads back the claim and its payload or capability-expiry refusal and counts handoffs at the broker boundary.

## 0.2.10 - 2026-11-27

### Added

- The issuer records an observed, typed provider failure in custody before acknowledging it. The event binds the transport profile, issuance and count availability. Replay preserves the observation alongside any later expiry and leaves admission and approval semantics intact.

## 0.2.9 - 2026-11-27

### Changed

- The normal issuer sends its confirmed request and one-shot grant directly to the confined launcher. A separate provisioner delivers the sealed credential after privileged setup has dropped to a wait-only UID. The issuer decodes the bounded reply, admits a matching selection once, and presents the confirmed proposal for local CLI approval.

## 0.2.8 - 2026-11-27

### Added

- Added a non-fixture one-shot transport profile that requires the confined connector and system TLS roots. Its issuer reply carries the bounded disposition and validated selection. Offline qualification checks the success wire, rejection of the synthetic certificate before HTTP, and the matching fixture handshake.

## 0.2.7 - 2026-11-26

### Added

- Added offline Phase 4 negative-path qualification through synthetic provider replies, including two-request learned-promotion rejection. The grader records separate provider, catalog admission, approval, and post-claim observations and identifies outstanding live and downstream evidence.

## 0.1.0 - 2026-11-10

### Added

- Pure prepare-request classification for eligible pledges, exact pending replay and explicit scope, sequence, predecessor and pending-conflict rejection, with one focused six-case test and aligned ADR, guidance, inventory and traceability records.

## 0.0.3 - 2026-11-11

### Fixed

- Reconciled governance and phase status with recorded acceptance, authorized pure-code slices and Ubuntu rejection evidence.

## [0.0.2] - 2026-10-18

### Added

- Unpromoted native Ubuntu 26.04 compatibility profile with exact LLVM/Clang/LLD 19.1.7 dependencies, a separately named hosted job and inspectable build/input evidence.

### Changed

- Existing Linux toolchain scripts support explicit profile selection with exact OS, package and compiler-version checks; the original Ubuntu 24.04 and macOS profiles remain unchanged.
- Recorded the candidate's glibc CRT/runtime x86-64-v3 floor and the unexecuted native-profile rejecting cases. Publication of this evaluation does not promote the profile, accept ADR-0006 or select production architecture.

## [0.0.1] - 2026-10-12

### Changed

- Recorded project-owner acceptance of ADR-0007 for scoped Phase 1 E1 composition against the v0.0.0 implementation baseline.
- Aligned decision, engineering, verification and closure references with acceptance and the merged PR #3. Finding closure and overall Phase 1 acceptance remain separate; no application code or tests changed.

## [0.0.0] - 2026-10-12

### Added

- Runtime constitution, accepted initial ADRs, and architecture, contract, engineering, security and verification baselines.
- Repository-scoped agent guidance, governance review skill and ChatGPT project-source instructions.
- Phase 1 Odin CLI with `version` and deterministic 25-byte fixture presentation; no execution authority.
- Phase-aware documentation validation and explicit discovery of two Odin test packages and five named tests, with negative controls.
- Reviewed, pinned Odin source and exact Linux/macOS LLVM profiles, executable architecture checks and build provenance manifests.
- Linux x64 and macOS ARM64 GitHub Actions verification, retained evidence artifacts and protected main with three required checks.
- Project-scoped Lima profiles, including a reviewed x64 verification guest; production architecture remains unset.
- Proposed Phase 1 foundation, hosted-runner compatibility and entrypoint decisions, plus Phase 2 event-integrity design and a closure plan.

### Changed

- The three Phase 1 programs use owner-authorized E1 composition: explicitly scoped High procedures own effects, Mid remains transitively pure and Low cannot call upward or make policy decisions.
- Documentation distinguishes environment-supplied compiler paths from fixed version-query arguments, and validation rejection from interrupted-write preservation. Manifest publication does not establish atomic or crash-safe replacement.
- The engineering standard requires a concrete problem, supporting evidence, coverage gap, expected value and cost for owner review before adding a proposed test.

### Fixed

- CLI argument acquisition and command parsing were coupled; presentation decisions now precede output and process exit.
- Documentation reporting selected validation status; pure decisions now select the result before technical reporting and termination.
- Manifest orchestration mixed JSON parsing, hashing and inspection with decisions; narrow technical helpers and explicit subflows preserve architecture validation before linkage and complete validation before publication.

[0.1.0]: https://github.com/progentic/Warband/compare/v0.1.0...v0.0.3
[0.0.3]: https://github.com/progentic/Warband/compare/v0.0.2...v0.0.3
[0.0.2]: https://github.com/progentic/Warband/compare/v0.0.1...v0.0.2
[0.0.1]: https://github.com/progentic/Warband/compare/v0.0.0...v0.0.1
[0.0.0]: https://github.com/progentic/Warband/tree/v0.0.0
