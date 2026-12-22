---
name: ec-domain-auth-checker-shared
description: >-
  Checks live DNS records (SPF, DKIM, DMARC, MX, ReturnPath) against SAP Engagement Cloud standards for Emarsys Edition and Enterprise Edition. Supports single and bulk domain checks, link domain CNAME checks, and SSL certificate verification. This is the shareable version — test email functionality is not included. Use when the user says: "check domain authentication", "verify DNS records", "check SPF DKIM DMARC", "run a DNS check", "domain auth check", "check if [domain] is set up correctly", "verify email domain setup", "run deliverability check", "check authentication for [domain]", "bulk domain check", "check multiple domains".
allowed-tools: execute read_file
metadata:
  author: Vytis Marciulionis
  version: 1.9.1
  tags: email deliverability dns sap-engagement-cloud authentication emarsys spf dkim dmarc
  required-mcp-servers: "http://localhost:*"
---

# SAP Engagement Cloud — Domain Authentication Checker

Checks live DNS records (SPF, DKIM, DMARC, MX, ReturnPath, NS) against SAP Engagement Cloud
standards for Emarsys Edition and Enterprise Edition. Supports single and bulk domain checks.
Includes link domain CNAME and SSL certificate checks for single-domain runs.

---

## Activation

Trigger this skill when the user asks to:
- Check domain authentication / DNS records / SPF / DKIM / DMARC for a domain
- Run a deliverability check or verify email domain setup
- Check if a domain is correctly configured for Emarsys or Enterprise Edition
- Verify domain auth, check multiple domains at once, bulk domain check

---

## Phase 1 — Setup

Run setup only on first use or when the user reports the tool is not working.
Skip steps already confirmed as working.

### 1.1 — Introduce the tool and detect OS

Present this introduction on first use:

---

> **SAP Engagement Cloud — Domain Authentication Checker**
>
> **One-time setup — 5 steps:**
>
> 1. **Python check** — Confirm Python 3.9 or newer is installed, as the DNS server that powers this tool is written in Python and requires a modern runtime.
> 2. **Install two packages** — Install `mcp` and `dnspython` into the Joule Python environment, as the DNS server depends on these libraries to handle queries and expose its interface to Joule.
> 3. **Start the DNS server** — Run the bundled local DNS server script, which acts as a bridge between Joule and the DNS system to perform all record lookups.
> 4. **Register a connector** — Add the local DNS server as a connector in Joule settings so that Joule can communicate with it over a local HTTP connection.
> 5. **Verify the connection** — Run a test query to confirm the full setup is working end to end before running any domain checks.
>
> **What this tool can do:**
>
> - Check live DNS records (SPF, DKIM, DMARC, MX, ReturnPath) against SAP Engagement Cloud standards
> - Support **Emarsys Edition** and **Enterprise Edition** (EU and US cloud)
> - Detect correct, legacy, custom, and invalid authentication setups
> - Run **bulk checks** across multiple domains in a single session
> - Check **link domain CNAME** configuration and verify Emarsys-side provisioning status
> - Verify **SSL certificates** on link domains
> - Detect **Emarsys DNS delegation** (NS records) and flag domains managed internally
> - Detect **Cloudflare split-brain DNS** caused by orange cloud proxy misconfiguration
>
> Are you on **Windows** (using PowerShell) or **macOS** (using Terminal)?

---

Wait for the OS answer before continuing. Store the OS choice and use it throughout the entire
setup (Phase 1) and whenever terminal commands are needed later (Phase 2.8).
Only show the commands relevant to the user's OS — do not show both platforms at the same time.

### 1.2 — Check Python

Run: `python --version`

- 3.9 or newer returned → proceed.
- Not found or older version → direct the user to https://www.python.org/downloads/ and do not proceed until Python 3.9+ is confirmed installed.

### 1.3 — Check Python packages

In a single turn, run both checks in parallel:
- `pip show mcp`
- `pip show dnspython`

If either is missing, run: `pip3 install --only-binary :all: "mcp<2" dnspython`

**Important:** The mcp package must be pinned to v1 (`mcp<2`). mcp 2.x removed the FastMCP API
used by the DNS server script and will cause an `ImportError` on startup.

Confirm both packages are installed before continuing.

### 1.4 — Start the DNS MCP server

The DNS server script is included with this skill. To find the full skill path, open:
Joule → Extensions → Skills → SAP EC Domain Auth Checker → View Files.

Provide the command for the user's OS (determined in Step 1.1):

