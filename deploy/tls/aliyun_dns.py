# -*- coding: utf-8 -*-
"""Minimal Aliyun DNS (alidns) client for certbot DNS-01 hooks.

Usage:
  aliyun_dns.py add <domain> <token>     add _acme-challenge TXT record
  aliyun_dns.py cleanup <domain> <token> remove the matching TXT record

Credentials come from ALIYUN_AK / ALIYUN_SK environment variables.
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid

ENDPOINT = "https://alidns.aliyuncs.com/"
VERSION = "2015-01-09"


def percent_encode(value: str) -> str:
    return urllib.parse.quote(str(value), safe="~").replace("+", "%20").replace("*", "%2A")


def call(action: str, **params) -> dict:
    access_key_id = os.environ["ALIYUN_AK"]
    access_key_secret = os.environ["ALIYUN_SK"]
    common = {
        "Format": "JSON",
        "Version": VERSION,
        "AccessKeyId": access_key_id,
        "SignatureMethod": "HMAC-SHA1",
        "Timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "SignatureVersion": "1.0",
        "SignatureNonce": str(uuid.uuid4()),
        "Action": action,
    }
    common.update({k: str(v) for k, v in params.items()})
    canonical = "&".join(
        f"{percent_encode(k)}={percent_encode(common[k])}" for k in sorted(common)
    )
    string_to_sign = "GET&%2F&" + percent_encode(canonical)
    digest = hmac.new(
        (access_key_secret + "&").encode(), string_to_sign.encode(), hashlib.sha1
    ).digest()
    signature = base64.b64encode(digest).decode()
    url = ENDPOINT + "?" + canonical + "&Signature=" + percent_encode(signature)
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode())


def split_domain(domain: str) -> tuple:
    """Return (rr_host_part, root_domain) assuming a two-label registered domain."""
    parts = domain.split(".")
    if len(parts) < 3:
        raise SystemExit(f"unexpected domain shape: {domain}")
    return "_acme-challenge." + ".".join(parts[:-2]), ".".join(parts[-2:])


def main() -> None:
    mode, domain = sys.argv[1], sys.argv[2]
    token = sys.argv[3] if len(sys.argv) > 3 else ""
    rr, root = split_domain(domain)
    if mode == "add":
        result = call(
            "AddDomainRecord", DomainName=root, RR=rr, Type="TXT", Value=token
        )
        print(json.dumps(result))
        time.sleep(20)  # let the TXT record propagate before certbot validates
    elif mode == "cleanup":
        listed = call(
            "DescribeSubDomainRecords",
            SubDomain=f"{rr}.{root}",
            Type="TXT",
        )
        for record in listed.get("DomainRecords", {}).get("Record", []):
            if record.get("Value") == token:
                call("DeleteDomainRecord", RecordId=record["RecordId"])
                print(f"removed {record['RecordId']}")
    else:
        raise SystemExit(f"unknown mode: {mode}")


if __name__ == "__main__":
    main()
