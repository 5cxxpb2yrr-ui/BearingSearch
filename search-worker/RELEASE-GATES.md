# V6 release gates

## Preview acceptance (2026-12-21)
Owner reported successful physical iPhone sign-in/session reuse, eight online results, offline launch and retrieval of saved results after the preview static asset MIME correction. This is preview acceptance, not approval for production.

## Production release checklist
- All full browser regressions and email handoff fixtures must pass on the approved commit.
- Separate production Worker and Access application, exact email allowlist, production audience/issuer/origin, production Tavily secret. Retain private values in Cloudflare only; no legacy technician secret for production.
- Confirm Tavily free plan, no paid overages, cumulative account usage including preview and other callers. The production gateway cap of 900 is a ceiling, not a guarantee of account-wide free usage; lower it if needed.
- Test denied users and wrong-origin requests, quota, allowed email search and offline cache in a controlled production gateway validation before publishing the Pages app.
- Verify production service worker MIME, scope, version and standalone launch after publication.
- Create or deploy production resources and merge the release PR only with explicit owner approval. Do not deploy automatically from this preparation PR.
