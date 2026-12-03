# DLP and Archive Research Portfolio Map (2026-12-02)

## Executive map

This portfolio separates mathematical cryptography research, general lossless compression, temporal/shared-model coding, model-specific compression, and secure transport. The repositories share evidence conventions, not interchangeable algorithms.

```text
                           synergy_system
                                 |
                   DLP / ARCHIVE PORTFOLIO
                                 |
          +----------------------+-----------------------+
          |                      |                       |
      DLP / ECC             LOSSLESS ARCHIVE         TRANSPORT
      dlp_solver            synegy_ai_compress      synergy_shttps
                                 |
                     +-----------+-----------+
                     |                       |
               TEMPORAL / QR            MODEL ARTIFACTS
             synergy_qr_compress       synergy_gguf_compress
```

## Repository ownership

| Repository | Owns | Evidence / current state in this audit |
|---|---|---|
| [dlp_solver](https://github.com/Shtenco/dlp_solver) | DLP/ECC experiments, CRT, toy-group transport, mathematical claim boundaries | PR #22; head `93438308`; run `46733802927`; 6/6 audit tests pass |
| [synegy_ai_compress](https://github.com/Shtenco/synegy_ai_compress) | General lossless archive codecs, routing, container contract, bounded decoder research | PR #16; head `de77403e`; run `46734052264`; manifest validator, JSON Schema, reference container; 29/29 tests and both benchmark scripts pass |
| [synergy_qr_compress](https://github.com/Shtenco/synergy_qr_compress) | QTC/QTD temporal/shared-model lossless coding and QR framing | PR #2; head `12e7239d`; run `46731478911`; CI passed on Python 3.10–3.13, 21 tests per version plus benchmark.py |
| [synergy_gguf_compress](https://github.com/Shtenco/synergy_gguf_compress) | Model-specific GGUF size/quality/runtime optimization | PR #8; documentation clarifies model compression versus bit-exact archiving; main remains specification/stub |
| [synergy_shttps](https://github.com/Shtenco/synergy_shttps) | Secure transport and authenticated framing | PR #3; compressed-payload boundary documented; main remains experimental/stub |

## Non-negotiable technical distinctions

1. **Reversible representation is not compression.** A bijection or alternate alphabet can preserve all bytes while leaving the information content unchanged or increasing the encoded size.
2. **Lossless archive claims require exact byte equality.** Verify independently with SHA-256 after decode.
3. **Shared-model coding must count the model.** Report payload-only, standalone total, and amortized total with corpus size and distribution/update assumptions.
4. **GGUF optimization may be lossy.** Quality/perplexity and runtime trade-offs cannot pass as bit-exact archive results unless the exact original byte stream is restored.
5. **Transport compression is not a codec implementation.** Compression occurs before encryption; transport framing authenticates metadata and enforces reconstruction limits.
6. **CRT does not discover residues.** It reconstructs an integer only after independently justified residues and range bounds are available.
7. **Toy-group scalar transport does not solve large-curve DLP.** Isomorphisms transfer known coordinates under a verified group map; they do not reveal unknown private scalars.

## Shared archive manifest v1

The canonical specification and implementation live in `synegy_ai_compress`:
- `schemas/archive-manifest-v1.schema.json`;
- `examples/archive-manifest-v1.json`;
- `src/synergy_archive_contract/validator.py`;
- `tests/test_archive_manifest.py`.

The manifest binds schema/codec versions, transform chain, original/payload/container sizes, SHA-256 values, model references, decoder limits, producer commit, and benchmark provenance.

It is currently a metadata validator, not an archive decoder or cross-repository runtime adapter.



## New cross-domain experiment: toy-curve cascade as archive transform

The toy-group transport coefficients from `dlp_solver` were reused in `synegy_ai_compress` as an optional modular symbol transform. All 65,536 16-bit symbols round-trip exactly, but the five-corpus direct-zlib ablation showed cascade+zlib payloads 5.95%–453.96% larger than direct zlib. The transform remains opt-in/research-only and is excluded from the default encoder. This is a reversible representation experiment, not a DLP solution.

Evidence: `synegy_ai_compress/benchmarks/results/curve_cascade_microbench_2026-12-02.json`, CI run `46733576556`.

## Required end-to-end integration gate

Before any repository is described as integrated:

1. Pin the exact producer and consumer commits.
2. Export a real archive through the producer's public API.
3. Validate the manifest with the canonical validator.
4. Resolve and hash-check all required shared models/dictionaries.
5. Decode under declared memory and output limits.
6. Compare restored bytes and independently compute SHA-256.
7. Test truncated, reordered, corrupted, unsupported-version, and oversized inputs.
8. Record full storage cost, encode/decode time, peak memory, and reproducible environment.
9. Preserve raw results and CI run URLs.

## Open blockers

- The general archive repository's `source_snapshot` gitlink has no URL in `.gitmodules`; CI test jobs pass, but checkout cleanup emits a warning. Its provenance must be recovered before submodule initialization can be claimed reproducible.
- The general archive validator is metadata-only; no common decoder API is yet available.
- The current `synergy_system` federation maturity gate still fails after removing stale hard-coded inventory counts: two repositories remain `ARCHITECTURAL_ONLY`, backlog names/counters do not match the interface registry, and security-blocker entries do not match `SECURITY_BLOCKED` interface statuses. These are pre-existing federation-registry consistency issues outside the DLP/archive codec implementation.
- QR temporal coding needs a stable external manifest adapter and full model-cost accounting at integration boundary.
- GGUF repository requires an executable core and quality/runtime evidence before it can be considered a candidate component.
- DLP research still has no proven large-to-small residue lift. No private-key recovery capability is established.

## Change policy

- Keep codec implementations in their owning repositories.
- Do not merge historical benchmarks with new measurements without a protocol reconciliation.
- Do not overwrite active research branches or PRs.
- Promote maturity only on observed tests and independently verifiable artifacts.
- Never place real wallet secrets or private keys in fixtures, commits, or CI logs.

## Status

This map is an audited portfolio specification. It records the branches and PRs created during the current pass. It does not assert that the repositories have been merged, deployed, or integrated at runtime.
