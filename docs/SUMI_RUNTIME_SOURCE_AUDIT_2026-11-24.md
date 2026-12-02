# SUMI Runtime Source Audit — 2026-11-24

**Status:** SOURCE REVIEW — findings require owner review and remediation  
**Scope:** targeted source inspection of `synergy_ai_blockchain/node-runtime` and `synergy_meta_os/runtime/orchestrator.py`  
**Not performed:** local builds, test execution, Windows runtime validation, Linux sandbox validation, cryptographic audit.

## 1. Executive result

The current code is a useful control-plane and compatibility-runtime foundation, but it is not yet a safe cross-platform remote compute worker. The highest-risk issues are authority enforcement, process isolation, launch integrity, and the boundary between scheduling metadata and actual execution.

The review identified actionable source-level findings below. These are not claims that an attacker has exploited a deployed system; the reviewed Meta-OS file explicitly describes itself as a conventional-Linux development compatibility runtime.

## 2. Agent Fabric — `synergy_ai_blockchain/node-runtime`

### AF-01 — Duplicate agent registration mutates an existing identity (HIGH)

In the previous `SwarmScheduler::register` implementation, `BTreeMap::insert` replaced the existing value before returning whether the key was new. A caller could submit a second `AgentSpec` with the same ID and silently replace role, resource, tool, or local/remote attributes while the method returned `false`.

**Remediation prepared:** PR #32 changes registration to check for an existing ID before insertion and adds a regression test proving that a duplicate cannot replace the original record.

### AF-02 — Lease commitment did not bind the complete task policy (HIGH)

The V2 lease root committed to task ID, goal, agent ID, and epochs, but omitted `required_role`, `required_tools`, `cpu_millis`, `memory_mib`, and `allow_remote`. Two materially different execution policies could therefore produce the same commitment if the included fields matched.

**Remediation prepared:** PR #32 introduces the `SYNERGY/AGENT-LEASE/V3` domain and deterministically commits to all current execution-relevant `TaskSpec` fields plus worker identity and lease epochs. Required tools are a `BTreeSet`, so iteration order is deterministic. Regression tests cover policy-field changes.

**Compatibility remediation added to PR #32:** the public legacy root helpers retain their original V2 hash domain; newly issued leases explicitly carry `commitment_version=V3`; a missing version field on a deserialized legacy `TaskLease` defaults to V2; V2 roots can be checked for migration/audit, but execution admission rejects V2. New scheduler leases are always V3. Regression tests cover both legacy JSON defaulting and V3 serialization.

**Execution-admission hardening added to PR #32:** `validate_for_execution` now requires the expected worker identity and current epoch, rejects not-yet-valid and expired leases, and checks the V3 commitment. `SwarmScheduler::validate_active_lease` additionally requires the worker to remain registered and the exact lease object to equal the scheduler's current active lease; released/replaced leases therefore fail admission. `lease_until` now reclaims expired leases before placement so a missed periodic expiry sweep cannot leave workers blocked indefinitely. Tests cover wrong worker, early/expired epochs, changed lease fields, release/replay rejection and expired-lease reclamation.

**Remaining compatibility gate:** source inspection found the `TaskLease` producer in Agent Fabric and its stdio JSON serialization boundary; `AgentDelegation` carries an opaque lease root and the destination must consult the authoritative scheduler before execution. GitHub code search returned no indexed results, so this is not a complete repository-wide search of evidence archives, external consumers, or persisted deployments. Before merge, validate real historical serialized V2 records and all external consumers. The scheduler check is authoritative only within the lifetime and trust boundary of that scheduler instance; a distributed deployment still needs authenticated, durable lease-state replication or a signed scheduler authority protocol.

### AF-03 — stdio adapter narrows untrusted numeric inputs without range checks (MEDIUM)