**Windows (PowerShell):**
```
& "$env:USERPROFILE\.joule-desktop\python-venv\Scripts\python.exe" "[skill-path]\scripts\dns_mcp_server.py"
```
Replace `[skill-path]` with the full path shown in View Files.

**macOS (Terminal):**
```
~/.joule-desktop/python-venv/bin/python "[skill-path]/scripts/dns_mcp_server.py"
```
Replace `[skill-path]` with the full path shown in View Files. On macOS the skill path is
typically:
`~/Library/Application Support/Joule Desktop/skills/<skill-id>`

So the full command will look like:
```
~/.joule-desktop/python-venv/bin/python ~/Library/Application\ Support/Joule\ Desktop/skills/<skill-id>/scripts/dns_mcp_server.py
```

Keep the terminal window open while using this tool in Joule.

**Why the full Python path?**
- **Windows:** The `python` and `python3` commands often fail due to App Execution Aliases or
  missing PATH entries.
- **macOS:** System Python may be absent or outdated. The Joule venv contains the packages
  installed in Step 1.3.

**Windows PowerShell note:** When an executable path is quoted, PowerShell requires the `&`
call operator as a prefix. Without it, PowerShell raises a parser error. This is not needed
on macOS Terminal.

### 1.5 — Register the MCP connector

> Please read through all the steps first before making changes.

1. Copy the URL: `http://localhost:8000/sse`
2. Navigate to Extensions → Connectors → Add new connector.
3. Name the connector ("DNS Lookup" is the recommended name, but it could be anything).
4. Paste in the URL that you copied in step 1.
5. Click save and navigate back to this chat (no "Advanced" settings needed).

### 1.6 — Verify the connection

Call the `query_dns` tool (from the DNS Lookup connector) with:
- `domain`: `google.com`
- `record_type`: `A`

- Returns IP records → confirm: "DNS server is connected and working. Ready to run checks."
- Fails → server likely not running. Repeat Step 1.4 guidance.

---

## Phase 2 — DNS Check

### 2.0 — Validation principles

Apply these three rules consistently when evaluating every record:

1. **Valid:** All records have correct syntax and return the expected values → authentication is
   correct (outcome **a** or **c** depending on exact match vs. custom values).

2. **Invalid:** Any single DNS record has invalid or broken syntax, is duplicated where only one
   is allowed, is missing when required, or returns an unexpected value that breaks enforcement
   → authentication is invalid (outcome **d**). A single invalid record makes the whole domain
   invalid regardless of other records.

3. **Legacy:** One or more records use an older but still functional configuration →
   authentication is active but should be updated (outcome **b**). Legacy status is only valid
   when no records are simultaneously invalid (rule 2 takes priority over rule 3).

### 2.1 — Collect domains

Ask: "Please provide the domain name(s) to check. You can list multiple domains separated
by commas or one per line."

**Note the count:** If exactly one domain is provided, this is a single-domain check and the
link domain step (Phase 2.8) applies after the main results. If multiple domains are provided,
skip Phase 2.8 entirely.

If the user provides **more than 25 domains**:

> "You've entered [N] domains. Each domain requires 8 DNS queries, generating approximately
> [N×8] queries in quick succession. At this scale, some DNS resolvers apply rate limits
> from a single source IP, which may cause incomplete or incorrect results.
>
> I'll process domains in batches of 25, completing each batch before starting the next,
> to stay within safe limits. This may take a few minutes for large sets.
> Would you like to proceed?"

Wait for confirmation before continuing. If the user declines, ask how many they'd like to check.

### 2.2 — Collect edition and region

Ask: "Are these domains used for **Emarsys Edition** or **Enterprise Edition**?"

If Enterprise Edition: Ask: "Is the account on the **EU cloud** or **US cloud**?"

For multiple domains: ask once and confirm all share the same edition/region.
If domains differ, collect edition/region per domain before querying.

### 2.3 — Run DNS queries

For each domain (processing in batches of 25 when >25 total), execute ALL 8 queries below
**in a single parallel turn** using the `query_dns` tool from the DNS Lookup connector.
Complete each batch fully before starting the next.

