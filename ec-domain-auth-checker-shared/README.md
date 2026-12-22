# SAP Engagement Cloud — Domain Authentication Checker

**Skill for Joule Work Desktop** | Version 1.9.1 | Author: Vytis Marciulionis

A Joule skill that performs live DNS-based email authentication checks for SAP Engagement Cloud (Emarsys Edition and Enterprise Edition) sending domains. It queries DNS records in real time and evaluates them against SAP EC standards, flagging correct, legacy, custom, and invalid configurations.

---

## What It Does

- Checks **SPF, DKIM, DMARC, MX, ReturnPath, NS, and SOA** records against SAP Engagement Cloud standards
- Supports **Emarsys Edition** and **Enterprise Edition** (EU and US cloud)
- Classifies each domain into one of four outcomes: ✅ correct, ⚠ legacy, ⚠ custom, or ✗ invalid
- Runs **bulk checks** across multiple domains in a single session (batched in groups of 25)
- Checks **link domain CNAME** configuration and verifies Emarsys-side provisioning status
- Verifies **SSL certificates** on link domains
- Detects **Emarsys DNS delegation** (NS records) and flags domains managed internally
- Detects **Cloudflare split-brain DNS** caused by orange cloud proxy misconfiguration on the sending domain
- Detects **Cloudflare orange cloud on link domains** (CNAME hidden behind proxy)
- Flags **direct suite endpoint** misconfiguration on link domains (skipped intermediate CNAME)

---

## Prerequisites

### 1. Python 3.9 or newer

The bundled DNS server is written in Python and requires a modern runtime.

- Check your version: `python --version`
- Download if needed: https://www.python.org/downloads/

### 2. Two Python packages

Install into the Joule Python environment:

```
pip install --only-binary :all: "mcp<2" dnspython
```

> **Important:** The `mcp` package must be pinned to v1 (`mcp<2`). mcp 2.x removed the FastMCP API used by the DNS server and will cause an `ImportError` on startup.

### 3. A running DNS MCP server

The skill includes a local DNS server script (`scripts/dns_mcp_server.py`) that acts as a bridge between Joule and the DNS system.

**Windows (PowerShell):**
```powershell
& "$env:USERPROFILE\.joule-desktop\python-venv\Scripts\python.exe" "[skill-path]\scripts\dns_mcp_server.py"
```

**macOS (Terminal):**
```bash
~/.joule-desktop/python-venv/bin/python "[skill-path]/scripts/dns_mcp_server.py"
```

Replace `[skill-path]` with the full path to this skill's directory (visible in Joule → Extensions → Skills → View Files).

> Keep this terminal window open while using the skill. The server stops when the window is closed.

### 4. A registered MCP connector

1. Copy the URL: `http://localhost:8000/sse`
2. In Joule: **Extensions → Connectors → Add new connector**
3. Name it (e.g. `DNS Lookup`) and paste the URL
4. Click Save and return to chat

---

## Setup Verification

After completing setup, ask Joule to verify the connection. It will run a test DNS query against `google.com`. A successful result confirms the full setup is working.

---

## Usage

Once set up, trigger the skill by saying things like:

- `"check domain authentication for newsletter.example.com"`
- `"emarsys domain check newsletter.example.com"`
- `"enterprise EU domain check mkt.example.com"`
- `"bulk domain check"` (then provide a list)
- `"check link domain link.example.com"`
- `"run a DNS check on these domains: ..."`

The skill will ask for the edition (Emarsys or Enterprise) and region (EU or US) if not specified.

---

## Outcome Codes

| Code | Meaning |
|------|---------|
| **a** | ✅ All records match the current standard — ready for use |
| **b** | ⚠ Authentication is using legacy records — functional but should be updated |
| **c** | ⚠ Custom settings detected — DKIM correct but non-standard SPF macro or DMARC p=quarantine |
| **d** | ✗ Domain authentication is invalid — one or more records are missing or broken |

---

## DNS Standards Reference

### Emarsys Edition

