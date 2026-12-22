"""Writes every Make component file of this app from one place.

Run `python3 scripts/generate.py` after changing a field, label or error text.
The two verify modules share RESULT_SPEC, so their interfaces cannot drift.
samples.json files are hand-kept (taken from sandbox responses) and are only
written when missing.
"""
import json, os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def w(path, data):
    p = os.path.join(root, path)
    with open(p, 'w') as f:
        json.dump(data, f, indent=2, ensure_ascii=False); f.write('\n')

SANITIZE = {"sanitize": ["request.headers.x-api-key"]}
ERRORS = {
    "message": "[{{statusCode}}] {{ifempty(body.error.message, 'The HostSherlock API returned an error.')}}",
    "400": {"type": "DataError", "message": "[{{statusCode}}] {{ifempty(body.error.message, 'The request body was not valid.')}}"},
    "401": {"type": "InvalidAccessTokenError", "message": "[{{statusCode}}] The API key was rejected. Check the key in your HostSherlock connection. You manage keys at hostsherlock.com/api."},
    "402": {"message": "[{{statusCode}}] Not enough credits for this request. Top up or change your plan at hostsherlock.com/api."},
    "403": {"message": "[{{statusCode}}] {{ifempty(body.error.message, 'This API key is not allowed to call this endpoint.')}}"},
    "422": {"type": "DataError", "message": "[{{statusCode}}] {{ifempty(body.error.message, 'The request was rejected.')}}"},
    "429": {"message": "[{{statusCode}}] Rate limit exceeded. Wait for the number of seconds in the Retry-After response header, or raise your plan limits."},
    "503": {"message": "[{{statusCode}}] Verification is temporarily unavailable. The credits for this call were refunded. Retry later."},
}

# ---------- Base ----------
# The API host. api.emailsherlock.com still answers as an alias (EM-5738);
# the app moved to the canonical host in review round 1 (EM-5695, EM-5698).
API_BASE = "https://api.hostsherlock.com"
w('base.json', {
    "baseUrl": API_BASE,
    "headers": {"x-api-key": "{{connection.apiKey}}"},
    "response": {"error": ERRORS},
    "log": SANITIZE,
})

# ---------- Connection ----------
conn_errors = {k: v for k, v in ERRORS.items() if k in ("message", "401", "403", "429")}
w('connections/hostsherlock/api.json', {
    "url": f"{API_BASE}/v1/credits",
    "method": "GET",
    "headers": {"x-api-key": "{{parameters.apiKey}}"},
    "response": {
        "metadata": {"type": "text", "value": "{{if(body.sandbox, 'Sandbox key', ifempty(body.plan, 'Live key'))}}"},
        "error": conn_errors,
    },
    "log": SANITIZE,
})
w('connections/hostsherlock/parameters.json', [{
    "name": "apiKey", "type": "password", "label": "API key", "required": True,
    "help": "Create a key at [hostsherlock.com/api](https://www.hostsherlock.com/api). Live keys start with `es_live_`. A key that starts with `es_test_` runs in sandbox mode: fixed test results, no credits spent.",
}])