| Check | `domain` argument | `record_type` |
|---|---|---|
| SPF | `<domain>` | `TXT` |
| DKIM selector 1 | `key5._domainkey.<domain>` (Emarsys) / `edp01._domainkey.<domain>` (Enterprise) | `CNAME` |
| DKIM selector 2 | `key6._domainkey.<domain>` (Emarsys) / `edp02._domainkey.<domain>` (Enterprise) | `CNAME` |
| DMARC | `_dmarc.<domain>` | `TXT` |
| MX | `<domain>` | `MX` |
| ReturnPath CNAME | `bounces.<domain>` | `CNAME` |
| NS | `<domain>` | `NS` |
| SOA | `<domain>` | `SOA` |

**Legacy DKIM fallback:** If key5 AND key6 (or edp01 AND edp02) both return NXDOMAIN,
immediately run three additional parallel queries for that domain:

| Check | `domain` argument | `record_type` |
|---|---|---|
| DKIM legacy key1 | `key1._domainkey.<domain>` | `TXT` |
| DKIM legacy key2 | `key2._domainkey.<domain>` | `TXT` |
| DKIM legacy key4 | `key4._domainkey.<domain>` | `TXT` |

**Important:** Legacy selectors key1, key2, and key4 are **TXT records**, not CNAMEs. key5, key6,
edp01, and edp02 are CNAME records. Do not mix up the record types.

This fallback applies per domain — run it for each domain where the current selectors are both missing.

### 2.4 — Evaluate results

**Legacy record detection — determine first, before evaluating individual records:**

A domain is considered to be **using a legacy setup** if ANY of the following are true:
- DKIM key1, key2, or key4 TXT record is found (key5/key6 or edp01/edp02 absent)
- SPF contains `emarsys.us` or `emarsys.net` instead of the exact required include
- MX includes `e3uspmta1.emarsys.net`, `e3uspmta2.emarsys.net`, `e3uspmta3.emarsys.net`, or `e3uspmta4.emarsys.net`
- MX includes BOTH `return0.emarsys.net` AND `return1.emarsys.net`

**Note:** If only ONE of `return0.emarsys.net` / `return1.emarsys.net` is present (without the other),
this is NOT a valid legacy setup — it is treated as an invalid MX configuration (see MX evaluation
and ReturnPath CNAME below).

**Legacy setup → ReturnPath handling (apply in priority order):**
1. When legacy is triggered by BOTH `return0.emarsys.net` AND `return1.emarsys.net` in MX: do NOT
   query `bounces.<domain>`. Apply the special ReturnPath rendering described in the ReturnPath CNAME
   section below.
2. For all other legacy triggers (e3uspmta records, legacy DKIM, legacy SPF): skip the ReturnPath
   CNAME check entirely. ReturnPath is not expected on these configurations. Do not flag its absence
   as an issue.

**NS — Emarsys DNS delegation check:**
- Check if any of the following nameservers are present in the NS records:
  `ns1.emarsys.net`, `ns2.emarsys.net`, `ns3.emarsys.net`, `ns4.emarsys.net`
- If ANY Emarsys nameserver is found → add this warning to the domain's output (regardless
  of outcome code):
  > ⚠️ **Domain is delegated to Emarsys! Handle internally.**
  > Any DNS changes must be made within Emarsys, not at the registrar.
  > Please ask the client to revoke DNS delegation:
  > https://help.sap.com/docs/SAP_EMARSYS/5d44574160f44536b0130abf58cb87cc/fde9daa674c110149716e71804cfc8f8.html?locale=en-US&state=PRODUCTION&version=CLOUD
- If NO Emarsys nameservers are found → do not include NS in the output at all.

**SOA — Cloudflare split-brain DNS check:**

This check detects competing DNS zones caused by Cloudflare's orange cloud proxy being enabled
on an email sending domain. When the orange cloud is active, Cloudflare asserts zone ownership
for the domain while the original DNS provider's zone may remain active, causing two authoritative
zones to coexist. DNS resolvers worldwide hit different zones — returning different SPF, DKIM,
MX, and DMARC records — making email authentication intermittently broken.

The SOA MNAME (primary nameserver in the SOA record) reveals which zone is authoritative.
Compare it against the NS records to detect a mismatch.

Apply the following rules:

| NS records contain | SOA MNAME contains | Action |
|---|---|---|
| `*.ns.cloudflare.com` only | `cloudflare.com` | ✓ Consistent — single Cloudflare zone. No warning. |
| `*.ns.cloudflare.com` only | Does NOT contain `cloudflare.com` | ⚠️ Split-brain: Cloudflare NS active but SOA points to a different zone |
| Mix of Cloudflare AND non-Cloudflare NS | Any | ⚠️ Incomplete delegation: multiple authoritative providers |
| No `*.ns.cloudflare.com` | Contains `cloudflare.com` | ⚠️ Split-brain: Cloudflare zone active but NS not updated at registrar |
| No `*.ns.cloudflare.com` | Does NOT contain `cloudflare.com` | ✓ No Cloudflare involvement. No warning. |