In `agent-fabric-stdio.rs`, JSON unsigned integers are read as `u64` and cast to `u32` for CPU and memory. Values above `u32::MAX` truncate rather than being rejected. Missing or wrongly typed values also fall back to defaults. This weakens the boundary between an untrusted JSON-RPC request and scheduler policy.

**Remediation proposed in Agent Fabric PR #32:** strict numeric conversion/range checks, bounded identifiers and tool arrays, and JSON-RPC invalid-params errors. The stdio `task/lease` method now requires an explicit nonzero epoch rather than silently defaulting to epoch 1; a new `task/validate` method performs admission-only validation against the active in-process scheduler lease, expected worker ID and current epoch. The JSON-RPC envelope now rejects null IDs and unknown top-level fields, and each supported method has an explicit parameter allowlist; regression tests cover null IDs, extra envelope keys and unknown method parameters. This endpoint does not launch a process and does not provide durable/federated lease authority. These changes are unmerged and require executable CI validation. The portable CI workflow now includes a separate locked `node-runtime` workspace job (format, metadata, check, tests and Clippy); prior workflow runs failed before runner allocation, so the new gates still need a functioning runner. Do not silently coerce malformed resource declarations.

### AF-04 — JSONL request size is unbounded (MEDIUM)

The stdio loop reads each request as a complete line without a configured maximum length. A local client able to write to the process stdin can force excessive allocation before JSON parsing.

**Remediation proposed in Agent Fabric PR #32:** a bounded 64 KiB frame reader and a regression test for oversized input. The current behavior fails closed by returning an I/O error (terminating the stdio process); production supervision/restart policy remains to be specified. Malformed UTF-8/JSON and exact boundary behavior still require CI/runtime verification.

### AF-05 — Scheduler is not a remote execution protocol (ARCHITECTURAL GATE)

The inspected shared scheduler tracks CPU millis, memory MiB, tools, remote eligibility and leases. It does not itself establish authenticated remote execution, input/model delivery, sandbox launch, output return, independent verification, or durable receipt consumption. The current P7 evidence also explicitly lists remote execution over PQ-MESH and three-independent-device evidence as pending.

**Required gate:** keep the scheduler as control plane. Do not represent a lease as proof that work ran. The local scheduler now has a V3 active-lease admission check, but it is not a distributed authority protocol and does not persist/replicate state. A separate worker protocol must bind job, lease, worker identity, input/model hashes, runtime policy, output hash and independent verification.

## 3. Meta-OS — `runtime/orchestrator.py`

### MOS-01 — Runtime is not importable as a Windows-native backend (HIGH for cross-platform goal)

The module imports Python's `resource` at module import time and uses `preexec_fn` with POSIX resource limits. These are not a Windows Job Objects implementation; on Windows the import and launch path are not portable.

**Required remediation:** move OS-specific imports and launch behavior behind explicit platform adapters. Linux and Windows must implement the same bounded capability/resource contract with independent tests. Windows must use Job Objects and an appropriately restricted process identity; filesystem/network controls need separate enforcement.

### MOS-02 — Artifact hash verification is not bound to the executed command (HIGH)

`verify_service` verifies the declared `artifact` path and SHA-256, but activation launches the supplied `argv` list. Only arguments exactly equal to `$ARTIFACT` are substituted. The manifest can therefore name and hash one artifact while supplying a different executable/command in `argv[0]`.

**Remediation proposed in Meta-OS PR #31:** require `argv[0]` to be exactly the verified `$ARTIFACT`, validate argv shape/length/NULs and SHA-256 syntax, and add an executable-mismatch regression test. This narrows the manifest mismatch but does not eliminate filesystem TOCTOU between hashing and process launch; immutable artifact staging or descriptor-based execution remains necessary for a stronger guarantee. The PR is unmerged and untested.

### MOS-03 — Capability declarations are not enforced by the OS boundary (CRITICAL for untrusted workers)

The orchestrator places capability names in `SYNERGY_CAPABILITIES` for the child process. Environment variables are descriptive metadata, not an access-control mechanism. The inspected launch path does not create a per-service filesystem namespace, network policy, restricted token, seccomp profile, or equivalent OS-enforced capability boundary.

