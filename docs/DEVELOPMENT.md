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
python3 scripts/check-package.py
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

The required `isolated` check must pass for both full and
documentation-only pull requests and main pushes.

### Classification fallback

When the change range cannot be resolved or classified,
CI defaults to full verification.

This includes missing previous commits, invalid commit
references and empty change ranges.

Release workflows always perform full uncached verification,
independent of the documentation-only classification.