# ---------- Shared result interface ----------
DOMAIN_SPEC = [
    {"name": "name", "type": "text", "label": "Domain"},
    {"name": "types", "type": "array", "label": "Domain types", "spec": {"type": "text"}},
    {"name": "score", "type": "number", "label": "Domain score (0 to 10)"},
    {"name": "spf", "type": "boolean", "label": "SPF record found"},
    {"name": "dkim", "type": "boolean", "label": "DKIM key found at a common selector"},
    {"name": "dmarc", "type": "boolean", "label": "DMARC record found"},
    {"name": "dmarc_policy", "type": "text", "label": "DMARC policy"},
    {"name": "mta_sts", "type": "boolean", "label": "MTA-STS policy found"},
    {"name": "tls_rpt", "type": "boolean", "label": "TLS-RPT record found"},
    {"name": "bimi", "type": "boolean", "label": "BIMI record found"},
    {"name": "dane", "type": "boolean", "label": "DANE records found"},
    {"name": "blacklists", "type": "number", "label": "Blacklist listings"},
    {"name": "dnssec", "type": "text", "label": "DNSSEC status"},
    {"name": "caa", "type": "boolean", "label": "CAA record found"},
    {"name": "blocked", "type": "boolean", "label": "On the HostSherlock blocklist"},
    {"name": "blocked_label", "type": "text", "label": "Blocklist reason"},
]
RESULT_SPEC = [
    {"name": "email", "type": "text", "label": "Email"},
    {"name": "result", "type": "text", "label": "Result"},
    {"name": "deliverable", "type": "boolean", "label": "Deliverable"},
    {"name": "reason", "type": "text", "label": "Reason"},
    {"name": "decision", "type": "collection", "label": "Decision", "spec": [
        {"name": "recommendation", "type": "text", "label": "Recommendation"},
        {"name": "reasons", "type": "array", "label": "Reasons", "spec": {"type": "text"}},
    ]},
    {"name": "score", "type": "number", "label": "Score (0 to 1)"},
    {"name": "mx", "type": "boolean", "label": "Mail route found"},
    {"name": "mx_record", "type": "text", "label": "Mail server"},
    {"name": "disposable", "type": "boolean", "label": "Disposable"},
    {"name": "role", "type": "boolean", "label": "Role address"},
    {"name": "catch_all", "type": "boolean", "label": "Catch-all"},
    {"name": "free_email", "type": "boolean", "label": "Free email provider"},
    {"name": "relay", "type": "boolean", "label": "Relay or alias service"},
    {"name": "relay_provider", "type": "text", "label": "Relay provider"},
    {"name": "parked", "type": "boolean", "label": "Parked domain"},
    {"name": "spam_trap", "type": "boolean", "label": "Spam trap"},
    {"name": "spam_trap_type", "type": "text", "label": "Spam trap type"},
    {"name": "suggested_correction", "type": "text", "label": "Suggested correction"},
    {"name": "smtp_diagnosis", "type": "text", "label": "SMTP diagnosis"},
    {"name": "freshness", "type": "text", "label": "Freshness"},
    {"name": "checked_at", "type": "date", "label": "Checked at"},
    # degraded is true only for an Email Guard key whose monthly quota is used
    # up; then nothing was checked. A regular API key always gets false.
    {"name": "degraded", "type": "boolean", "label": "Not checked (Email Guard quota used up)"},
    {"name": "domain", "type": "collection", "label": "Domain", "spec": DOMAIN_SPEC},
]
MODE = {
    "name": "mode", "type": "select", "label": "Mode", "default": "standard",
    # Prices and behaviour as the API bills them (emailsherlockv2 docs/api.md,
    # the credits table on /api/docs, EM-5780): Quick runs the mailbox check on
    # a single call and skips it in a batch; past the free allowance it runs as
    # Standard; Enhanced in a batch is billed as Standard (EM-5694).
    "help": "Standard checks syntax, DNS and the mailbox. Quick does the same in Verify an email; in Verify a batch of emails it stops after syntax and DNS and starts no mailbox check. Enhanced also tests whether the domain accepts every address (catch-all).\n\n"
            "Quick and Standard are free on a paid plan. On the free plan your first 100 checks a month are free, then each address costs 1 credit, and Quick runs as Standard. "
            "Enhanced costs 3 credits per address on every plan, fewer for a domain already known to accept every address. In a batch, Enhanced runs and is billed as Standard.",
    "options": [
        {"label": "Quick", "value": "quick"},
        {"label": "Standard", "value": "standard"},
        {"label": "Enhanced", "value": "enhanced"},
    ],
}

# The API sends checked_at as ISO 8601 with offset (docs/api.md), or null when
# no check ran. Null passes through, so Make gets an empty date, not a parse error.
ISO = 'YYYY-MM-DDTHH:mm:ssZ'
def result_output(src):
    """One verify result with checked_at parsed; src is `body` or `item`."""
    return {
        "{{...}}": f"{{{{omit({src}, 'checked_at')}}}}",
        "checked_at": f"{{{{if({src}.checked_at, parseDate({src}.checked_at, '{ISO}'), {src}.checked_at)}}}}",
    }

def module(name, meta, api, expect, interface, samples):
    d = f'modules/{name}'
    w(f'{d}/metadata.json', meta)
    w(f'{d}/api.json', api)
    w(f'{d}/parameters.json', [])
    w(f'{d}/expect.json', expect)
    w(f'{d}/interface.json', interface)
    if not os.path.exists(os.path.join(root, d, 'samples.json')):
        w(f'{d}/samples.json', samples)

module('verifyEmail',
    {"type": "action", "label": "Verify an email", "description": "Checks one email address and returns the verdict with domain details.", "crud": "read"},
    {"url": "/v1/verify/single", "method": "POST", "body": "{{parameters}}", "response": {"output": result_output('body')}},
    [{"name": "email", "type": "text", "label": "Email", "required": True,
      "help": "The address to check, for example `jane@example.com`. Malformed addresses are accepted and come back as `invalid`."}, MODE],
    RESULT_SPEC, None)