| Record | Expected value |
|--------|---------------|
| SPF | `v=spf1 include:spf.emarsys.net ~all` |
| DKIM key5 | CNAME → `key5.dkim.emarsys.net` |
| DKIM key6 | CNAME → `key6.dkim.emarsys.net` |
| DMARC | Single TXT record with `p=reject` |
| MX | Present; `mx.eemms.net` = Reply Management capable |
| ReturnPath | `bounces.<domain>` CNAME → `bounces.emarsys.net` |

### Enterprise Edition — EU Cloud

| Record | Expected value |
|--------|---------------|
| SPF | `v=spf1 include:spf.edp.sap.emarsys.net ~all` |
| DKIM edp01 | CNAME → `edp01.dkim.edp.sap.emarsys.net` |
| DKIM edp02 | CNAME → `edp02.dkim.edp.sap.emarsys.net` |
| DMARC | Single TXT record with `p=reject` |
| MX | Present, resolving to IP (`mx.eemms.net` NOT valid) |
| ReturnPath | `bounces.<domain>` CNAME → `bounces.edp.sap.emarsys.net` |

### Enterprise Edition — US Cloud

| Record | Expected value |
|--------|---------------|
| SPF | `v=spf1 include:spf.us1-01.edp.cloud.sap.emarsys.net ~all` |
| DKIM edp01 | CNAME → `edp01.dkim.us1-01.edp.cloud.sap.emarsys.net` |
| DKIM edp02 | CNAME → `edp02.dkim.us1-01.edp.cloud.sap.emarsys.net` |
| DMARC | Single TXT record with `p=reject` |
| MX | Present, resolving to IP (`mx.eemms.net` NOT valid) |
| ReturnPath | `bounces.<domain>` CNAME → `bounces.us1-01.edp.cloud.sap.emarsys.net` |

---

## Special Detection Rules

### Legacy DKIM fallback
If current DKIM selectors (key5/key6 or edp01/edp02) are not found, the skill automatically checks for legacy TXT selectors (key1, key2, key4).

### Emarsys DNS delegation
If the domain's NS records include Emarsys nameservers (`ns1–4.emarsys.net`), a warning is shown. DNS changes must be made within Emarsys, not at the registrar.

### Cloudflare split-brain DNS
Compares the SOA MNAME against NS records. A mismatch indicates two competing DNS zones are active, typically caused by Cloudflare's orange cloud (proxy) being enabled on the sending domain. This affects all record types (SPF, DKIM, MX, DMARC) intermittently.

### Link domain checks (single domain only)
After the main DNS check, the skill offers to check the associated link domain:
- Verifies the CNAME points to the correct intermediate target (`link-domain-com.emarsys.net`)
- Checks Emarsys-side provisioning (suite endpoint resolution)
- Detects Cloudflare proxy mode (orange cloud hiding the CNAME)
- Flags direct suite endpoint misconfiguration (skipped intermediate step)
- Optionally verifies the SSL certificate via a local script

---

## SSL Certificate Check

For link domains with a correct CNAME, the skill can verify the SSL certificate by running a bundled helper script locally. The script is located at `scripts/check_ssl_cert.py`.

**Windows:**
```powershell
& "$env:USERPROFILE\.joule-desktop\python-venv\Scripts\python.exe" "[skill-path]\scripts\check_ssl_cert.py" --domain <LINK_DOMAIN>
```

**macOS:**
```bash
~/.joule-desktop/python-venv/bin/python "[skill-path]/scripts/check_ssl_cert.py" --domain <LINK_DOMAIN>
```

Run this in a **separate** terminal window (not the one running the DNS server). Paste the output back into Joule and the skill will interpret the result.

---

## Notes

- This is the **shareable version** — test email send functionality is not included.
- The DNS server must be running before each session. It stops when the terminal window is closed.
- Bulk checks over 25 domains are automatically batched to avoid DNS rate limiting.
- The skill performs a point-in-time DNS snapshot. TTL caching at resolvers may occasionally affect results for recently changed records.

---

## Version History

| Version | Changes |
|---------|---------|
| 1.9.1 | Added direct suite endpoint detection for link domains |
| 1.9.0 | Added SOA query and Cloudflare split-brain DNS detection |
| 1.8.0 | Added Cloudflare orange cloud detection for link domains (no_answer + A records) |
| 1.7.0 | Initial shareable release |
