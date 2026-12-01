# DLP and Archiving Research Portfolio Map (2026-12-02)

## Purpose and scope

This document maps the repositories relevant to discrete-logarithm research, reversible encodings, lossless compression, model compression, and transport. It is an architectural navigation aid. It does not assert runtime dependencies merely because repositories are related.

## Repository authority map

| Repository | Canonical responsibility | Evidence/status boundary |
|---|---|---|
| `dlp_solver` | DLP/ECC mathematics, finite-group experiments, CRT, BIP39/BIP32 audit, reproducible synthetic fixtures | A toy-group or known-scalar result is not recovery of an unknown large-curve scalar |
| `synegy_ai_compress` | General-purpose lossless archive research, codec routing, container/manifest, bounded decoding, corpus benchmarks | Must prove byte-exact round-trip and count all metadata/model costs |
| `synergy_qr_compress` | Temporal/shared-model coding and QR-oriented payload transport | Shared model, temporal index, framing and recovery costs must be counted |
| `synergy_gguf_compress` | GGUF/LLM model artifact optimization | Model-quality/quantization results are not automatically byte-exact general archiving |
| `synergy_shttps` | Experimental secure transport/framing boundary | Current repository remains experimental; compression metadata is not a security protocol |
| `synergy_shhts` | Experimental security/transport placeholder | No stronger implementation claim without executable evidence |
| `synergy_binary_quantum_theory` | Separate theoretical physics research | Not a DLP solver or codec dependency; only reusable mathematics may be proposed after independent review |

## Data and trust flow

```text
source bytes
  -> synegy_ai_compress (lossless archive/container)
       -> optional synergy_qr_compress temporal payload adapter
  -> synergy_shttps (authenticated transport boundary; experimental)
  -> receiver bounded decoder
  -> byte-exact comparison + independent SHA-256

dlp_solver
  -> synthetic mathematical fixtures / proof notes
  -> no secret keys or wallet recovery claims

synergy_gguf_compress
  -> separately labelled model-artifact optimization
  -> not silently inserted into the lossless archive path
```

Arrows describe proposed responsibilities, not confirmed runtime calls. Runtime integration requires pinned commits, explicit interfaces, and clean-checkout tests.

## Mathematical claim taxonomy

All DLP reports must identify one of:
1. known-scalar transport / coordinate conversion;
2. synthetic CRT reconstruction from independently known residues;
3. bounded toy-group DLP;
4. partial-information or side-channel model with explicit assumptions;
5. unknown-scalar DLP on a declared group.

A reversible encoding of a public point does not invert the discrete logarithm. CRT only reconstructs a scalar after valid residues are obtained and the modulus product covers the target range. BIP39/BIP32 are derivation/encoding standards, not generic compression or public-key inversion.

## Archive claim taxonomy

Every archive result must identify:
- exact byte-preserving lossless mode;
- semantically equivalent but non-byte-identical transformation;
- lossy model compression;
- specification/stub only.

Report payload-only and full-container size. Include dictionaries, models, indexes, framing, manifests, and integrity data. Use raw storage as a candidate for incompressible inputs.

## Current integration work (PRs; all draft until reviewed)

- `dlp_solver`: [PR #22](https://github.com/Shtenco/dlp_solver/pull/22) — DLP and reversible-encoding evidence boundaries.
- `synegy_ai_compress`: [PR #16](https://github.com/Shtenco/synegy_ai_compress/pull/16) — manifest schema and executable validator tests.
- `synergy_qr_compress`: [PR #2](https://github.com/Shtenco/synergy_qr_compress/pull/2) — temporal model/index accounting and adapter contract.
- `synergy_gguf_compress`: [PR #8](https://github.com/Shtenco/synergy_gguf_compress/pull/8) — separate model optimization from lossless archive claims.
- `synergy_shttps`: [PR #3](https://github.com/Shtenco/synergy_shttps/pull/3) — compressed payload versus secure transport boundary.

## Verified CI at the time of this map

- `dlp_solver` PR #22 head `e13b166e6b8b82b5d259187e3cbfbd7de934ad62`: scalar audit workflow passed (6 tests).
- `synegy_ai_compress` PR #16 head `58d5f26f60f48f2683acb6b04628dc15d3a1cf66`: manifest contract workflow passed (11 tests).
- `synergy_qr_compress` PR #2 head `12e7239d9deeb4385e6519403e7b4bf3873a14d3`: CI passed on Python 3.10, 3.11, 3.12, 3.13; pytest and benchmark steps succeeded.
- `synergy_gguf_compress` and `synergy_shttps`: documentation PRs have no workflow run on their current heads; do not label them CI-verified.

## Next engineering gates

1. Stabilize manifest schema and bind it to a real archive container.
2. Implement full-cost archive benchmark and byte-exact round-trip runner.
3. Add SGH1 bounded-decoder integration without weakening limits.
4. Implement one QR temporal adapter with shared-model hash and amortization tests.
5. Add transport envelope integration only after secure framing/authentication is executable and reviewed.
6. Reproduce historical DLP/CRT experiments from complete fixtures; preserve toy/synthetic scope.
7. Do not merge drafts or claim production integration until all relevant gates pass.

## Status

This is a portfolio map and evidence snapshot, not a production architecture certification. The five linked PRs are open drafts; no cross-repository runtime federation is claimed.
