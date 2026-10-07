"""Step 1 — download the public, licensed source files into data/raw/ (git-ignored).

    SEC_USER_AGENT="Samyama.ai <name>@samyama.ai" python -m etl.download_data
    SEC_USER_AGENT=... python -m etl.download_data --refresh     # fetch everything again

SEC blocks requests without a company name and contact email in the User-Agent. The address is
read from the environment so it is never committed. Sources that cannot be licensed are never
downloaded — etl.synthetic generates them.
"""
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
GROUP_LEI = "5493002N1IVX6KHGYO08"
SEC_FILES = {
    "sec/2026q1_ncen.zip": "https://www.sec.gov/files/dera/data/form-n-cen-data-sets/2026q1_ncen.zip",
    "sec/2026q2_ncen.zip": "https://www.sec.gov/files/dera/data/form-n-cen-data-sets/2026q2_ncen.zip",
    "sec/2026q2_nport.zip": "https://www.sec.gov/files/dera/data/form-n-port-data-sets/2026q2_nport.zip",
}
MIC_URL = "https://www.iso20022.org/sites/default/files/ISO10383_MIC/ISO10383_MIC.csv"
ISIN_LEI_URL = "https://mapping.gleif.org/api/v2/isin-lei/latest/download"      # GLEIF, CC0, daily
# The market maker's group (GLEIF). Two of its entities are not linked to the group in GLEIF (their parent
# has no LEI) but are registered under the group's name with the SEC — fetched by LEI so they are in the graph.
EXTRA_LEIS = ["54930037TBFYG2SCBF25",      # the group's options broker-dealer
              "549300HXJLXCPDWAH070"]      # the group's execution-services broker-dealer
REFRESH = "--refresh" in sys.argv
DOWNLOAD_TIMEOUT_S = 900      # the N-PORT zip is several hundred MB
GLEIF_TIMEOUT_S = 60
GLEIF_PAUSE_S = 1.05          # GLEIF allows 60 requests per minute
RETRY_BACKOFF_S = 10          # wait 10 s, 20 s, 30 s between GLEIF retries
SEC_PAUSE_S = 0.5             # SEC asks for under 10 requests per second
HAVE_MIN_BYTES = 10_000       # a smaller file on disk is a failed download, fetched again


def fetch(url, dest, ua):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > HAVE_MIN_BYTES and not REFRESH:
        print(f"  have  {dest.relative_to(RAW)} ({dest.stat().st_size:,} bytes)"); return
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=DOWNLOAD_TIMEOUT_S) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20): f.write(chunk)
    print(f"  got   {dest.relative_to(RAW)} ({dest.stat().st_size:,} bytes)")


def gleif(path, tries=4):
    """GLEIF API (60 requests/minute). Retries timeouts and 429s with back-off; a 404 is raised at once."""
    req = urllib.request.Request("https://api.gleif.org/api/v1/" + path, headers={"Accept": "application/vnd.api+json"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=GLEIF_TIMEOUT_S) as r: return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == tries - 1: raise
        except (TimeoutError, urllib.error.URLError):
            if i == tries - 1: raise
        time.sleep(RETRY_BACKOFF_S * (i + 1))


def gleif_or_none(path):
    """The record's data, or None when GLEIF has none (404) or does not answer after retries."""
    try: return gleif(path)["data"]
    except (urllib.error.URLError, TimeoutError, KeyError): return None


def group_tree():
    """The group, every entity GLEIF puts under it, the EXTRA_LEIS, each one's direct parent,
    and — where there is no parent — GLEIF's reason (parent has no LEI, or is not public). CC0."""
    dest = RAW / "gleif" / "group_tree.json"
    if dest.exists() and "parent_exception" in json.loads(dest.read_text()) and not REFRESH:
        print(f"  have  {dest.relative_to(RAW)}"); return
    group = gleif(f"lei-records/{GROUP_LEI}")["data"]
    kids = gleif(f"lei-records/{GROUP_LEI}/ultimate-children?page[size]=200")["data"]
    extras = [gleif(f"lei-records/{lei}")["data"] for lei in EXTRA_LEIS]
    parents, exceptions = {}, {}
    for rec in kids + extras:
        time.sleep(GLEIF_PAUSE_S)
        p = gleif_or_none(f"lei-records/{rec['id']}/direct-parent")
        parents[rec["id"]] = p["id"] if p else None
        if not p:
            time.sleep(GLEIF_PAUSE_S)
            e = gleif_or_none(f"lei-records/{rec['id']}/direct-parent-reporting-exception")
            exceptions[rec["id"]] = e["attributes"]["reason"] if e else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"records": [group] + kids + extras, "direct_parent": parents,
                                "parent_exception": exceptions, "extra_leis": EXTRA_LEIS,
                                "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1))
    print(f"  got   {dest.relative_to(RAW)} ({len(kids) + len(extras) + 1} entities)")


def main():
    ua = os.environ.get("SEC_USER_AGENT", "")
    if "@" not in ua:
        sys.exit('Set SEC_USER_AGENT="Samyama.ai <name>@samyama.ai" — SEC blocks requests without a contact.')
    fetch(MIC_URL, RAW / "mic" / "ISO10383_MIC.csv", "Samyama.ai research")
    group_tree()
    fetch(ISIN_LEI_URL, RAW / "gleif" / "isin_lei.zip", "Samyama.ai research")
    for rel, url in SEC_FILES.items():
        fetch(url, RAW / rel, ua); time.sleep(SEC_PAUSE_S)


if __name__ == "__main__":
    main()
