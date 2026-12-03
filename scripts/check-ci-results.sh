#!/usr/bin/env bash
# SPDX-License-Identifier: MIT

set -euo pipefail

plan=${PLAN:-}
verify=${VERIFY:-}
transfer=${TRANSFER:-}

if [[ "$verify" != success ]]; then
    echo "ERROR: Verification result: $verify"
    exit 1
fi

case "$plan" in
    docs)
        if [[ "$transfer" != skipped ]]; then
            echo "ERROR: Docs plan transfer result: $transfer"
            exit 1
        fi
        ;;
    full)
        if [[ "$transfer" != success ]]; then
            echo "ERROR: Full plan transfer result: $transfer"
            exit 1
        fi
        ;;
    *)
        echo "ERROR: Invalid CI plan: $plan"
        exit 1
        ;;
esac

echo "PASS: Required CI acceptance ($plan)"
