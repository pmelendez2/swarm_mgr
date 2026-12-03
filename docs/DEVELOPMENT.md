<!-- SPDX-License-Identifier: MIT -->

# Development and verification

**Purpose:** Describe the development, test and publication workflow.

**Intended audience:** Contributors and maintainers.


## Build and test

Use Rust 1.97.1, Cargo, Python 3.11 or later, Bash, shellcheck, cargo-audit,
Gitleaks and Docker for CI tooling. Install the native linker and the cross
linker for the other Linux target. Add both Rust GNU/Linux targets.

```bash
rustup target add x86_64-unknown-linux-gnu aarch64-unknown-linux-gnu
python3 scripts/generate-third-party-notices.py
bash scripts/verify.sh
bash scripts/build.sh all
bash scripts/package-release.sh
bash scripts/check-release-artifacts.sh
bash tests/test_install_lifecycle.sh
```

## Documentation verification

Static tests check Markdown sections, links and anchors, CLI options, package
naming, embedded TOML and current version references. Executable tests use
synthetic configurations and simulated external programs, never production
stacks. CI runs static checks for documentation-only changes and full checks
for application or infrastructure changes on pull requests and main pushes.
Release runs always perform full clean verification.

## Version management

Maintain `release/VERSION`, Cargo package and lock versions together. Create
matching release notes before synchronizing tagged Markdown references.

```bash
python3 scripts/manage_doc_versions.py --sync
python3 scripts/manage_doc_versions.py --check
python3 scripts/check-release-notes.py
```

## Repository governance and publication

Use signed commits on feature or fix branches and pull requests to protected
main. Require the `isolated` check and conventional merge commits. Enable
repository-managed hooks using `git config core.hooksPath .githooks`.
The pre-push checks require a clean tree, privacy and secret scans, security
verification and explicit PUBLISH confirmation. Review the dependency license
inventory; generated notices do not replace a license review. Create signed
release tags only after final main CI, and independently verify draft assets
before publication.

## CI cache policy

Full CI runs use a shared Cargo dependency and compilation cache
for AMD64 and ARM64 builds.

- Successful main branch builds populate the shared cache.
- Pull requests may restore the cache but do not update it.
- Documentation-only pull requests and main pushes skip build environment
  setup, application compilation and release packaging.
- Main pushes compare the previous and new commit directly. Pull requests
  compare the merge base with the PR head. Missing, invalid or non-ancestor
  push ranges default to full CI; empty changes also default to full CI.
- Release workflows disable compilation caching to verify clean
  builds independently of previous CI results.

The required `isolated` acceptance gate must pass for both full
and documentation-only pull requests and main pushes. It evaluates
the selected verification plan and upstream job results.

### Classification fallback

When the change range cannot be resolved or classified,
CI defaults to full verification.

This includes missing previous commits, invalid commit
references and empty change ranges.

Release workflows always perform full uncached verification,
independent of the documentation-only classification. Downloaded
release packages are independently verified before draft creation.

## Artifact-aware CI

The CI workflow separates application verification, artifact transfer
and required acceptance while preserving change-aware execution.

### CI jobs

| Job | Documentation-only plan | Full plan |
| --- | --- | --- |
| `verify` | Publication and static checks | Complete verification |
| `artifact-transfer` | Skipped | Download and verify packages |
| `isolated` | Required acceptance gate | Required acceptance gate |

The `verify` job classifies changes and executes the applicable checks.
Full verification includes application behavior, security, both
architectures, release packages and isolated installation testing.

Full verification uploads both release archives and their SHA-256
checksum files. The independent `artifact-transfer` job downloads and
verifies the four expected files.

The `isolated` job remains the required branch protection check and
evaluates upstream results even when verification fails or is skipped.

### Required CI acceptance

| Plan | Verification | Artifact transfer | Acceptance |
| --- | --- | --- | --- |
| Documentation | Success | Skipped | Pass |
| Full | Success | Success | Pass |
| All other combinations | Any | Any | Fail |

Missing or invalid plans, failed verification and unexpected transfer
results prevent successful required CI acceptance.

The acceptance script consumes the PLAN, VERIFY and TRANSFER environment
variables. For example, simulate successful documentation-only acceptance:

    PLAN=docs VERIFY=success TRANSFER=skipped \
        bash scripts/check-ci-results.sh