If SOA record is missing or returns no answer → skip this check entirely. Do not flag absence of SOA.

If any warning condition is met, add the following to the domain's output regardless of outcome code
(place after the NS delegation warning block if present):

> ⚠️ **Cloudflare split-brain DNS detected — DNS responses will be inconsistent.**
> The NS records and SOA zone authority do not match, indicating two competing DNS zones
> are active for this domain. This is typically caused by Cloudflare's **orange cloud (proxy)**
> being enabled on the email sending domain, which activates Cloudflare's zone ownership
> while the original DNS provider's zone remains active.
>
> All record types are affected (SPF, DKIM, MX, DMARC) — DNS resolvers worldwide will
> return records from one zone or the other, causing intermittent email authentication
> failures that are difficult to reproduce consistently.
>
> **To resolve:** Disable the orange cloud (set to **gray cloud / DNS only**) for this
> domain in Cloudflare, or fully decommission the original DNS provider's zone so only
> one authoritative zone remains active.

**SPF:**
- Find the TXT record(s) starting with `v=spf1`
- **Multiple SPF records found → Invalid ✗** (RFC 7208: only one SPF record is allowed;
  multiple records cause a PermError and senders will fail SPF checks)
- **Single SPF record split across multiple TXT strings → Invalid ✗** (e.g. the returned
  value shows separate quoted segments such as `"v=spf1" "include:spf.emarsys.net" "~all"`
  instead of a single string). While RFC 7208 technically permits string concatenation, many
  mailbox providers do not honour multi-string SPF records and will fail the SPF check.
  Advise consolidating into a single string: `v=spf1 include:spf.emarsys.net ~all`
- Single record, single string, contains the exact required `include:` string → **Standard ✓**
- Single record, single string, contains an SPF macro (`%{d}`, `%{i}`, `%{s}`, etc.) → **Custom ⚠**
- Single record, single string, contains `emarsys.net` or `emarsys.us` but NOT the exact
  required include → **Legacy ⚠** (Emarsys only)
- No `v=spf1` record found → **Invalid ✗**

**DKIM:**
- Both current CNAMEs (key5/key6 or edp01/edp02) resolve to the exact expected targets →
  **Standard ✓**
- key5/key6 (or edp01/edp02) present but pointing to wrong target → **Invalid ✗**
- key5/key6 (or edp01/edp02) both not found (NXDOMAIN) → check legacy selectors (TXT)
  per Step 2.3:
  - key1, key2, or key4 TXT record found → **Legacy ⚠** (authentication active, outdated selectors)
  - key1, key2, and key4 also not found → **Invalid ✗** (no DKIM configured)
    - Add note to output based on edition:
      - **Emarsys Edition:**
        > "No DKIM keys found. Please confirm in **PMTA Manager** whether this domain has
        > been assigned any custom DKIM keys."
      - **Enterprise Edition (EU or US):**
        > "No DKIM keys found. Please confirm in the **EDP dashboard** whether this domain
        > has been assigned any custom DKIM keys."
    - Then ask: "If a custom DKIM selector was found, please provide it and I will recheck
      the DKIM configuration."

**Custom DKIM selector recheck (only if user provides a custom selector):**

Query `<custom_selector>._domainkey.<domain>` as both CNAME and TXT in a single parallel turn.
Evaluate the result:
- CNAME found pointing to a recognised Emarsys DKIM target → update DKIM status to
  **Standard ✓** (or **Custom ⚠** if the target is non-standard); re-evaluate the overall outcome.
- TXT found containing a DKIM public key (`v=DKIM1`) → update DKIM status to **Custom ⚠**;
  note that a custom DKIM key is active on a non-standard selector; re-evaluate the overall outcome.
- Both return NXDOMAIN or no records → confirm **Invalid ✗** — no DKIM key found on that
  selector either.

