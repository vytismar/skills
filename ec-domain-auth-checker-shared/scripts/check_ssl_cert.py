#!/usr/bin/env python3
"""
SAP Engagement Cloud — SSL Certificate Checker
Checks the SSL certificate on a link domain and returns the expiration date and issuer.
Uses only Python standard library (ssl, socket) — no additional packages required.

Usage (Windows PowerShell):
  & "$env:USERPROFILE\.joule-desktop\python-venv\Scripts\python.exe" check_ssl_cert.py --domain <link_domain>

Usage (macOS Terminal):
  ~/.joule-desktop/python-venv/bin/python check_ssl_cert.py --domain <link_domain>

Example:
  ... check_ssl_cert.py --domain link.example.com
"""

import argparse
import ssl
import socket
import sys
from datetime import datetime, timezone


def check_ssl_cert(domain, port=443, timeout=5):
    context = ssl.create_default_context()

    print(f"  Connecting to {domain}:{port} ...")
    try:
        with socket.create_connection((domain, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()

                not_after = cert.get("notAfter")
                if not not_after:
                    print("  \u2717 Could not read certificate expiration date.")
                    sys.exit(1)

                expiry_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(
                    tzinfo=timezone.utc
                )
                now = datetime.now(tz=timezone.utc)
                days_remaining = (expiry_dt - now).days

                subject = dict(x[0] for x in cert.get("subject", []))
                issued_to = subject.get("commonName", "unknown")

                issuer = dict(x[0] for x in cert.get("issuer", []))
                issued_by = issuer.get("organizationName") or issuer.get("commonName", "unknown")

                san_list = []
                for san_type, san_value in cert.get("subjectAltName", []):
                    if san_type == "DNS":
                        san_list.append(san_value)

                print()
                print(f"  \u2713 SSL certificate found on {domain}")
                print(f"  Issued to     : {issued_to}")
                print(f"  Issued by     : {issued_by}")
                if san_list:
                    print(f"  SANs          : {', '.join(san_list[:5])}"
                          + (f" (+{len(san_list)-5} more)" if len(san_list) > 5 else ""))
                print(f"  Expires       : {expiry_dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
                print(f"  Days remaining: {days_remaining}")
                print()

                if days_remaining < 0:
                    print("  \u2717 CERTIFICATE HAS EXPIRED.")
                elif days_remaining <= 30:
                    print(f"  \u26a0  WARNING: Certificate expires in {days_remaining} days \u2014 renew urgently.")
                elif days_remaining <= 60:
                    print(f"  \u26a0  Note: Certificate expires in {days_remaining} days \u2014 consider renewing soon.")
                else:
                    print(f"  \u2713 Certificate is valid for {days_remaining} more days.")
                print()

    except ssl.SSLCertVerificationError as exc:
        print()
        print(f"  \u2717 SSL certificate verification failed: {exc}")
        print("  The certificate may be self-signed, expired, or the domain may not match.")
        sys.exit(1)

    except ssl.SSLError as exc:
        print()
        print(f"  \u2717 SSL error: {exc}")
        sys.exit(1)

    except socket.timeout:
        print()
        print(f"  \u2717 Connection timed out after 5 seconds connecting to {domain}:{port}")
        print("  This usually means the link domain has not yet been provisioned on")
        print("  the destination server. The CNAME record may be correctly configured")
        print("  in DNS, but the server at the destination is not yet listening on HTTPS.")
        print("  Wait for the destination to be fully set up and try again later.")
        sys.exit(1)

    except socket.gaierror as exc:
        print()
        print(f"  \u2717 DNS lookup failed for {domain}: {exc}")
        print("  Verify the link domain CNAME is correctly configured.")
        sys.exit(1)

    except OSError as exc:
        print()
        print(f"  \u2717 Connection failed: {exc}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Check the SSL certificate on an Emarsys link domain."
    )
    parser.add_argument(
        "--domain", required=True,
        help="Link domain to check, e.g. link.example.com"
    )
    parser.add_argument(
        "--port", type=int, default=443,
        help="HTTPS port (default: 443)"
    )
    args = parser.parse_args()

    print()
    print("=" * 52)
    print("  SAP EC Domain Auth Checker \u2014 SSL Certificate")
    print("=" * 52)
    print()
    print(f"  Domain : {args.domain}")
    print(f"  Port   : {args.port}")
    print()

    check_ssl_cert(args.domain, args.port)


if __name__ == "__main__":
    main()
