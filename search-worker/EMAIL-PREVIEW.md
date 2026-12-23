# Email authentication preview

Preview-only instructions. Production uses its own email-authenticated portal and has no legacy bearer-code secret.
This change leaves the existing bearer-code gateway available as a fallback and adds a top-level email-authenticated search portal. It uses the existing monthly quota and Tavily binding, with per-identity rate limits based on verified Cloudflare Access subject. No new paid provider, database, or subscription is required.

## Preview configuration
- Create a dedicated self-hosted Access app covering the preview Worker paths /email, /email/* (or equivalent exact path scope). Use the existing One-Time PIN identity provider and a reusable exact-email allow policy. Do not protect /search or change the existing legacy credentials before the preview passes.
- Set ACCESS_ISSUER to the verified team URL (https://<team>.cloudflareaccess.com), ACCESS_AUDIENCE to the dedicated application's AUD tag, and ACCESS_PORTAL_ORIGIN to the exact preview Worker origin. Missing values fail closed. Keep credentials and allowlisted emails in Cloudflare, not in GitHub.
- Preserve existing Worker secrets, rate limiter and quota Durable Object/migration state; do not reset quota or raise the existing preview cap.
- The isolated preview app opens the preview portal as a top-level tab, avoiding cross-site cookie reliance. When opener messaging is available, results are saved locally; otherwise use Download offline results, then Discovery Settings → Integrate. Query data is not embedded in URLs. Do not enter proprietary information into online searches.
- Validate unauthorized, expired, wrong audience and tampered tokens, correct owner login, same-origin search, denied cross-origin POST, per-user rate limiting, monthly cap, saved results, offline behavior, Safari/PWA popup and fallback. Remove bearer-code access only after owner approval and successful end-to-end acceptance.
- Production deployment requires separate explicit approval and a production-specific Access app and origin.