**DMARC:**
- Check the raw returned value for the number of `v=DMARC1` tags:
  - **Multiple `v=DMARC1` entries found → Invalid ✗** (RFC 7489 §6.6.3: if more than one DMARC
    record exists, receivers must not apply DMARC; enforcement is effectively disabled regardless
    of the `p=` value)
  - **Record present but missing `p=` tag → Invalid ✗** (RFC 7489: `p=` is required; without it
    the record is syntactically invalid and receivers treat it as if no DMARC record exists)
  - Single `v=DMARC1` entry with `p=reject` → **Standard ✓**
    - Check for `rua=` tag: if absent, add note to output:
      > "No `rua=` aggregate reporting address found. While not mandatory at `p=reject`, it is
      > recommended by industry best practices — without it there is no visibility into
      > authentication failures or spoofing attempts."
  - Single `v=DMARC1` entry with `p=quarantine` → **Custom ⚠**
    - Check for `rua=` tag: if absent, add note to output:
      > "No `rua=` aggregate reporting address found. Without aggregate reports there is no
      > visibility into authentication failures — this effectively halts progress toward the
      > end goal of moving to `p=reject`."
  - Single `v=DMARC1` entry with `p=none` → **Invalid ✗** (no enforcement)
    - Check for `rua=` tag: if absent, add note to output:
      > "No `rua=` aggregate reporting address found. Without aggregate reports there is no
      > visibility into authentication failures — this effectively halts progress toward the
      > end goal of moving to `p=reject`."
    - Always add note to output:
      > "BIMI (Brand Indicators for Message Identification) requires DMARC enforcement at
      > `p=quarantine` or `p=reject`. At `p=none`, BIMI adoption is not possible."
  - No DMARC record found → **Invalid ✗**
- Always show the **full raw DMARC TXT record** in the Found column of the report.
- **`aspf=r` check:** After evaluating the `p=` policy (applies to any valid DMARC record
  that has a `p=` value — skip for missing or structurally invalid records). Inspect the
  record for the `aspf=r` tag:
  - `aspf=r` is explicitly present → no note needed.
  - `aspf=r` is absent → add recommendation to output:
    > "The `aspf=r` tag is not present. It is recommended to add it — SPF is a less reliable
    > authentication method than DKIM (it can fail on forwarded messages and in various relay
    > scenarios), and `aspf=r` explicitly acknowledges this by using relaxed SPF alignment
    > for DMARC."

**MX — Emarsys Edition:**
- `mx.eemms.net` → **Standard ✓** — also note: "Emarsys Reply Management is possible"
- Both `return0.emarsys.net` AND `return1.emarsys.net` present → **Legacy ⚠** (strict domain
  alignment in use; both MX records must appear together)
- Only ONE of `return0.emarsys.net` / `return1.emarsys.net` present (without the other) →
  **Invalid ✗** (incomplete MX pair — when present, both must be configured together)
- Any of the following → **Legacy ⚠**:
  - `e3uspmta1.emarsys.net`, `e3uspmta2.emarsys.net`, `e3uspmta3.emarsys.net`,
    `e3uspmta4.emarsys.net` (older MTA infrastructure)
- Other MX present → **Custom ⚠**
- No MX → **Invalid ✗** (required by RFC 2142)

**MX — Enterprise Edition:**
- `mx.eemms.net` is NOT valid for Enterprise Edition → **Invalid ✗**
- Any other MX that resolves to an IP → **Standard ✓** (custom MX detected; acceptable)
- No MX → **Invalid ✗**

**Enterprise Edition MX note (when a resolving MX is detected):**
Include the following in the domain's output Notes section:
- Identify the mail service provider from the MX hostname where recognisable (e.g. "Proofpoint mail servers" for `ppsmtp.com`/`ppsmtp.de`).
- State: "Custom MX detected — Enterprise Edition does not have a standard MX host."
- Recommend: "Test that the 'From:' address used for sending can receive replies and that emails sent to it do not bounce."

This note applies regardless of outcome code — include it even when the domain reaches outcome **a**.

**ReturnPath CNAME — apply in priority order:**
1. **Both `return0.emarsys.net` AND `return1.emarsys.net` in MX:** Do not query `bounces.<domain>`.
   Mark ReturnPath as `—` (not applicable). Show: `Legacy settings detected - strict alignment
   with the sending domain is expected.`
2. **Only ONE of `return0.emarsys.net` / `return1.emarsys.net` in MX:** Mark ReturnPath as
   **Invalid ✗** — the MX pair is incomplete; both must be present together.
3. **All other legacy scenarios** (e3uspmta records, legacy DKIM key1/2/4, legacy SPF — no
   return0/return1 present): skip entirely → `N/A — not checked (legacy setup)` with `—`
4. **No legacy records:** query `bounces.<domain>` CNAME:
   - Resolves to the correct target for the edition/region → **Standard ✓**
   - Missing or wrong target → **Invalid ✗**

