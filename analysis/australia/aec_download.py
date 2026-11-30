"""
Download the AEC files that aec_senate.py reads, discovering every URL from the AEC's own HTML:
the results index (https://results.aec.gov.au/) → each federal election's landing page → its
Senate and House CSV downloads menus → the files linked there. Nothing below names an election
event ID or a file URL; the patterns only pick which discovered links to keep.

Usage: python3 -I analysis/australia/aec_download.py <out_dir> [--years 2016 2019 2022 2025]

Writes <out_dir>/<year>/<file> and <out_dir>/manifest.json (year → event ID, role → URL and local
path, plus every page fetched). Downloads are skipped when the local file already exists.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

INDEX = "https://results.aec.gov.au/"
UA = {"User-Agent": "Mozilla/5.0 (research script)"}

# role → regex on the href (basename) of a link found on a downloads menu. {eid} is the event ID
# discovered from the index; {st} captures a state code.
SENATE_ROLES = {
    "senate_candidates": r"Downloads/SenateCandidatesDownload-{eid}\.csv$",
    "senate_fp_state_group": r"Downloads/SenateFirstPrefsByStateByGroupByVoteTypeDownload-{eid}\.csv$",
    "senate_fp_state_candidate": r"Downloads/SenateFirstPrefsByStateByVoteTypeDownload-{eid}\.csv$",
    "senate_informal_state": r"Downloads/SenateInformalByStateDownload-{eid}\.csv$",
    "senate_elected": r"Downloads/SenateSenatorsElectedDownload-{eid}\.csv$",
}
SENATE_PER_STATE = r"External/aec-senate-formalpreferences-{eid}-(?P<st>[A-Z]+)\.zip$"
HOUSE_ROLES = {
    "house_candidates": r"Downloads/HouseCandidatesDownload-{eid}\.csv$",
    "house_fp_candidate": r"Downloads/HouseFirstPrefsByCandidateByVoteTypeDownload-{eid}\.csv$",
    "house_elected": r"Downloads/HouseMembersElectedDownload-{eid}\.csv$",
}


def fetch(url: str, dest: Path | None = None, tries: int = 4) -> bytes | None:
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                if dest is None:
                    return r.read()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                tmp.rename(dest)
                return None
        except Exception as e:  # network hiccups: retry with backoff, then fail loudly
            if k == tries - 1:
                raise RuntimeError(f"Failed to fetch {url}: {e}") from e
            time.sleep(2 ** k)


def links(url: str, pages: list[str]) -> list[tuple[str, str]]:
    html = fetch(url)
    pages.append(url)
    soup = BeautifulSoup(html, "html.parser")
    return [(a.get_text(" ", strip=True), urljoin(url, a["href"])) for a in soup.find_all("a", href=True)]


def one(found: list[tuple[str, str]], pattern: str, what: str, page: str) -> str:
    hits = sorted({u for _, u in found if re.search(pattern, u)})
    if len(hits) != 1:
        raise RuntimeError(f"Expected exactly one link for {what} on {page} matching /{pattern}/, found {hits}")
    return hits[0]


def discover(years: list[int]) -> dict:
    pages: list[str] = []
    idx = links(INDEX, pages)
    elections = {}
    for text, url in idx:
        m = re.fullmatch(r"(\d{4}) federal election", text)
        if m and url.startswith("http") and int(m.group(1)) in years:
            em = re.search(r"results\.aec\.gov\.au/(\d+)/", url)
            if not em:
                raise RuntimeError(f"Cannot read an event ID from {url}")
            elections[int(m.group(1))] = {"eventId": em.group(1), "landing": url}
    missing = set(years) - set(elections)
    if missing:
        raise RuntimeError(f"Results index has no federal election link for {sorted(missing)}")

    for year, e in sorted(elections.items()):
        eid = e["eventId"]
        land = links(e["landing"], pages)
        smenu = one(land, rf"SenateDownloadsMenu-{eid}-Csv\.htm$", "Senate downloads menu", e["landing"])
        hmenu = one(land, rf"HouseDownloadsMenu-{eid}-Csv\.htm$", "House downloads menu", e["landing"])
        s_links, h_links = links(smenu, pages), links(hmenu, pages)
        files = {}
        for role, pat in SENATE_ROLES.items():
            files[role] = one(s_links, pat.format(eid=eid), role, smenu)
        for role, pat in HOUSE_ROLES.items():
            files[role] = one(h_links, pat.format(eid=eid), role, hmenu)
        prefs = {}
        for _, u in s_links:
            m = re.search(SENATE_PER_STATE.format(eid=eid), u)
            if m:
                prefs[m.group("st")] = u
        if len(prefs) < 8:
            raise RuntimeError(f"{year}: expected formal-preference zips for 8 states/territories on {smenu}, found {sorted(prefs)}")
        e.update(senateMenu=smenu, houseMenu=hmenu, files=files, formalPreferences=prefs)
    return {"elections": elections, "pages": pages}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--years", type=int, nargs="+", default=[2016, 2019, 2022, 2025])
    a = ap.parse_args(argv)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    man = discover(a.years)
    for year, e in sorted(man["elections"].items()):
        d = a.out_dir / str(year)
        d.mkdir(exist_ok=True)
        local = {}
        todo = list(e["files"].items()) + [(f"prefs_{st}", u) for st, u in sorted(e["formalPreferences"].items())]
        for role, url in todo:
            dest = d / url.rsplit("/", 1)[1]
            if not dest.exists():
                print(f"[{year}] {role}: {url}", flush=True)
                fetch(url, dest)
            local[role] = str(dest.relative_to(a.out_dir))
        e["local"] = local
    man["retrieved"] = time.strftime("%Y-%m-%d")
    (a.out_dir / "manifest.json").write_text(json.dumps(man, indent=1))
    print("manifest:", a.out_dir / "manifest.json")


if __name__ == "__main__":
    sys.exit(main())