Simulate successful full acceptance:

    PLAN=full VERIFY=success TRANSFER=success \
        bash scripts/check-ci-results.sh

These commands exercise the acceptance logic only. They do not execute
application builds or independently verify the actual CI results.

Regression tests exercise 100 plan and job-result combinations,
including failed, cancelled, skipped, missing and invalid values.

### Release artifact verification

After creating the release packages, execute:

    bash scripts/check-release-artifacts.sh

The verifier requires exactly four files: AMD64 and ARM64 release
archives and their corresponding SHA-256 checksum files.

It rejects missing or unexpected files, directories and symbolic links.
It also validates archive contents, binary architecture and checksums.

Keep downloaded releases and historical verification files outside
the package output directory, `dist/`.

Automated regression tests cover valid artifacts, corrupted archives,
corrupted checksums, incorrect architecture, missing required contents
and unexpected artifacts.

### Verification scope

Successful documentation-only acceptance confirms publication,
security and static documentation checks. It does not indicate that
application binaries were rebuilt.

Documentation-only CI skips build environment setup, shell lint,
application verification, architecture builds, packaging, installation
lifecycle testing, artifact upload and independent artifact transfer.

Full CI verifies packages before upload and after independent download.
CI artifact transfer does not create or publish GitHub releases.

Release workflows always use clean, uncached compilation environments
and verify downloaded artifacts before creating a draft release.
Native ARM64 runtime acceptance remains separate from cross-build
verification.

### Pre-upgrade CI performance

The following measurements were recorded during Rust dependency
maintenance acceptance on December 3, 2026, before introducing the
separate verification, artifact transfer and required acceptance jobs.

| Component | Full PR | Full main |
| --- | ---: | ---: |
| Environment setup | 30 seconds | 46 seconds |
| Application verification | 15 seconds | 9 seconds |
| Architecture builds | 33 seconds | 28 seconds |
| Complete verification job | 95 seconds | 100 seconds |

Both executions restored the Cargo cache successfully.

These are observed execution durations, not controlled benchmarks.
Runner provisioning, package installation and cache availability
affect performance.

Verification references:

- [Full PR CI](https://github.com/pmelendez2/swarm_mgr/actions/runs/47178476389)
- [Full main CI](https://github.com/pmelendez2/swarm_mgr/actions/runs/47179193457)
- [Rust maintenance PR](https://github.com/pmelendez2/swarm_mgr/pull/23)

### Artifact-aware CI performance

The following measurements were recorded during GitHub Actions
maintenance acceptance on December 3, 2026.

| Component | Full PR | Full main |
| --- | ---: | ---: |
| Environment setup | 66 seconds | 52 seconds |
| Application verification | 7 seconds | 6 seconds |
| Architecture builds | 18 seconds | 18 seconds |
| Artifact upload | 2 seconds | 1 second |
| Complete verification job | 116 seconds | 94 seconds |
| Artifact transfer job | 18 seconds | 7 seconds |
| Required acceptance gate | 4 seconds | 5 seconds |
| Combined job duration | 138 seconds | 106 seconds |

Both executions restored the Cargo cache successfully.

The preceding single-job main verification completed in
100 seconds. Artifact-aware main verification completed
in a combined 106 seconds while adding independent package
transfer and required acceptance jobs.

These are observed execution durations, not controlled benchmarks.
Runner provisioning, package installation and cache availability
affect performance. Combined job duration excludes scheduling
delays between jobs.

Both executions verified release packages before upload and
after independent download. The uploaded artifact digest,
GitHub artifact metadata and downloaded artifact digest matched
within each execution. Both package checksums also matched.

A non-blocking Node.js Buffer() deprecation warning was observed
during artifact download. All integrity checks passed.

Verification references:

- [Full PR CI](https://github.com/pmelendez2/swarm_mgr/actions/runs/47181632873)
- [Full main CI](https://github.com/pmelendez2/swarm_mgr/actions/runs/47182592873)
- [Maintenance PR](https://github.com/pmelendez2/swarm_mgr/pull/24)

## Third-party notices

Regenerate notices whenever Cargo.lock changes, including dependency
updates:

    python3 scripts/generate-third-party-notices.py
    python3 scripts/generate-third-party-notices.py --check

Review the generated notices and run complete application verification
before committing dependency changes:

    bash scripts/verify.sh

Automated notices and checks do not replace license review.
