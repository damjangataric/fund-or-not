#!/usr/bin/env bash
set -eu
mkdir -p skills
cp -R "$(dirname "$0")/../_shared/acme-brand" skills/acme-brand