### 2.5 — Determine outcome (apply in priority order)

| Priority | Code | Outcome | Trigger condition |
|---|---|---|---|
| 1 | **d** | Domain authentication is invalid | Any record is invalid: DKIM wrong or completely missing (no current AND no legacy keys); OR DMARC missing, p=none, duplicate records, or missing p= tag; OR SPF missing, multiple SPF records, or multi-string SPF record; OR ReturnPath wrong/missing (only if no legacy records present); OR only ONE of `return0.emarsys.net` / `return1.emarsys.net` present in MX (incomplete pair); OR `mx.eemms.net` used as MX on Enterprise Edition |
| 2 | **b** | Authentication is using legacy records | Any legacy record found (DKIM key1/key2/key4, SPF legacy include, MX legacy) AND no records are simultaneously invalid (rule 2 takes priority) |
| 3 | **c** | Custom settings detected | DKIM correct; at least one of: SPF macro, DMARC p=quarantine |
| 4 | **a** | Authentication is in place and correct | All records exactly match the standard for the edition and region |

**Note:** NS delegation (Emarsys nameservers) and Cloudflare split-brain warnings do not affect
the outcome code. Both are operational flags reported separately regardless of outcome.

### 2.6 — Report results

**Outcome a — simplified output:**

When outcome is **a** (all records exactly match the standard), do NOT show the full records
table. Instead, respond with:

> ✅ **DNS records match the current recommended authentication standard. The domain is ready
> for usage.**
>
> Would you like to see the full DNS records output?

If the user asks to see the full records, present the standard table as described below.
If an NS delegation warning or Cloudflare split-brain warning applies, always show it even for outcome a.
**For Enterprise Edition domains with a custom (non-emarsys) MX:** always include the Enterprise Edition MX notes (see Phase 2.4) in the output, even for outcome a.

**Outcomes b, c, d — full output:**

For each domain use this output template:

---
**[domain]** — Outcome **[b/c/d]**: [description]

[NS delegation warning block here if Emarsys nameservers were detected]

[Cloudflare split-brain warning block here if SOA/NS mismatch was detected]

| Record | Expected | Found | Status |
|---|---|---|---|
| SPF | `[expected include]` | `[found value or "not found"]` | ✓ / ✗ / ⚠ |
| DKIM sel. 1 | `[expected CNAME target]` | `[found value or "not found"]` | ✓ / ✗ |
| DKIM sel. 2 | `[expected CNAME target]` | `[found value or "not found"]` | ✓ / ✗ |
| DKIM legacy | (key1/key2/key4 TXT checked when current selectors missing) | `[found TXT value or "not found"]` | ⚠ / ✗ |
| DMARC | `p=reject` (single record) | `[full raw DMARC TXT record]` | ✓ / ✗ / ⚠ |
| MX | Present | `[found MX or "not found"]` | ✓ / ✗ / ⚠ |
| ReturnPath CNAME | `[expected target]` | `[see ReturnPath row rules below]` | — / ✓ / ✗ |

[Notes]

---

**DKIM legacy row:** Only include this row when current selectors (key5/key6 or edp01/edp02)
are both missing. Omit if current selectors are present.

**ReturnPath row — apply in priority order:**
1. Both `return0.emarsys.net` AND `return1.emarsys.net` in MX → show `Legacy settings detected - strict alignment with the sending domain is expected.` with status `—`
2. Only ONE of return0/return1 in MX → show `Invalid` with status `✗`
3. Any other legacy record present (e3uspmta, legacy DKIM key1/2/4, legacy SPF — no return0/return1) → show `N/A — not checked (legacy setup)` with status `—`
4. No legacy records → show actual `bounces.<domain>` CNAME query result

**When both `return0.emarsys.net` AND `return1.emarsys.net` are found in MX:** Always include
this note in the output Notes section:
> "MX records present allow strict domain alignment between \"ReturnPath:\" and the \"From:\" domains"

**Outcome description wording:**
- Outcome **a**: simplified output above (no table unless requested)
- Outcome **b**: "Authentication is using legacy records" (never use the word "invalid")
- Outcome **c**: "Custom settings detected"
- Outcome **d**: "Domain authentication is invalid"

