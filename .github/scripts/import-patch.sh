#!/usr/bin/env bash
# Run only from the reviewed workflow on main. Applies data, not candidate code.
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
: "${BASE_SHA:?Expected full main SHA required}"
: "${PATCH_COMMIT:?Expected full intake SHA required}"
: "${DRY_RUN:?true or false required}"
[[ "$BASE_SHA" =~ ^[0-9a-f]{40}$ && "$PATCH_COMMIT" =~ ^[0-9a-f]{40}$ ]] || die "Use full lowercase commit SHAs."
[[ "$DRY_RUN" == true || "$DRY_RUN" == false ]] || die "Invalid dry-run setting."
[[ "${GITHUB_REF:-}" == refs/heads/main ]] || die "Run the importer on main, not on an intake or candidate branch."
[[ -z "$(git status --porcelain)" ]] || die "Working tree is not clean."
git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main refs/heads/patch-inbox:refs/remotes/origin/patch-inbox
[[ "$(git rev-parse refs/remotes/origin/main)" == "$BASE_SHA" ]] || die "main changed; request a reconciled patch/base. Nothing pushed."
[[ "$(git rev-parse refs/remotes/origin/patch-inbox)" == "$PATCH_COMMIT" ]] || die "Intake branch changed. Check reviewed patch commit."
[[ "$(git rev-parse HEAD)" == "$BASE_SHA" ]] || die "Workflow checkout differs from reviewed base."
patch_file="$(mktemp)"
trap 'rm -f "$patch_file"' EXIT
git show "$PATCH_COMMIT:updates/update.patch" > "$patch_file" || die "Missing updates/update.patch on patch-inbox."
[[ -s "$patch_file" ]] || die "Patch is empty."
echo "Patch SHA-256: $(sha256sum "$patch_file" | cut -d' ' -f1)"
git apply --check --index "$patch_file" || die "Patch does not apply exactly; do not force or overwrite."
git apply --index "$patch_file"
git diff --cached --check
if git diff --cached --quiet; then die "Patch made no staged changes."; fi
# Workflow/infrastructure edits need separate review. Never execute the incoming code here.
python3 - <<'PYTHON'
import os, subprocess
raw = subprocess.check_output(["git","diff","--cached","--raw","--no-renames","-z"])
items = raw.rstrip(b"\0").split(b"\0")
assert len(items)%2==0, "Unexpected raw change listing"
for i in range(0,len(items),2):
    header, rawpath = items[i:i+2]
    path = os.fsdecode(rawpath)
    parts=path.lower().split("/")
    if (parts[0] == ".github" or parts[0] == "updates"
        or any(p in (".git",".gitmodules",".gitattributes") or p.startswith(".env") for p in parts)
        or any(p.endswith((".pem",".key",".p12")) for p in parts)):
        raise SystemExit("STOP: sensitive, workflow, or intake change requires separate review: " + repr(path))
    oldmode,newmode=header.split()[:2]
    if oldmode.lstrip(b":") in (b"120000",b"160000") or newmode in (b"120000",b"160000"):
        raise SystemExit("STOP: symlink or submodule change requires separate review: " + repr(path))
PYTHON
git diff --cached --stat
tree="$(git write-tree)"
branch="updates/patch-${PATCH_COMMIT:0:12}"
echo "Candidate tree: $tree"
if [[ "$DRY_RUN" == true ]]; then
  echo "DRY RUN: patch applies, reviewed tree created locally, nothing pushed."
  exit 0
fi
# Check for an earlier attempt and reuse only the exact same tree and single parent.
existing="$(git ls-remote --heads origin "refs/heads/$branch")"
if [[ -n "$existing" ]]; then
  git fetch --no-tags origin "refs/heads/$branch:refs/remotes/origin/$branch"
  remote="refs/remotes/origin/$branch"
  [[ "$(git rev-parse "$remote^{tree}")" == "$tree" && "$(git show -s --format=%P "$remote")" == "$BASE_SHA" ]] ||
    die "Candidate branch already exists with different content; refusing to overwrite."
  echo "Reusing exact existing candidate branch."
else
  git -c core.hooksPath=/dev/null -c user.name='github-actions[bot]' \
      -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
      -c commit.gpgsign=false commit -m "Import reviewed patch ${PATCH_COMMIT:0:12}"
  # A normal non-forced push cannot replace concurrent divergent work.
  git push origin "HEAD:refs/heads/$branch"
fi
echo "Candidate branch: $branch"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf '### Candidate branch\n%s\n\nTree: %s\n' "$branch" "$tree" >> "$GITHUB_STEP_SUMMARY"
fi
prs="$(gh pr list --repo "$GITHUB_REPOSITORY" --head "$branch" --base main --state all --json state,url --jq '.[] | [.state,.url] | @tsv')"
if [[ -n "$prs" ]]; then
  printf '%s\n' "$prs"
  if ! grep -q '^OPEN[[:space:]]' <<< "$prs"; then die "An earlier PR is closed; review it instead of silently opening another."; fi
else
  gh pr create --repo "$GITHUB_REPOSITORY" --base main --head "$branch" --draft \
    --title "Reviewed patch ${PATCH_COMMIT:0:12}" \
    --body "Base: $BASE_SHA. Intake: $PATCH_COMMIT. Candidate tree: $tree. Exact patch applied; automated regression checks and owner review required before any merge or deployment." ||
    die "Candidate branch is saved. Open a draft pull request manually if Actions cannot create one."
fi
echo "No merge or deployment performed. Await PR checks and owner publication approval."
