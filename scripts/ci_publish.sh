#!/usr/bin/env bash
# Publica relatório + previews na branch ci-artifacts (órfã, sobrescrita a cada execução).
set -e
SRC="$1"
T=$(mktemp -d)
cp -r "$SRC"/. "$T"/
cd "$T"
git init -q -b ci-artifacts
git config user.name "ci-bot"; git config user.email "ci@users.noreply.github.com"
git add -A; git commit -qm "relatório CI $GITHUB_SHA"
git push -f "https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" ci-artifacts