**Required remediation:** do not launch untrusted or volunteer compute workloads through this compatibility path. Implement enforceable per-task filesystem, network, process, device and secret isolation. A worker must never inherit host credentials, private keys, wallet files, or financial-service authority.

### MOS-04 — Attestation is represented as a manifest boolean (HIGH)

High-value roles require `attested` to be truthy, but the inspected code does not cryptographically verify a signature or bind the attestation to node identity, manifest bytes, generation and freshness. An untrusted manifest can set a boolean.

**Required remediation:** define a signed attestation envelope with a trusted key registry, algorithm/key identifiers, canonical manifest digest, node identity, generation/nonce and expiry. Reject missing, stale, revoked or mismatched attestations. Do not treat a boolean as proof.

### MOS-05 — Child stdout/stderr pipes are not drained (MEDIUM/HIGH availability)

Processes are started with `stdout=PIPE` and `stderr=PIPE`, but the orchestrator does not consume these streams. A child that writes enough output can fill a pipe and block indefinitely.

**Remediation proposed in Meta-OS PR #31:** switch child stdout/stderr to `DEVNULL` in the development compatibility runtime, avoiding unread-pipe deadlock, and add a >1 MiB output regression test. This intentionally discards logs; a production runtime still needs a bounded drain/log sink. The PR is unmerged and untested.

### MOS-06 — Failure cleanup is not synchronous or fully transactional (MEDIUM)

On partial activation failure, already launched processes receive `terminate()`, but the code does not wait for termination, escalate to kill after a deadline, or verify that every process exited. The previous active manifest is copied for rollback, but activation failure does not restore a complete previous process set.

**Partial remediation added in Meta-OS PR #31:** activation failure now signals each started service's dedicated POSIX process group, waits for the direct child, escalates to SIGKILL after a bounded grace period, and reaps the child. This also targets descendants that outlive the service leader. A failure-injection regression test covers partial launch failure; an additional Linux process-tree test starts a descendant and checks that group cleanup removes it. This narrows process leaks during partial launch failure, but is not a complete supervisor transaction. **Still required:** stage and validate all launch specifications, track activation generations, health-check before commit, preserve the old generation, and test child crash, timeout, hung shutdown and rollback.

### MOS-07 — Resource limits are incomplete for compute workers (HIGH)

The current limits cover address-space memory, CPU seconds and open files. They do not bound process count, disk use, I/O, network bandwidth, GPU/VRAM, accelerator access or wall-clock deadline. The current limits also do not provide a portable CPU quota model.

**Required remediation:** define a versioned resource profile with hard/soft limits and explicit unsupported-feature behavior. Reject a job if its required isolation or resource control is unavailable; never silently downgrade to weaker controls.

## 4. Required implementation sequence

1. Land and validate the narrow Agent Fabric identity/commitment fix only after V2/V3 call-site compatibility review.
2. Harden stdio request parsing and numeric validation.
3. Specify a canonical signed compute-job and resource-profile contract in `synergy_system`.
4. Refactor Meta-OS into portable policy plus Linux and Windows process adapters.
5. Close executable-to-digest binding, cryptographic attestation, OS-enforced capabilities and bounded output handling before running untrusted workers.
6. Implement CPU-only remote execution across two independent hosts, then three independent devices, with failure injection and independent verification.
7. Add GPU discovery/execution only after CPU worker isolation and end-to-end evidence pass.

## 5. Evidence status

