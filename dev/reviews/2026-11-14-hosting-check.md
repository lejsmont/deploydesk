# The hosting check on Cloudflare, 2026-11-14

This record holds the evidence for T10 in
`dev/milestones/milestone-10-ring8-demo-site-design.md`. The person ran both commands on
2026-11-14, with the code that commit `b6b8781` holds. The output below is as printed. The check
prints no address and no secret: `<preview>` stands for the preview's address, and
`<access login>` for the Access login page.

## What was set up in Cloudflare

- The Worker `deploydesk-demo`, on the account's `workers.dev` subdomain, on the free plan.
- Access for all the account's Workers, for all traffic, set before the first upload.
- Two Access rules. One lets in the email addresses the person listed, with the action Allow. One
  lets in the check's service token, with the action Service Auth.
- The email-code login, One-time PIN, added after the check ran. The check doesn't need it,
  because the service token gets it past the login. With it, a private browser window asked for
  an email address, and the code that arrived let the person in.

The account id, the subdomain, the email addresses and both tokens stay in `.env` or in the
Cloudflare account. None of them is in this repository.

## The upload

`make demo-upload DIR=dev/demo-design/hosting-check CONFIRM=1`:

```text
Worker: deploydesk-demo.
Files: 9.
Deploy: passed.
```

## The check

`make demo-hosting-check DIR=dev/demo-design/hosting-check`, exit 0:

```text
Check: http://<preview>/.
Redirect to https://<preview>/: passed.

Check: https://<preview>/ without service token.
Redirect to <access login>: passed.

Check: <preview>/check.css.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Check: <preview>/check.js.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Check: <preview>/check.json.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Check: <preview>/check.mjs.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Check: <preview>/check.svg.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Check: <preview>/fonts/LICENSE.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Check: <preview>/fonts/overpass-latin-400-normal.woff2.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: absent.

Check: <preview>/.
Status 200: passed.
Cache-Control: passed.
X-Robots-Tag: passed.
Content-Type: passed.
Content-Encoding: zstd.

Checks failed: 0.
```

## What each line shows

- **HTTPS:** a plain HTTP request was redirected to the same address over HTTPS.
- **Access:** a request without a login was redirected to the Access login page.
- **Status:** with the service token, every file came back with status 200.
- **Caching and search engines:** each file's `Cache-Control` and `X-Robots-Tag` equal what
  `dev/demo-design/hosting-check/_headers` sets for its path. The check compares the exact text:
  - the font: `public, max-age=31536000`;
  - every other file: `public, max-age=0, must-revalidate`;
  - every file: `X-Robots-Tag: noindex`.
- **Types:** each file came with the type its extension needs. The three the guide names are
  `.woff2` with `font/woff2`, `.json` with `application/json`, and `.mjs` with
  `text/javascript`.
- **Compression:** Cloudflare sent the 7 text files compressed with Zstandard. It sent the font
  uncompressed, as its compression page leads us to expect: `font/woff2` isn't among the types it
  compresses.
