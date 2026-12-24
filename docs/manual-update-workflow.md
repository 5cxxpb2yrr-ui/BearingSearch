# Manual patch intake
This workflow lets an authorized repository maintainer submit an already-prepared code patch without a ChatGPT session or local CLI. It does not write new code, merge or deploy.

1. Upload the reviewed patch to `updates/update.patch` on **patch-inbox**. Do not merge the inbox branch. This is a public repository: no private data, proprietary component records, passwords, keys or tokens.
2. Copy the full immutable inbox commit SHA. Obtain the exact full main SHA that the patch was prepared against. If main has moved, obtain a reconciled patch; the importer refuses stale bases.
3. Actions → Import reviewed patch → Run workflow (run from main). Enter the base and inbox commit SHAs. First run with dry-run enabled; check the summary. When satisfied, run again with dry-run disabled.
4. The importer creates a non-production `updates/patch-...` branch and a draft PR, or reuses the identical previous candidate. It refuses conflicting changes, sensitive paths, workflow changes, symlinks and submodules. No code from the incoming patch is executed by the importer.
5. GitHub may require the maintainer to approve workflows created by its built-in token. Go to the draft PR and choose Approve workflows to run if needed. If PR creation is blocked, create a draft PR for the retained candidate branch.
6. Wait for all regression jobs; review exact head, existing offline functionality and the relevant preview/device checks. Never merge to main until the owner has explicitly authorized production publication (Pages currently publishes main).
7. The bounded retry workflow reruns failed jobs only once when the first failure is limited to the named browser dependency installation steps. Real test failures, unknown failures or repeated failures stop; inspect the job, fix the underlying source or test on the development branch, then rerun validation.

The owner must allow GitHub Actions PR creation if desired in Settings → Actions → General → Workflow permissions; this setup does not alter that setting. No PAT or paid AI service required. Built-in token permissions are scoped in the workflows. See https://docs.github.com/en/actions/concepts/security/github_token and https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow.

Installation: reviewed workflow-only PR must be present on the default branch for manual dispatch. This is separate from V6.3 and production release work; do not merge without owner approval.