- Agent Fabric source was fetched from GitHub `main`; PR #32 contains proposed registration, lease-commitment and stdio-boundary hardening on a separate branch.
- Meta-OS source and its current test file were inspected from GitHub `main`; PR #31 contains proposed executable binding, strict manifest/limit validation and output-pipe hardening on a separate branch.
- The P7 status file records prior test results but also records remote execution, production sandboxing and independent-device deployment as pending.
- Agent Fabric PR #32 now includes explicit V2/V3 serialization compatibility; V3-only admission bound to expected worker identity and current epoch; exact active-lease comparison against the in-process scheduler; rejection after release/replacement; and reclamation of expired leases before new placement. Regression tests cover these cases. This is an in-process scheduler authority check, not durable/federated lease consensus. The stdio adapter additionally exposes `task/validate` and rejects lease requests that omit the current epoch; both behaviors have regression tests.
- Agent Fabric PR #32 additionally rejects null JSON-RPC request IDs, unknown envelope fields and method parameters outside explicit allowlists; protocol/trust-boundary documentation is in `node-runtime/docs/AGENT_FABRIC_STDIO_PROTOCOL.md`.
- Agent Fabric PR #32 adds a dedicated locked CI job for the `node-runtime` workspace (metadata, rustfmt, check, tests, Clippy) on Rust 1.85.0. This closes a CI coverage gap: the previous portable job ran Cargo commands from the repository root and did not build the separate `node-runtime` workspace.
- Latest observed Actions runs for head `f19dac2d98d2681c4f3b6e3850aea3d5af2287d7` (#1895 / 45434815731 and #47 / 45434815517) failed before runner allocation. Both `rust-portable` and the new `agent-fabric-runtime` job report `runner_id=0` and `steps=[]`; no Cargo command ran. Earlier pre-step failures were reproduced on multiple commits.
- Meta-OS PR #31 now includes POSIX process-group termination for activation cleanup, escalation to SIGKILL, direct-child reaping, a partial-activation failure-injection test and a Linux process-descendant cleanup test. The latest branch head is `98c166f4bd8f6e54ef8b3ce1d969ae64437f9b6a`; no associated workflow runs were returned and the Python tests have not been executed in this environment.
- The new stdio regression tests explicitly cover legacy JSON without `commitment_version` defaulting to V2 and scheduler-issued JSON declaring V3. The new Meta-OS failure-injection test is committed but not executed. No Rust tests, Python tests, clippy, Windows build, Linux sandbox test, or cross-host execution were run in this review.
- No merge was performed.


## 6. Follow-up evidence update — 2026-11-25

- Agent Fabric PR #32 latest head: `f53cfd75a724254181025eb285027fe131ddf267`; latest Portable Rust workflow run #45478667661 failed with empty step arrays for both jobs, so no source-level CI result is available.
- Meta-OS PR #31 latest head: `5d1949407c00396866c7e4c63eaafabf744ff936`; process-tree cleanup, duplicate JSON object-key rejection at all nesting levels, duplicate service-name rejection, and corresponding regression tests are proposed but unexecuted.
- Both PRs remain Draft and unmerged. Their code is not production-ready and has not passed executable validation in this work session.

- Meta-OS manifest parsing now rejects duplicate object keys (including nested objects) rather than accepting last-key-wins ambiguity, and rejects duplicate service names before activation.

- The Linux process-tree regression test was made resilient to the `/proc/<pid>/stat` entry disappearing between the existence check and read; latest Meta-OS head is `5d1949407c00396866c7e4c63eaafabf744ff936`.


## 7. Compute lease federation bridge

A separate design note, `docs/SUMI_COMPUTE_LEASE_FEDERATION_BRIDGE_2026-11-25.md`, maps the existing Agent Fabric `TaskSpec`/`TaskLease` to the existing `InferenceJob`/`InferenceStageAssignment`/`InferenceStageReceipt` without duplicating domain types. It documents the incompatibility between logical scheduler epochs and inference expiry timestamps, the missing binding of model/input/resource/stage commitments into the current V3 task lease, the need for authenticated worker identity and durable lease authority, and the required receipt/replay/verification lifecycle. This is DESIGN ONLY; it is intentionally not registered as an implemented contract or runtime edge.

- Agent Fabric `TaskLease` deserialization now rejects unknown object fields, with regression coverage; legacy records may still omit `commitment_version` and default to V2 for audit/migration only. Latest Agent Fabric head: `12a962a8293e6f12211dd48de926b085a4f0739b`.

- Latest Agent Fabric head `12a962a8293e6f12211dd48de926b085a4f0739b` was rechecked: workflow runs #45479580186 and #45479580290 failed before any job step; `rust-core`, `solidity-core`, `rust-portable`, and `agent-fabric-runtime` all returned empty step arrays. No source-level test or build result is available.

- Agent Fabric stdio parser follow-up: recursive Serde decoding now rejects duplicate JSON keys at all nesting levels and trailing JSON values; duplicate tool declarations are rejected rather than normalized. Regression tests and protocol documentation added. Latest Agent Fabric head: `b78880255da7aec84d60aca538f95fe498153d80`. Rust toolchain unavailable in the editing environment; changes remain uncompiled and untested.


## 8. Follow-up hardening — 2026-11-25

- Agent Fabric stdio previously returned `409` for "no eligible idle agent". That is HTTP-like and outside JSON-RPC's server-error range. PR #32 now returns `-32009`, adds a regression test, and documents the error-code mapping.
- Meta-OS manifest parsing now rejects Python's non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`) at any nesting depth, including ignored metadata. A regression test covers nested `NaN`.
- Latest inspected source heads: Agent Fabric `c9060aecae637f113613aec0f1bb133ac75b8909` at the time of source review; Meta-OS `828538053bbcfe7d5355605901cedf025fdec20d`.
- CI on Agent Fabric head `c9060aecae637f113613aec0f1bb133ac75b8909`: runs #45500139984 and #45500140111 failed before any steps. All four jobs (`rust-core`, `solidity-core`, `agent-fabric-runtime`, `rust-portable`) returned empty step arrays. No source-level validation result is available.
- No Meta-OS workflow run was returned for its latest head. Python tests remain unexecuted.
- The above changes are proposed on Draft PRs; none is merged or production-validated.

- Meta-OS PR #31 follow-up: service process-group/session creation now uses `Popen(start_new_session=True)` rather than calling `setsid()` inside `preexec_fn`; the rlimit pre-exec hook remains and still requires replacement by a dedicated launcher for thread-safe production supervision. Latest Meta-OS head: `ae8d2238cf358e4336669945824fcf7b1265f150`; no workflow run returned.

- Agent Fabric latest-head CI recheck (`c5eafdb61d6868ed35e7a10348422e881504b8d2`): runs #45500218712 and #45500218478 failed with all four jobs returning empty step arrays. No Rust, Solidity, formatting, test or Clippy command executed. Workflow job logs were unavailable from the artifact endpoint; no source-level diagnosis is inferred.

- PR #32 latest head was re-fetched as `c5eafdb61d6868ed35e7a10348422e881504b8d2`. Runs #45500218712 and #45500218478 failed before steps; `rust-portable`, `agent-fabric-runtime`, `rust-core`, and `solidity-core` all returned empty step arrays. No build/test/Clippy result is available for the actual current PR head.

- Agent Fabric retry result: GitHub accepted reruns of #45500218712 and #45500218478, but a subsequent workflow attempt on latest PR head `f53cfd75a724254181025eb285027fe131ddf267` again failed before any steps (#45500489321, #45500489432). All four jobs returned empty step arrays. This remains infrastructure/runner failure evidence, not a code-level test result.


## 9. Scheduler logical-clock monotonicity — 2026-11-25

Source review found that lease issuance, expiry maintenance and admission accepted caller-supplied epochs without retaining a monotonic floor. A stale caller could move the in-process scheduler backwards after expiry maintenance. Agent Fabric PR #32 now stores the highest accepted epoch, rejects backwards lease issuance/expiry requests, and rejects stale admission epochs. The floor advances on successful admission only; invalid worker/lease probes do not mutate scheduler time. Regression tests cover epoch rollback and invalid-probe clock poisoning. The epoch remains caller-supplied: production federation still requires an authenticated monotonic epoch authority shared across nodes.
Latest Agent Fabric source commit: `b33c6362d8d40a502e140dbd607b5636c53e6938`.

- Latest Agent Fabric epoch-hardening head `b33c6362d8d40a502e140dbd607b5636c53e6938`: runs #45500564475 and #45500564470 failed before steps; `rust-portable`, `agent-fabric-runtime`, `solidity-core`, and `rust-core` returned empty step arrays. No Rust command executed and no test pass is claimed.

- Agent Fabric scheduler epoch hardening follow-up: `SwarmScheduler` now enforces a monotonic logical-epoch floor; backwards lease issuance/expiry operations are rejected, and only successful lease admission advances the floor. Regression tests cover rollback and invalid-probe clock poisoning. Latest PR head: `b33c6362d8d40a502e140dbd607b5636c53e6938`.

- CI for Agent Fabric head `b33c6362d8d40a502e140dbd607b5636c53e6938`: runs #45500564475 and #45500564470 failed before any job steps; `rust-portable`, `agent-fabric-runtime`, `rust-core`, and `solidity-core` all returned empty step arrays. No source-level validation result.

- Meta-OS PR #31 actual current head rechecked: `ae8d2238cf358e4336669945824fcf7b1265f150`. The current `runtime/orchestrator.py` contains `parse_constant` rejection for NaN/Infinity and the test file contains the nested-NaN regression. No workflow run is associated with this head; Python tests remain unexecuted.

- Meta-OS manifest canonicalization follow-up: duplicate capability entries are now rejected rather than silently deduplicated; a regression test was added. Latest Meta-OS PR #31 head: `bb7acd529bdea1665b88b2b6171e55a080d6f9d6`. No Python test execution is available yet.

- Second retry on current Agent Fabric head `b33c6362d8d40a502e140dbd607b5636c53e6938` was accepted for Portable Rust gates (#45500564475) and PQ-EVM consensus core (#45500564470); both are queued at this audit update. Results pending.

- Second retry outcome on Agent Fabric head `b33c6362d8d40a502e140dbd607b5636c53e6938`: runs #45500564475 and #45500564470 again failed before steps; all four retried jobs returned empty step arrays. Repeated runner allocation failure means source validation remains blocked; no code-level failure or pass can be inferred.

- Agent Fabric root Rust CI reproducibility improvement: added `--locked` to `cargo check`, default `cargo test`, `cargo clippy`, and `reference-pq` feature tests. Verified both root and `node-runtime` Cargo.lock files are present. Latest PR #32 head: `4e3b3244bce80b2ba4cc5d30939d0c6df3c3b942`; no workflow run returned for this exact head at inspection.

- Agent Fabric parser regression suite additionally verifies escaped duplicate keys (`id` and `\\u0069d`) collide after JSON string decoding. Latest PR #32 head: `b78880255da7aec84d60aca538f95fe498153d80`.

- Latest Agent Fabric head `b78880255da7aec84d60aca538f95fe498153d80` CI: Portable Rust gates #45501205342 and PQ-EVM consensus core #45501205672 again failed before any job steps; all four jobs returned empty step arrays. Repeated runner/infrastructure failure continues to block source validation.


## 10. Lease re-issuance replay protection — 2026-11-27

Source review found a deterministic replay edge case in Agent Fabric V3: after an active lease was released, issuing the same task to the same worker with the same issue/expiry epochs recreated the same lease root. Exact active-map equality alone therefore did not distinguish the revoked lease from its replacement.

Agent Fabric PR #32 now adds TaskLease.lease_generation and a scheduler-local monotonic issuance counter. The generation is included in the V3 lease commitment; every successful issuance receives a new value, including same-task/same-worker/same-epoch re-issuance after release. V3 execution admission rejects generation zero. Legacy serialized records default the field to zero and remain V2 migration/audit-only. The public V3 helper without a generation remains available as a generation-zero commitment helper; scheduler-issued leases use the generation-aware helper.

A regression test covers release followed by same-epoch re-issuance, verifies distinct roots/generations, rejects the old lease, and admits only the new active lease. Protocol documentation now states the limit: the counter is process-local and volatile. It prevents this replay within one scheduler lifetime, but does not provide restart-safe or distributed uniqueness. Production federation still needs durable active-lease state and a consensus-backed generation or unique lease nonce.

Latest Agent Fabric branch head after the lease-generation changes: `9b92595be8d47f9c41fd1999109f8b101325ca96`. Latest Actions runs #45972112498 (Portable Rust gates) and #45972112481 (PQ-EVM consensus core) both failed before executing job steps; jobs `agent-fabric-runtime`, `rust-portable`, `rust-core`, and `solidity-core` expose empty/null step lists. No Rust compilation, formatting, test, Clippy or Solidity command ran. This is runner/infrastructure failure evidence, not a source-level result; no validation pass is claimed.


## 11. Cross-repository follow-up — 2026-11-27

- Agent Fabric PR #32 added a scheduler-local lease issuance generation to V3 commitments after source review exposed same-epoch release/re-issue replay. Latest inspected head: `ab68e2a8922355c7c3ef98b224ff025890acee2c`. The generation is process-local; durable/restart-safe uniqueness remains a federation blocker. Latest observed runs #45972112498 and #45972112481 failed before steps on the earlier generation commit `9b92595be8d47f9c41fd1999109f8b101325ca96`; no Rust/Solidity commands executed. The later commits have no associated run returned yet.
- Agent Fabric tests now also assert that generation-zero V3 commitments can be audited but cannot authorize execution, and that legacy TaskLease JSON defaults the new field to zero. These additions are uncompiled/unexecuted.
- Meta-OS PR #31 now bounds JSON integer tokens (20 digits) and float tokens (64 characters), rejects overflow-to-infinity such as `1e9999`, and converts excessive nesting recursion into a controlled manifest error. Regression tests cover those cases. Latest inspected head: `47680eff70766d0956c395650f20e5ebfd9e59a4`. Python tests remain unexecuted.
- No PR was merged. All three workstreams remain Draft and unvalidated by executable CI at this checkpoint.


## 12. Meta-OS parser correction and CI gate — 2026-12-02

A follow-up source audit of Meta-OS PR #31 found that the earlier numeric-parser patch had inserted literal `\\n` text between the `json.loads` keyword arguments. This made `runtime/orchestrator.py` syntactically invalid despite the intended parser logic. Corrected the source in commit `7a065ba20a9808e93e4d37f824442b5f2c2eabac`; subsequent GitHub source retrieval confirms the parser arguments are separated by actual line breaks. This is a concrete source-review escape that was not caught by the previous checkpoint.

Added `.github/workflows/metaos-python-tests.yml` on the PR branch, with Python 3.12, `compileall -q runtime tests`, and `pytest -q`. Latest branch head: `5d49455707823c8ad51c543ee7c7f08bfa8970b3`. No workflow run is available for this head at inspection time, so compilation and tests remain unverified. The PR remains Draft. This incident elevates executable CI validation from a release recommendation to a mandatory merge gate.


## 13. Agent Fabric epoch-poisoning correction — 2026-12-02

Source review found that `SwarmScheduler::lease_until()` invoked `expire_leases(epoch)` before checking whether the requested task had an eligible worker. Since the stdio method accepts an epoch from its caller, a rejected request with a far-future epoch could advance `last_epoch` and expire unrelated leases before returning failure.

PR #32 now stages admission without mutation: it checks the task and current floor, rejects an already-active task, selects a worker while treating only leases expired at the proposed epoch as reclaimable, and obtains the next generation before committing lease pruning, insertion, epoch floor and generation. Failed admission does not mutate scheduler state. Regression test `rejected_future_epoch_request_does_not_poison_scheduler_clock` submits an impossible task at epoch 1,000,000 and then verifies a valid task at epoch 7 is still admitted with generation 1.

The fix does not create a trusted clock. `task/lease` and `leases/expire` still accept caller-supplied epochs; those methods must be restricted to a trusted local control plane and ultimately replaced/bound to a consensus-backed monotonic epoch authority. Stdio remains explicitly non-network-facing and must not be exposed to untrusted clients. Latest Agent Fabric branch head: `5038660748c34bb437bde952e063500a22131a11`. No Actions run is available for this head; Rust build/test/Clippy remain unverified.


## 12. Executable CI evidence and follow-up — 2026-12-02

### Meta-OS PR #31
Workflow #46913600223 executed on Python 3.12. `python -m compileall -q runtime tests` passed. Pytest reported 30 passed and 1 failed. The failed test was incorrectly constructed: it omitted required manifest fields, so the loader rejected it before parsing the deeply nested metadata. The test now uses the valid `manifest_for(root)` fixture and replaces optional metadata with 1,200 nested arrays, so it reaches the intended JSON recursion boundary. This correction has not yet been rerun; do not report the suite as passing.

### Agent Fabric PR #32
Workflow #46913882591 executed the portable Rust gates. Root `cargo check --locked --all-targets` passed. Root default tests passed (observed suite: 343 tests). Root `reference-pq` tests passed (observed suites: 363 core, 1 adversarial, 5 ACVP; all passed). The root formatting gate failed on five files: `federation_transport_consumer.rs`, `federation_trust_fixture.rs`, `agent_mesh.rs`, `federation_contracts.rs`, and `lib_v2.rs`. Root Clippy failed on `clippy::too_many_arguments` in the existing compatibility constructor `trust_commitment_payload`; a narrowly scoped documented allow was added afterward, not yet validated.

The separate `agent-fabric-runtime` job passed `cargo metadata --locked` but failed `cargo fmt --all -- --check` on `agent-fabric/src/lib.rs`, `synergy-node/src/bin/agent-fabric-stdio.rs`, and `synergy-node/src/main.rs`; compile, tests, and Clippy were skipped. A one-time workflow was added to apply pinned Rust 1.85 formatting to both the root and node-runtime workspaces and push only formatting changes to the Draft branch. Its run and commit have not yet been verified.

The Solidity core job in #46913882580 passed static M2 policy verification and strict PQ-EVM compilation. The Rust core job passed check and default tests, then Clippy stopped the gate; later reference-PQ tests nevertheless passed because the workflow continues through all gates.

### Evidence interpretation
The current blocker is no longer an unavailable runner. CI has started executing. The main Rust code compiles and its observed default/PQ test suites pass, but lint and formatting gates remain. The Agent Fabric runtime crate still lacks a compile/test result because formatting short-circuited its job. Meta-OS Python syntax compilation passes; its single failing test is being corrected. None of this constitutes an end-to-end distributed worker execution test. All PRs remain Draft; no merge or production readiness claim is justified.


### Post-CI test fixture correction — 2026-12-02
Meta-OS's deep-nesting regression was corrected to use the complete `manifest_for(root)` fixture, inject 1,200 nested arrays into the optional metadata field, and assert that the JSON marker is replaced exactly once. Latest test source commit: `bd380c748a65ac623f15ec79fc66d4fc53ab6572`. This fixes the fixture's early rejection at required-field validation; a fresh CI result is still required to confirm the intended `RecursionError` handling path.

The Rust `trust_commitment_payload` Clippy finding was addressed with a narrow, documented `#[allow(clippy::too_many_arguments)]` on the existing compatibility constructor to avoid changing its public call signature. The one-time rustfmt workflow was adjusted to run from the PR event and format both workspaces, committing only formatting-only changes. Neither follow-up has yet been validated by a fresh CI run.
