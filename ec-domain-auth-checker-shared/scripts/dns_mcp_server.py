#!/usr/bin/env python3
"""
SAP Engagement Cloud — DNS Lookup MCP Server
Provides DNS query capabilities to Joule via the Model Context Protocol.

Requirements:
  pip3 install --only-binary :all: "mcp<2" dnspython

Run (Windows PowerShell):
  & "$env:USERPROFILE\.joule-desktop\python-venv\Scripts\python.exe" dns_mcp_server.py

Then register in Joule:
  Name:      DNS Lookup
  URL:       http://localhost:8000/sse
  Transport: SSE
  Auth:      None
"""

import json

try:
    import dns.resolver
    import dns.exception
except ImportError:
    print("ERROR: 'dnspython' package is not installed.")
    print("Run: pip3 install --only-binary :all: dnspython")
    raise

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    print("ERROR: 'mcp' package is not installed or is the wrong version.")
    print("Run: pip3 install --only-binary :all: \"mcp<2\"")
    raise


mcp = FastMCP("DNS Lookup")


@mcp.tool()
def query_dns(domain: str, record_type: str) -> str:
    """
    Query DNS records for a domain.

    Args:
        domain: The domain to query (e.g. 'example.com', 'key5._domainkey.example.com')
        record_type: DNS record type — TXT, CNAME, MX, A, AAAA, NS, PTR, etc.

    Returns:
        JSON string with status, record list, and count — or an error description.
    """
    try:
        resolver = dns.resolver.Resolver()
        resolver.timeout = 10
        resolver.lifetime = 15

        answers = resolver.resolve(domain, record_type)
        records = [str(rdata) for rdata in answers]

        return json.dumps({
            "domain": domain,
            "record_type": record_type,
            "status": "ok",
            "count": len(records),
            "records": records
        })

    except dns.resolver.NXDOMAIN:
        return json.dumps({
            "domain": domain,
            "record_type": record_type,
            "status": "nxdomain",
            "count": 0,
            "records": [],
            "error": "Domain does not exist (NXDOMAIN)"
        })

    except dns.resolver.NoAnswer:
        return json.dumps({
            "domain": domain,
            "record_type": record_type,
            "status": "no_answer",
            "count": 0,
            "records": [],
            "error": f"No {record_type} records found for this domain"
        })

    except dns.exception.Timeout:
        return json.dumps({
            "domain": domain,
            "record_type": record_type,
            "status": "timeout",
            "count": 0,
            "records": [],
            "error": "DNS query timed out"
        })

    except dns.resolver.NoNameservers:
        return json.dumps({
            "domain": domain,
            "record_type": record_type,
            "status": "no_nameservers",
            "count": 0,
            "records": [],
            "error": "No nameservers available for this domain"
        })

    except Exception as e:
        return json.dumps({
            "domain": domain,
            "record_type": record_type,
            "status": "error",
            "count": 0,
            "records": [],
            "error": str(e)
        })


if __name__ == "__main__":
    print("=" * 52)
    print("  SAP EC Domain Auth Checker — DNS MCP Server")
    print("=" * 52)
    print()
    print("  Endpoint : http://localhost:8000/sse")
    print("  Transport: SSE")
    print()
    print("  Keep this window open while using Joule.")
    print("  Press Ctrl+C to stop.")
    print()
    mcp.run(transport="sse")