**For outcome b (Legacy):** After the records table, include a single consolidated note listing
all legacy records detected, followed by the update guide link once. Format as:
> "Legacy [list the specific legacy records found, e.g. DKIM (key2), SPF, MX] detected.
> Please share this guide with the client on how to update:
> https://help.sap.com/docs/SAP_EMARSYS/5d44574160f44536b0130abf58cb87cc/fdf3cf2874c110149d6fe7aeb356c331.html"

Do NOT show two separate notes (one generic, one for DKIM). Always consolidate into one.
Do NOT repeat the link. List only the records that were actually found to be legacy.

For multiple domains: show a summary table first (domain → outcome code), then per-domain detail blocks.

### 2.7 — Standards Reference

Use these exact values when evaluating results.

**Emarsys Edition**

| Record | Host | Expected value |
|---|---|---|
| SPF | `<domain>` | Single TXT string: `v=spf1 include:spf.emarsys.net ~all` |
| DKIM key5 | `key5._domainkey.<domain>` | CNAME → `key5.dkim.emarsys.net` |
| DKIM key6 | `key6._domainkey.<domain>` | CNAME → `key6.dkim.emarsys.net` |
| DKIM legacy key1 | `key1._domainkey.<domain>` | TXT (presence indicates legacy setup) |
| DKIM legacy key2 | `key2._domainkey.<domain>` | TXT (presence indicates legacy setup) |
| DKIM legacy key4 | `key4._domainkey.<domain>` | TXT (presence indicates legacy setup) |
| DMARC | `_dmarc.<domain>` | Single TXT record containing `p=reject` |
| MX | `<domain>` | Present; `mx.eemms.net` = Reply Management capable |
| ReturnPath | `bounces.<domain>` | CNAME → `bounces.emarsys.net` (not checked on legacy setups) |

**Enterprise Edition — EU Cloud**

| Record | Host | Expected value |
|---|---|---|
| SPF | `<domain>` | Single TXT string: `v=spf1 include:spf.edp.sap.emarsys.net ~all` |
| DKIM edp01 | `edp01._domainkey.<domain>` | CNAME → `edp01.dkim.edp.sap.emarsys.net` |
| DKIM edp02 | `edp02._domainkey.<domain>` | CNAME → `edp02.dkim.edp.sap.emarsys.net` |
| DMARC | `_dmarc.<domain>` | Single TXT record containing `p=reject` |
| MX | `<domain>` | Present and resolving to IP (`mx.eemms.net` NOT valid) |
| ReturnPath | `bounces.<domain>` | CNAME → `bounces.edp.sap.emarsys.net` |

**Enterprise Edition — US Cloud**

| Record | Host | Expected value |
|---|---|---|
| SPF | `<domain>` | Single TXT string: `v=spf1 include:spf.us1-01.edp.cloud.sap.emarsys.net ~all` |
| DKIM edp01 | `edp01._domainkey.<domain>` | CNAME → `edp01.dkim.us1-01.edp.cloud.sap.emarsys.net` |
| DKIM edp02 | `edp02._domainkey.<domain>` | CNAME → `edp02.dkim.us1-01.edp.cloud.sap.emarsys.net` |
| DMARC | `_dmarc.<domain>` | Single TXT record containing `p=reject` |
| MX | `<domain>` | Present and resolving to IP (`mx.eemms.net` NOT valid) |
| ReturnPath | `bounces.<domain>` | CNAME → `bounces.us1-01.edp.cloud.sap.emarsys.net` |

### 2.8 — Link domain check (single domain only)

**Skip this entire step if more than one domain was checked.**

After reporting the main DNS results (Step 2.6), ask:

> "Would you like to check the link domain DNS setup as well?"

If no: end the skill run.

If yes, ask:

> "Please provide the link domain to check. (The convention is often `link.<domain>` but it
> can be different — please confirm the exact domain.)"

**Step 1 — Compute expected CNAME target:**

Take the link domain provided by the user and compute the expected CNAME target:
- Replace every `.` (dot) in the link domain with `-` (dash)
- Append `.emarsys.net` at the end

Examples:
- `link.domain.com` → `link-domain-com.emarsys.net`
- `link.testnews.migros.ch` → `link-testnews-migros-ch.emarsys.net`
- `links.newsletter.example.co.uk` → `links-newsletter-example-co-uk.emarsys.net`

**Step 2 — Run CNAME query:**

Call `query_dns` with:
- `domain`: the link domain provided by the user
- `record_type`: `CNAME`

**Step 3 — Evaluate and report:**

