#!/usr/bin/env python3
"""
Check_MK local check script for AutoPatch Manager
Place this file on the Check_MK agent host under:
 - /usr/lib/check_mk_agent/local/check_autopatch_metrics.py
or make executable and put into agent local directory.

Outputs single-line Nagios-style local check result and a perfdata line.
"""
import os
import sys
import json
from urllib.request import urlopen, Request

API_URL = os.environ.get("AUTOPATCH_URL", "http://localhost:8000")
API_TOKEN = os.environ.get("AUTOPATCH_TOKEN")  # optional, Bearer token

HEADERS = {"Accept": "application/json"}
if API_TOKEN:
    HEADERS["Authorization"] = f"Bearer {API_TOKEN}"


def fetch_health():
    req = Request(f"{API_URL}/health", headers=HEADERS)
    with urlopen(req, timeout=5) as r:
        return json.load(r)


def fetch_db_health():
    req = Request(f"{API_URL}/health/db", headers=HEADERS)
    with urlopen(req, timeout=5) as r:
        return json.load(r)


def main():
    try:
        h = fetch_health()
        db = fetch_db_health()
        if h.get("status") == "ok" and db.get("db") == "ok":
            # Output: <state> <service_name> <output> | perfdata
            print("0 Autopatch_Manager OK - Health OK | uptime=1;0;0;0;0")
            sys.exit(0)
        else:
            print("2 Autopatch_Manager CRITICAL - Health/Error | uptime=0;0;0;0;0")
            sys.exit(2)
    except Exception as e:
        print(f"2 Autopatch_Manager CRITICAL - Exception: {e} | uptime=0;0;0;0;0")
        sys.exit(2)


if __name__ == '__main__':
    main()