module('verifyBatch',
    {"type": "action", "label": "Verify a batch of emails", "description": "Checks up to 100 email addresses in one call and returns one result per address.", "crud": "read"},
    {"url": "/v1/verify/batch", "method": "POST", "body": "{{parameters}}", # checked_at sits inside results[]: iterate runs output once per result,
    # and wrapper puts the parsed results back into one bundle. Custom IML
    # functions would do the same, but Make enables them only on request.
    "response": {
        "iterate": "{{body.results}}",
        "output": result_output('item'),
        "wrapper": {"{{...}}": "{{omit(body, 'results')}}", "results": "{{output}}"},
    }},
    [{"name": "emails", "type": "array", "label": "Emails", "required": True, "spec": {"type": "text", "label": "Email"},
      "validate": {"minItems": 1, "maxItems": 100},
      # The job paragraph answers Make's review question 6 (EM-5696): no job
      # module for now, the help points to the job flow through Make an API call.
      "help": "Up to 100 addresses. The batch checks syntax and DNS right away. An address that still needs the mailbox check comes back as `unknown` with reason `verification_pending` while the check runs. Call Verify an email for that address a few seconds later to read the final result. In mode Standard that call is free on a paid plan; on the free plan it uses one of your free checks for the month, then 1 credit.\n\n"
              "For final results on a whole list, start a job with Make an API call: `POST /v1/verify/jobs` with the body `{\"emails\": [...]}` (up to 10,000 addresses). Then call `GET /v1/verify/jobs/{id}` with the returned `id` until `status` is `completed`, and read `results`. Checking the status is free. A job costs nothing on a paid plan; on the free plan it costs 1 credit per address, from the first address on.\n\n"
              "To work on each result separately, add an Iterator on `Results`."}, MODE],
    [{"name": "results", "type": "array", "label": "Results", "spec": {"type": "collection", "spec":
        RESULT_SPEC + [{"name": "error", "type": "text", "label": "Error for this address"}]}}],
    None)

module('getCredits',
    {"type": "action", "label": "Get credits", "description": "Returns the credit balance and rate limit of your API key. Spends no credits.", "crud": "read"},
    # Every field of the body passes through; only rate_limit.reset (Unix
    # seconds, PublicApiGuardSubscriber) is parsed into a date.
    {"url": "/v1/credits", "method": "GET", "response": {"output": {
        "{{...}}": "{{omit(body, 'rate_limit')}}",
        "rate_limit": {
            "{{...}}": "{{omit(body.rate_limit, 'reset')}}",
            "reset": "{{parseDate(body.rate_limit.reset, 'X')}}",
        },
    }}},
    [],
    [
        {"name": "credits", "type": "collection", "label": "Credits", "spec": [
            {"name": "total", "type": "number", "label": "Total"},
            {"name": "purchased", "type": "number", "label": "Purchased"},
            {"name": "gifted", "type": "number", "label": "Gifted"},
        ]},
        {"name": "rate_limit", "type": "collection", "label": "Rate limit", "spec": [
            {"name": "limit", "type": "number", "label": "Requests per minute"},
            {"name": "remaining", "type": "number", "label": "Requests left in this minute"},
            {"name": "reset", "type": "date", "label": "Window resets at"},
        ]},
        {"name": "plan", "type": "text", "label": "Plan"},
        {"name": "sandbox", "type": "boolean", "label": "Sandbox key"},
    ],
    None)

KV = [{"name": "key", "type": "text", "label": "Key"}, {"name": "value", "type": "text", "label": "Value"}]
module('makeApiCall',
    {"type": "universal", "label": "Make an API call", "description": "Performs an arbitrary authorized API call.", "crud": None},
    {"url": API_BASE + "/{{replace(parameters.url, '/^//', emptystring)}}", "method": "{{parameters.method}}",
     "qs": {"{{...}}": "{{toCollection(parameters.qs, 'key', 'value')}}"},
     "headers": {"{{...}}": "{{toCollection(parameters.headers, 'key', 'value')}}"},
     "body": "{{parameters.body}}", "type": "text",
     "response": {"output": {"body": "{{body}}", "headers": "{{headers}}", "statusCode": "{{statusCode}}"}}},
    [
        {"name": "url", "type": "text", "label": "URL", "required": True,
         "help": f"Enter a path relative to `{API_BASE}`.\nFor example: `/v1/credits`"},
        {"name": "method", "type": "select", "label": "Method", "required": True, "default": "GET",
         "options": [{"label": m, "value": m} for m in ["GET", "POST", "PUT", "PATCH", "DELETE"]]},
        {"name": "headers", "type": "array", "label": "Headers", "spec": KV,
         "default": [{"key": "Content-Type", "value": "application/json"}],
         "help": "You don't have to add authorization headers; we already did that for you."},
        {"name": "qs", "type": "array", "label": "Query string", "spec": KV},
        {"name": "body", "type": "any", "label": "Body", "help": "A JSON body, for example `{\"emails\": [\"jane@example.com\"]}`."},
    ],
    [
        {"name": "body", "type": "any", "label": "Body"},
        {"name": "headers", "type": "collection", "label": "Headers"},
        {"name": "statusCode", "type": "number", "label": "Status code"},
    ],
    None)

w('groups.json', [
    {"label": "Email verification", "modules": ["verifyEmail", "verifyBatch"]},
    {"label": "Account", "modules": ["getCredits"]},
    {"label": "Other", "modules": ["makeApiCall"]},
])
print('generated')