- **Returned CNAME starts with `suite` AND ends with `emarsys.net.`** (direct suite endpoint, skipping the intermediate) → **Incorrect ✗**
  > "✗ Link domain CNAME is incorrect.
  > Expected: `[expected target]`
  > Found: `[found value]`
  >
  > The CNAME skips the standard intermediate step and points directly to a suite endpoint. This is a non-standard configuration — the normal chain is:
  > `[link domain]` → `[expected target]` → `suite*.emarsys.net`
  >
  > While currently it may work, it is not intended. Bypassing the intermediate domain creates a direct dependency that can cause issues with routing, and future infrastructure changes."
  >
  > Do NOT proceed to Step 4 (SSL check) for this case.

- **Returned CNAME does not match computed target** (and is not a direct suite endpoint) → **Incorrect ✗**
  > "✗ Link domain CNAME is incorrect.
  > Expected: `[expected target]`
  > Found: `[found value]`"

- **NXDOMAIN** (domain does not exist) → **Not configured ✗**
  > "✗ No CNAME record found for `[link domain]`.
  > The link domain has not been configured yet."

- **No CNAME record but domain exists (`no_answer`)** → run an additional `query_dns` call with `record_type: A` before concluding.
  - **A records found** → **Cloudflare proxy detected ⚠**
    > "⚠ No CNAME record is publicly visible for `[link domain]`, but the domain resolves to IP addresses — this indicates **Cloudflare proxy mode (orange cloud)** is likely active.
    >
    > When a domain is proxied through Cloudflare, the CNAME is resolved internally and Cloudflare's own IPs are returned to external DNS queries instead of the CNAME target. The CNAME to `[expected target]` likely exists in Cloudflare's DNS settings but is not visible from outside.
    >
    > Please verify in the client's **Cloudflare dashboard** that:
    > 1. A CNAME record exists pointing to `[expected target]`
    > 2. The proxy (orange cloud) is enabled
    >
    > If confirmed, the link domain is correctly configured and no DNS changes are needed."
    >
    > Do NOT proceed to Step 4 (SSL check) for this case — Cloudflare manages SSL termination independently.
  - **No A records found** → **Not configured ✗**
    > "✗ No CNAME record found for `[link domain]`.
    > The link domain has not been configured yet."

- Returned CNAME matches the computed target (case-insensitive) → proceed to Step 3a.

**Step 3a — Check Emarsys-side provisioning:**

Immediately run an additional `query_dns` call:
- `domain`: the computed target (e.g. `na-link-bmw-com.emarsys.net`)
- `record_type`: `CNAME`

Evaluate the result:

- **Returned CNAME starts with `suite` AND ends with `emarsys.net.` or `emarsys.net.cdn.cloudflare.net.`** →
  > "✅ Link domain setup is complete and ready for use.
  > `[link domain]` → `[computed target]` → `[suite endpoint]`
  >
  > Note: In case the domain is not working as expected, please confirm whether the suite environment where the account is located matches the suite environment of the link domain endpoint."

- **No CNAME returned, or returned value does not match the `suite*` pattern** →
  > "✓ Link domain is correctly configured by the client, but configuration is not finalized on our end."

**Step 4 — SSL certificate check (only if client CNAME is correct):**

If the CNAME check in Step 3 was correct (regardless of Emarsys-side provisioning status), ask:

> "Would you like to check the SSL certificate on this link domain?"

If no: end the skill run.

If yes, provide the command for the user's OS (from Step 1.1):

> **Important:** Open a new Terminal or PowerShell window to run this command — do not use the window where the DNS server is running, as that terminal is occupied.

**Windows (PowerShell):**
```
& "$env:USERPROFILE\.joule-desktop\python-venv\Scripts\python.exe" "[skill-path]\scripts\check_ssl_cert.py" --domain <LINK_DOMAIN>
```

**macOS (Terminal):**
```
~/.joule-desktop/python-venv/bin/python "[skill-path]/scripts/check_ssl_cert.py" --domain <LINK_DOMAIN>
```

Ask the user to run the command and paste the output back.

**Relay the result:**
- If the certificate is found: report the expiration date, issuer, and days remaining; highlight
  any warnings for certificates expiring within 60 days.
- If connection fails or certificate not found: report the error and suggest checking that the
  link domain resolves correctly and that HTTPS is configured on the server.
- If a **timeout** occurs: report it and explain that timeouts usually mean the link domain
  has not yet been provisioned on the destination server — the CNAME record is correctly
  configured in DNS, but the server at the destination is not yet listening on HTTPS. The
  client should wait for the destination to be fully set up and try again later.