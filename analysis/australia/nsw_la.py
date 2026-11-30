"""
IRV vs Condorcet on real NSW Legislative Assembly ballots, 2015, 2019 and 2023 state general elections.

Source: NSW Electoral Commission virtual tally rooms (VTR). Every URL is discovered by parsing
NSWEC pages, starting from the state election results index; nothing below names a data file.
  results index → "<year>-nsw-state-election-results" page → "Virtual Tally Room" link
  → VTR "Legislative Assembly" page → per-district "LA PREF" page → "LA Preferences" zip
  → per-district "LA FP" page (published first preferences, used for validation)
  → "elected" page (the declared member per district)

Each zip holds one tab-separated file, one row per (ballot paper, candidate marked), with columns
District, PollingPlaceName, BPNumber, Formality, CandidateName, PrefMarking, PrefCounted. Columns
are read by name. Formal ballots are those NSWEC coded "Formal"; their ranking is NSWEC's
PrefCounted sequence (1..k), which already applies the LA formality rules: a lone tick or cross
counts as 1, and counting stops at a skipped or repeated number. Informal ballots (including blank
papers) are dropped. A 1-only ballot is formal and exhausts after its first preference.

Usage:
  python3 -I analysis/australia/nsw_la.py --raw-dir data/raw/irv_real/nsw \
      --out data/outputs/irv_condorcet/nsw_la.json
Downloads are cached in --raw-dir; a rerun reuses them. Seeded: completion uses
np.random.default_rng([42, year, seat_index]) with seat_index the district's position in the
alphabetical district list of that election.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rcv_measures import SEED, aggregate, complete_by_resampling, contest_record, rank_matrix  # noqa: E402

RESULTS_INDEX = "https://elections.nsw.gov.au/elections/past-results/state-election-results"
REQUIRED_COLUMNS = ["District", "PollingPlaceName", "BPNumber", "Formality", "CandidateName",
                    "PrefMarking", "PrefCounted"]
USER_AGENT = "Mozilla/5.0 (compatible; research-script)"


class StructureError(RuntimeError):
    pass


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


class Fetcher:
    def __init__(self, raw_dir: Path, delay: float = 0.15):
        self.raw_dir = raw_dir
        self.delay = delay
        self.sources: list[str] = []
        self.dates: set[str] = set()

    def _path(self, url: str, sub: str) -> Path:
        p = urllib.parse.urlsplit(url)
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", (p.netloc + p.path).strip("/"))
        return self.raw_dir / sub / name

    def get(self, url: str, sub: str) -> bytes:
        if url not in self.sources:
            self.sources.append(url)
        dest = self._path(url, sub)
        if dest.exists() and dest.stat().st_size > 0:
            self.dates.add(datetime.fromtimestamp(dest.stat().st_mtime).date().isoformat())
            return dest.read_bytes()
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                break
            except Exception as e:  # network hiccup: retry, then fail loudly
                if attempt == 3:
                    raise StructureError(f"could not fetch {url}: {e}") from e
                time.sleep(2 * (attempt + 1))
        dest.write_bytes(data)
        self.dates.add(date.today().isoformat())
        time.sleep(self.delay)
        return data

    def soup(self, url: str, sub: str) -> BeautifulSoup:
        return BeautifulSoup(self.get(url, sub).decode("utf-8", errors="replace"), "html.parser")


def abs_url(base: str, href: str) -> str:
    u = urllib.parse.urlsplit(urllib.parse.urljoin(base, href.strip()))
    path = urllib.parse.quote(urllib.parse.unquote(u.path), safe="/")
    return urllib.parse.urlunsplit((u.scheme, u.netloc, path, u.query, ""))


def anchors(soup: BeautifulSoup, base: str):
    for a in soup.find_all("a", href=True):
        yield norm(a.get_text(" ")), abs_url(base, a["href"])


# ── discovery ────────────────────────────────────────────────────────────────────────────────

def discover_election(f: Fetcher, year: int) -> dict:
    idx = f.soup(RESULTS_INDEX, "pages")
    pages = sorted({u for _, u in anchors(idx, RESULTS_INDEX)
                    if re.search(rf"/{year}-nsw-state-election-results/?$", u)})
    if len(pages) != 1:
        raise StructureError(f"{year}: expected one results page linked from {RESULTS_INDEX}, found {pages}")
    year_page = pages[0]
    ys = f.soup(year_page, "pages")
    vtrs = sorted({u for t, u in anchors(ys, year_page) if "virtual tally room" in t.lower()})
    vtr = None
    for u in vtrs:
        if f"NSW STATE ELECTION RESULTS {year}" in norm(f.soup(u, f"{year}/pages").get_text(" ")).upper():
            vtr = u
            break
    if vtr is None:
        raise StructureError(f"{year}: no 'Virtual Tally Room' link on {year_page} leads to a page "
                             f"titled 'NSW STATE ELECTION RESULTS {year}' (links: {vtrs})")
    vs = f.soup(vtr, f"{year}/pages")
    la = [u for t, u in anchors(vs, vtr) if t.lower() == "legislative assembly"]
    if not la:
        raise StructureError(f"{year}: no 'Legislative Assembly' link on {vtr}")
    la_page = la[0]
    ls = f.soup(la_page, f"{year}/pages")

    districts: dict[str, dict] = {}
    elected_pages = []
    for t, u in anchors(ls, la_page):
        kind = {"la pref": "pref", "la fp": "fp"}.get(t.lower())
        if kind:
            segs = urllib.parse.urlsplit(u).path.split("/")
            low = [s.lower() for s in segs]
            if "la" not in low or low.index("la") + 1 >= len(segs):
                raise StructureError(f"{year}: cannot read a district from LA link {u}")
            slug = low[low.index("la") + 1]
            districts.setdefault(slug, {})[kind] = u
        elif "elected" in t.lower() and "/state/" in u.lower():
            elected_pages.append(u)
    if not districts:
        raise StructureError(f"{year}: no 'LA PREF' links on {la_page}")
    missing = [s for s, d in districts.items() if set(d) != {"pref", "fp"}]
    if missing:
        raise StructureError(f"{year}: districts without both LA PREF and LA FP links: {missing}")
    if len(set(elected_pages)) != 1:
        raise StructureError(f"{year}: expected one elected-candidates link on {la_page}, found {elected_pages}")
    return {"year": year, "vtr": vtr, "la_page": la_page, "elected": elected_pages[0], "districts": districts}


def find_zip(f: Fetcher, year: int, pref_page: str) -> str:
    s = f.soup(pref_page, f"{year}/pages")
    zips = sorted({u for t, u in anchors(s, pref_page)
                   if t.lower() == "la preferences" and urllib.parse.urlsplit(u).path.lower().endswith(".zip")})
    if len(zips) != 1:
        raise StructureError(f"{year}: expected one 'LA Preferences' zip on {pref_page}, found {zips}")
    return zips[0]


# ── NSWEC published results ──────────────────────────────────────────────────────────────────

def table_rows(t) -> list[list[str]]:
    return [[norm(c.get_text(" ")) for c in r.find_all(["td", "th"])] for r in t.find_all("tr")]


def to_int(s: str) -> int:
    s = s.replace(",", "").strip()
    if not re.fullmatch(r"\d+", s):
        raise StructureError(f"expected an integer, got {s!r}")
    return int(s)


def parse_elected(f: Fetcher, year: int, url: str) -> dict[str, str]:
    s = f.soup(url, f"{year}/pages")
    for t in s.find_all("table"):
        rows = table_rows(t)
        if not rows:
            continue
        head = [h.lower() for h in rows[0]]
        if "district" in head and "candidate" in head:
            di, ci = head.index("district"), head.index("candidate")
            return {r[di]: r[ci] for r in rows[1:] if len(r) > max(di, ci) and r[di] and r[ci]}
    raise StructureError(f"{year}: no table with District and Candidate columns on {url}")


def parse_fp_summary(f: Fetcher, year: int, url: str) -> dict:
    s = f.soup(url, f"{year}/pages")
    m = re.search(r"State Electoral District of ([^\n]+?)\s*$", "\n".join(
        norm(h.get_text(" ")) for h in s.find_all(["h1", "h2", "h3", "h4"])), re.M)
    district = m.group(1) if m else None
    fp, formal, informal, total = {}, None, None, None
    for t in s.find_all("table"):
        rows = table_rows(t)
        if not rows:
            continue
        head = [h.lower() for h in rows[0]]
        if head[:1] == ["candidate"] and "formal votes" in head:
            vi = head.index("formal votes")
            for r in rows[1:]:
                if r[0].upper() == "TOTAL FORMAL VOTES":
                    formal = to_int(r[vi])
                elif r[0]:
                    fp[r[0]] = to_int(r[vi])
        elif "total formal" in head and "informal" in head:
            ti = next(i for i, h in enumerate(head) if h.replace(" ", "").startswith("totalvotes"))
            fi, ii = head.index("total formal"), head.index("informal")
            tot = [r for r in rows if r and r[0].lower().replace(" ", "") == "totalvotes/ballotpapers"]
            if len(tot) != 1:
                raise StructureError(f"{year}: expected one 'Total Votes / Ballot Papers' row on {url}")
            formal_v, informal, total = to_int(tot[0][fi]), to_int(tot[0][ii]), to_int(tot[0][ti])
            if formal is not None and formal_v != formal:
                raise StructureError(f"{year}: {url} disagrees with itself on total formal")
    if not fp or formal is None or informal is None:
        raise StructureError(f"{year}: could not read first preferences and totals from {url}")
    return {"district": district, "fp": fp, "formal": formal, "informal": informal, "total": total}


# ── ballot file ──────────────────────────────────────────────────────────────────────────────

def read_ballots(data: bytes, label: str) -> dict:
    z = zipfile.ZipFile(io.BytesIO(data))
    names = [n for n in z.namelist() if not n.endswith("/")]
    if len(names) != 1:
        raise StructureError(f"{label}: expected one file in the zip, found {names}")
    raw = z.read(names[0])
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    df = pd.read_csv(io.StringIO(text), sep="\t", dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    if not set(REQUIRED_COLUMNS) <= set(df.columns):
        raise StructureError(f"{label}: columns {list(df.columns)} lack {sorted(set(REQUIRED_COLUMNS) - set(df.columns))}")
    for c in REQUIRED_COLUMNS:
        df[c] = df[c].str.strip()
    districts = df["District"].unique()
    if len(districts) != 1:
        raise StructureError(f"{label}: expected one District, found {list(districts)}")
    bad_form = set(df["Formality"]) - {"Formal", "Informal"}
    if bad_form:
        raise StructureError(f"{label}: unexpected Formality values {bad_form}")

    key = df["PollingPlaceName"] + "\x1f" + df["BPNumber"]
    bcode, bkeys = pd.factorize(key)
    form_per_ballot = df.groupby(bcode)["Formality"].nunique()
    if (form_per_ballot > 1).any():
        raise StructureError(f"{label}: {int((form_per_ballot > 1).sum())} ballots carry both Formal and Informal rows")
    is_formal = (df["Formality"] == "Formal").to_numpy()
    formal_ballots = np.unique(bcode[is_formal])
    informal_ballots = np.setdiff1d(np.unique(bcode), formal_ballots)

    counted = df["PrefCounted"] != ""
    if (counted & ~pd.Series(is_formal, index=df.index)).any():
        raise StructureError(f"{label}: informal ballots carry counted preferences")
    marked = df["CandidateName"] != ""
    dup = df[marked].duplicated(subset=["PollingPlaceName", "BPNumber", "CandidateName"])
    if dup.any():
        raise StructureError(f"{label}: {int(dup.sum())} rows repeat a candidate within one ballot")
    if (counted & ~marked).any():
        raise StructureError(f"{label}: counted preferences without a candidate name")

    candidates = sorted(df.loc[marked, "CandidateName"].unique())
    cidx = {c: i for i, c in enumerate(candidates)}
    sub = df.loc[counted, ["CandidateName", "PrefCounted"]]
    if not sub["PrefCounted"].str.fullmatch(r"\d+").all():
        raise StructureError(f"{label}: non-integer PrefCounted values")
    b = bcode[counted.to_numpy()]
    pc = sub["PrefCounted"].astype(int).to_numpy()
    cand = sub["CandidateName"].map(cidx).to_numpy()
    order = np.lexsort((pc, b))
    b, pc, cand = b[order], pc[order], cand[order]
    starts = np.flatnonzero(np.r_[True, b[1:] != b[:-1]])
    pos = np.arange(len(b)) - np.repeat(starts, np.diff(np.r_[starts, len(b)]))
    if not np.array_equal(pos + 1, pc):
        raise StructureError(f"{label}: a formal ballot's PrefCounted values are not a 1..k sequence")
    if not np.array_equal(np.unique(b), formal_ballots):
        raise StructureError(f"{label}: formal ballots without a counted first preference")
    rankings = [tuple(x) for x in np.split(cand, starts[1:])]
    lengths = np.diff(np.r_[starts, len(b)])

    marking_differs = int(df.loc[is_formal & marked, "PrefMarking"].ne(df.loc[is_formal & marked, "PrefCounted"])
                          .groupby(bcode[is_formal & marked.to_numpy()]).any().sum())
    blank = int((~marked.groupby(bcode).any()).sum())
    return {
        "district": districts[0], "candidates": candidates, "rankings": rankings,
        "n_formal": len(formal_ballots), "n_informal": len(informal_ballots), "n_blank": blank,
        "n_single": int((lengths == 1).sum()), "n_marking_differs": marking_differs,
        "file": names[0],
    }


# ── main ─────────────────────────────────────────────────────────────────────────────────────

def run(raw_dir: Path, out: Path, years: list[int]) -> dict:
    f = Fetcher(raw_dir)
    contests, validation = [], {}
    for year in years:
        el = discover_election(f, year)
        elected = parse_elected(f, year, el["elected"])
        seats = []
        for slug, links in el["districts"].items():
            zip_url = find_zip(f, year, links["pref"])
            ballots = read_ballots(f.get(zip_url, f"{year}/zips"), f"{year} {slug}")
            pub = parse_fp_summary(f, year, links["fp"])
            pub["url"] = links["fp"]
            seats.append((ballots["district"], slug, zip_url, ballots, pub))
        seats.sort(key=lambda s: s[0])
        names = [s[0] for s in seats]
        if len(set(names)) != len(names):
            raise StructureError(f"{year}: duplicate districts in ballot files")
        unmatched = [d for d in elected if d not in set(names) and not d.lower().startswith("total")]
        if unmatched:
            raise StructureError(f"{year}: elected-page districts with no ballot file: {unmatched}")

        v = {"seats": len(seats), "formalMatch": 0, "informalMatch": 0, "firstPrefMatch": 0,
             "irvMatchesOfficial": 0, "irvMismatches": [], "countMismatches": [],
             "singlePreferenceBallots": 0, "formalBallots": 0, "informalBallots": 0, "blankBallots": 0,
             "formalBallotsWithMarkingNotCounted": 0}
        for seat_index, (district, slug, zip_url, bl, pub) in enumerate(seats):
            if pub["district"] is not None and pub["district"] != district:
                raise StructureError(f"{year}: {pub['url']} names {pub['district']}, file names {district}")
            if district not in elected:
                raise StructureError(f"{year}: {district} missing from {el['elected']}")
            official = elected[district]
            cands = bl["candidates"]
            if official not in cands:
                raise StructureError(f"{year} {district}: elected member {official!r} not among {cands}")
            if set(pub["fp"]) != set(cands):
                raise StructureError(f"{year} {district}: published candidates {sorted(pub['fp'])} != file {cands}")

            keys, counts = aggregate(bl["rankings"])
            rank = rank_matrix(keys, len(cands))
            fp_file = {c: 0 for c in cands}
            for k, n in zip(keys, counts):
                fp_file[cands[k[0]]] += int(n)

            ok_formal = bl["n_formal"] == pub["formal"]
            ok_inf = bl["n_informal"] == pub["informal"]
            ok_fp = fp_file == pub["fp"]
            v["formalMatch"] += ok_formal
            v["informalMatch"] += ok_inf
            v["firstPrefMatch"] += ok_fp
            if not (ok_formal and ok_inf and ok_fp):
                v["countMismatches"].append({"district": district, "fileFormal": bl["n_formal"],
                                             "publishedFormal": pub["formal"], "fileInformal": bl["n_informal"],
                                             "publishedInformal": pub["informal"],
                                             "firstPrefDiff": {c: fp_file[c] - pub["fp"][c] for c in cands
                                                               if fp_file[c] != pub["fp"][c]}})
            v["singlePreferenceBallots"] += bl["n_single"]
            v["formalBallots"] += bl["n_formal"]
            v["informalBallots"] += bl["n_informal"]
            v["blankBallots"] += bl["n_blank"]
            v["formalBallotsWithMarkingNotCounted"] += bl["n_marking_differs"]

            common = dict(dataset="NSW_LA", election=year, contest=district, candidates=cands,
                          officialWinner=official, nInformal=bl["n_informal"],
                          nSinglePreference=bl["n_single"], sourceUrl=zip_url)
            rec = contest_record(rank=rank, count=counts, version="as_cast", **common)
            rec["irvMatchesOfficial"] = rec["irvWinner"] == official
            contests.append(rec)
            v["irvMatchesOfficial"] += rec["irvMatchesOfficial"]
            if not rec["irvMatchesOfficial"]:
                v["irvMismatches"].append({"district": district, "irv": rec["irvWinner"], "official": official})

            rng = np.random.default_rng([SEED, year, seat_index])
            crank, ccount, n_done, n_none = complete_by_resampling(rank, counts, rng)
            crec = contest_record(rank=crank, count=ccount, version="completed",
                                  nCompleted=int(n_done), nWithoutDonor=int(n_none), **common)
            crec["irvMatchesOfficial"] = crec["irvWinner"] == official
            contests.append(crec)
        validation[str(year)] = v
        print(f"{year}: {len(seats)} seats parsed", file=sys.stderr)

    dates = sorted(f.dates)
    payload = {
        "meta": {
            "sources": f.sources,
            "retrieved": dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}",
            "notes": (
                "NSW Legislative Assembly, state general elections. One record per district per version. "
                "Formal ballots only: NSWEC's Formality column decides formality, and each formal ballot's "
                "ranking is NSWEC's PrefCounted sequence, which applies the LA formality rules (a lone tick or "
                "cross counts as 1; counting stops at a skipped or repeated number). Informal and blank papers "
                "are dropped. Optional preferential voting: 1-only ballots are formal and exhaust after the "
                "first preference. Candidates are ordered alphabetically; that order is the last-resort tie "
                "break in IRV and ranked pairs. 'completed' fills each truncated ballot from a complete ballot "
                "with the same first preference (rcv_measures.complete_by_resampling), "
                "rng = np.random.default_rng([42, year, seat_index]), seat_index = alphabetical district "
                "position within the election. officialWinner is the member on NSWEC's elected-candidates "
                "page; irvMatchesOfficial compares it with this record's IRV winner."
            ),
            "validation": validation,
        },
        "contests": contests,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False))
    return payload


def summarize(payload: dict) -> None:
    df = pd.DataFrame(payload["contests"])
    for (y, ver), g in df.groupby(["election", "version"]):
        print(f"{y} {ver:9s} seats={len(g)} divergent={int(g.divergent.sum())} cycles={int(g.cycle.sum())} "
              f"cwFP<1/3={int((g.cwFirstPrefBelowThird == True).sum())} "  # noqa: E712
              f"irv!=official={int((~g.irvMatchesOfficial).sum())}")
        for _, r in g[g.divergent].iterrows():
            print(f"    divergent: {r.contest}: IRV {r.irvWinner} / RP {r.rankedPairsWinner} "
                  f"(CW {r.condorcetWinner}, CW FP {r.firstPref.get(r.condorcetWinner) if r.condorcetWinner else None}%)")
    for y, v in payload["meta"]["validation"].items():
        print(y, {k: v[k] for k in v if k not in ("countMismatches",)})
        for m in v["countMismatches"]:
            print("   count mismatch:", m)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--years", type=int, nargs="+", default=[2015, 2019, 2023])
    a = ap.parse_args()
    t0 = time.time()
    payload = run(a.raw_dir, a.out, a.years)
    summarize(payload)
    print(f"wrote {a.out} in {time.time() - t0:.0f}s", file=sys.stderr)


if __name__ == "__main__":
    main()
