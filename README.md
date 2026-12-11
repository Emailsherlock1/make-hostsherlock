# HostSherlock Email Verify for Make

A Make custom app for the email verification API at `api.emailsherlock.com`
(`POST /v1/verify/single`, `POST /v1/verify/batch`, `GET /v1/credits`).
The files here are the app's source. `npm run upload` writes them to Make
through the Make API; pasting them into the web editor (sections 1 to 4) is the
fallback. API reference: https://www.hostsherlock.com/api/docs

| Module | Type | Endpoint |
|---|---|---|
| Verify an Email | Action | `POST /v1/verify/single` |
| Verify a Batch | Action | `POST /v1/verify/batch` (up to 100 addresses) |
| Get Credits | Action | `GET /v1/credits` (spends no credits) |
| Make an API Call | Universal (REST) | any path under `https://api.emailsherlock.com` |

The connection takes one API key and checks it with `GET /v1/credits`.
Every request sends it in the `X-API-Key` header, and the logs mask it.

## Upload

The app lives in the eu1 zone as `hostsherlock-email-verify-pftlic`, version 1
(Make appends the suffix). `make-app.json` holds that name and the connection
name, so a re-run updates the same app instead of creating a second one.

1. Put `MAKE_API_TOKEN` (scopes `sdk-apps:read`, `sdk-apps:write`) and
   `MAKE_ZONE` (for example `eu1.make.com`) into `.env.local`. Git ignores it.
2. `npm install`, then `npm run upload`.

The script sets the Base, the connection, every module section, the groups and
the logo, reads each section back and compares it with the local file. It
creates the app private and stops if Make reports it as public. It never
publishes the app, creates a connection with a key, or runs a scenario.

## Layout

```
base.json                          -> app Base
connections/hostsherlock/          -> the connection (api.json, parameters.json)
modules/<name>/                    -> one folder per module
  metadata.json                    -> type, label, description (form fields, not a tab)
  api.json                         -> Communication
  parameters.json                  -> Static parameters
  expect.json                      -> Mappable parameters
  interface.json                   -> Interface
  samples.json                     -> Samples
groups.json                        -> module groups
listing/logo-512.png               -> app logo (512 x 512, transparent background)
scripts/generate.py                -> writes every file above except samples.json
scripts/upload.mjs                 -> writes the app to Make and reads it back
make-app.json                      -> remote app and connection name
```

Edit `scripts/generate.py`, not the JSON files, then run
`python3 scripts/generate.py`. The two verify modules share one field list
(`RESULT_SPEC`), so their interfaces stay in step. The `samples.json` files are
kept by hand; they come from real sandbox responses.

## 1. Create the app

Make → Custom Apps → Create a new app:

| Field | Value |
|---|---|
| Name | `hostsherlock-email-verify` |
| Label | HostSherlock Email Verify |
| Description | Checks whether an email address can receive mail before you send to it. |
| Theme | `#0077C2` |
| Language | English |
| Audience | Global |
| Logo | `listing/logo-512.png` |

## 2. Base

Paste `base.json` into the **Base** tab.

## 3. Connection

Connections → Create a new connection: type **API key**, label `HostSherlock`.

| Tab | File |
|---|---|
| Communication | `connections/hostsherlock/api.json` |
| Parameters | `connections/hostsherlock/parameters.json` |

## 4. Modules

Modules → Create a new module, once per row. Pick the HostSherlock connection
for every module.

| Name | Type | Label | Description |
|---|---|---|---|
| `verifyEmail` | Action | Verify an Email | Checks one email address and returns the verdict with domain details. |
| `verifyBatch` | Action | Verify a Batch | Checks up to 100 email addresses in one call and returns one result per address. |
| `getCredits` | Action | Get Credits | Returns the credit balance and rate limit of your API key. Spends no credits. |
| `makeApiCall` | Universal, REST | Make an API Call | Performs an authorized call to any HostSherlock API endpoint. |

Then fill each module's tabs from its folder: Communication ← `api.json`,
Static parameters ← `parameters.json`, Mappable parameters ← `expect.json`,
Interface ← `interface.json`, Samples ← `samples.json`.

If the editor offers module groups, use `groups.json`.

## 5. The `verification_pending` pattern

Verify a Batch checks syntax and DNS right away. An address that still needs
the mailbox check comes back as `result = unknown`,
`reason = verification_pending`, and the check keeps running on our side. A
second call for the same address a few seconds later reads the cached result.

In a scenario:

1. Verify a Batch
2. Iterator on `Results`
3. Filter: `Reason` equal to `verification_pending`
4. Tools → Sleep, 5 seconds
5. Verify an Email with the iterator's `Email`

The modules do not retry on their own on purpose: on the free plan every
verify call is billed, and a hidden retry would spend credits the user never
saw. Verify an Email runs the mailbox check synchronously, so it rarely
returns `verification_pending`.

## 6. Test scenarios for the Make review

Make asks for links to scenarios that use every module and ran recently (logs
expire), plus one scenario that returns an API error. Use a sandbox key
(`es_test_…`): the local part of the address picks a fixed result, nothing is
billed, and no personal data reaches the logs.

| Address | Sandbox result |
|---|---|
| `valid@example.com` | `valid` |
| `invalid@example.com` | `invalid` |
| `disposable@example.com` | `disposable` |
| `role@example.com` | role address |
| `catch-all@example.com` | catch-all |
| `pending@example.com` | `unknown`, `verification_pending` |
| `ratelimit@example.com` | HTTP 429 |
| `servererror@example.com` | HTTP 503 |

**Scenario "All modules"** (Run once, it has to finish without errors):

1. Get Credits
2. Verify an Email: `valid@example.com`
3. Verify a Batch: `valid@example.com`, `pending@example.com`, `disposable@example.com`, `nope@`
4. Iterator on `Results`, Filter `Reason` = `verification_pending`, Sleep 5 s, Verify an Email with `Email`.
   The sandbox is stateless, so `pending@` stays pending there; on a live key the second call returns the final result.
5. Make an API Call: `GET /v1/credits`

**Scenario "API error"**: Verify an Email with `servererror@example.com`.
It stops with `[503] Verification is temporarily unavailable…`.

Run "All modules" once more with a live key (`es_live_…`) before you submit,
with `valid@example.com` only. `example.com` publishes a null MX (it accepts
no mail), so the live run returns a real verdict without any personal data.

## 7. Review form

Custom Apps → the app → **Review** → Publish app → Prepare for review.
Publishing cannot be undone: a published app cannot be made private or deleted,
and its modules cannot be deleted. Published 2026-12-11.

Run `npm run scenarios:run` right before you submit: the reviewer reads the
execution logs, and Make deletes them after the plan's retention period.
`npm run scenarios:build` recreates or updates both scenarios from blueprints.

| Field | Value |
|---|---|
| Author name | HostSherlock |
| Relationship to the vendor | the vendor (we run the API) |
| Company name (ISV) | the company that operates HostSherlock |
| Logo | `listing/logo-512.png` |
| Support contact | a team inbox; Make sends support and maintenance requests there |
| Test scenarios | https://eu1.make.com/3964381/scenarios/9124593/edit ("HostSherlock: all modules") |
| Scenario with an API error | https://eu1.make.com/3964381/scenarios/9124594/edit ("HostSherlock: API error") |
| API documentation link | https://www.hostsherlock.com/api/docs |
| Software homepage | https://www.hostsherlock.com/api |
| Categories | Marketing → Email marketing, or the closest match in Make's list |
| Rights and compliance | confirmed by the owner, not prefilled |

Description, if the form asks for one:

> Checks whether an email address can receive mail before you send to it.
>
> Each check returns a result (valid, invalid, catch_all, disposable, role or
> unknown), the reason behind it, a suggested correction for common typos, and
> the sending domain's setup: SPF, DKIM, DMARC, MTA-STS and blocklist listings.
>
> - Verify an Email: checks one address. Quick mode checks syntax and DNS and
>   spends no credits, Standard adds the mailbox check (1 credit), Enhanced also
>   tests for catch-all (3 credits).
> - Verify a Batch: checks up to 100 addresses in one call. An address that
>   still needs the mailbox check comes back as unknown with reason
>   verification_pending; check it again a few seconds later with Verify an Email.
> - Get Credits: returns the credit balance and rate limit of your key.
> - Make an API Call: calls any HostSherlock API endpoint with your key.
>
> You need a HostSherlock API key from hostsherlock.com/api. A test key
> (es_test_) returns fixed results and spends no credits.

## Checks

Validate the component files against Make's editor JSON schemas with the
validator from Make's `make-apps-skill` (`references/editor-schemas/validate.mjs`,
needs Ajv 8):

```
node <make-apps-skill>/skills/make-custom-apps/references/editor-schemas/validate.mjs .
```

Every request shape was called against the sandbox with curl. The 401, 422
(`batch_too_large`), 429 and 503 answers were all checked. Make itself has not
run these files yet; that happens in step 6.
