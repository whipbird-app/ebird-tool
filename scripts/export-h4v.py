"""Build a staged website data directory from the completed H4V run."""
import argparse
from collections import defaultdict
from contextlib import closing
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import tempfile


def read(path):
    return json.loads(path.read_bytes())


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def write(path, value):
    path.write_text(encode(value) + "\n", encoding="utf8", newline="\n")


def probability_row(fit):
    monthly, probability = fit["monthly"], fit["overallProb"]
    bounds = [fit["interval"], *fit["monthlyIntervals"]]
    if (len(monthly) != 12 or len(bounds) != 13 or
            not all(0 <= p <= 1 for p in [probability, *monthly]) or
            not all(len(b) == 2 and 0 <= b[0] <= b[1] <= 1 for b in bounds) or
            not math.isclose(probability, math.fsum(monthly) / 12, abs_tol=1e-9, rel_tol=0)):
        raise ValueError(f"Invalid fit for {fit['site']} / {fit['species']}")
    return {key: fit[key] for key in ("overallProb", "monthly", "interval", "monthlyIntervals", "recurrence_weight")}


def stage(repo, run, target):
    baseline = repo / "data"
    completed = read(run / "complete.json")
    archive = run / completed["file"]
    with archive.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != completed["sha256"]:
            raise ValueError("H4V archive does not match its completion record")
    summary = read(baseline / "summary.json")
    marker = r"let speciesNames=(\[[^\n]+\]);"
    names = json.loads(re.search(marker, (repo / "index.html").read_text(encoding="utf8"))[1])
    name_ids = {name: index for index, name in enumerate(names)}
    site_ids = {site["id"] for site in summary}
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch, closing(sqlite3.connect(Path(scratch) / "export.db")) as db:
        db.execute("CREATE TABLE fits(site TEXT, taxon TEXT, channel TEXT, payload TEXT, PRIMARY KEY(site,taxon,channel))")
        db.execute("CREATE TABLE cards(taxon INTEGER, site TEXT, payload TEXT, PRIMARY KEY(taxon,site))")
        with gzip.open(archive, "rt", encoding="utf8") as stream:
            def fits():
                for line in stream:
                    row = json.loads(line)
                    if row["site"] not in site_ids or row["provenance"] not in ("native", "exotic"):
                        raise ValueError("Unknown hotspot or provenance in H4V archive")
                    yield row["site"], row["species"], row["provenance"], line
            db.executemany("INSERT INTO fits VALUES (?,?,?,?)", fits())
        if db.execute("SELECT count(*) FROM fits").fetchone()[0] != completed["pairs"]:
            raise ValueError("Unexpected H4V pair count")
        target.mkdir(exist_ok=False)
        for folder in ("hotspots", "species"):
            (target / folder).mkdir()
        expected, total, digest = {}, 0, hashlib.sha256()
        for site in summary:
            sid = site["id"]
            fitted = {(taxon, channel): json.loads(payload) for taxon, channel, payload in
                      db.execute("SELECT taxon,channel,payload FROM fits WHERE site=?", (sid,))}
            rows = read(baseline / "hotspots" / f"{sid}.json")
            by_taxon = defaultdict(lambda: [1.] * 12)
            for row in rows:
                name = row["name"]
                taxon = row.get("taxonName", name)
                channel = row.get("provenance", "native")
                fit = fitted.pop((taxon, channel))
                row.update(probability_row(fit))
                weight = row["rarity"]
                if channel == "exotic" and weight != 0:
                    raise ValueError(f"Exotic rarity weight for {sid} / {name}")
                row["contribution"] = row["overallProb"] * weight
                if "monthlyContribution" in row:
                    row["monthlyContribution"] = [p * weight for p in row["monthly"]]
                row["flags"] = [flag for flag in row.get("flags", [])
                                if flag.lower().replace("-", " ") not in ("one off", "one off occurrence")]
                row.pop("recordedDates", None)
                complement = by_taxon[taxon]
                for index, chance in enumerate(row["monthly"]):
                    complement[index] *= 1 - chance
                metadata = {k: row[k] for k in ("taxonName", "provenance", "exoticCodes", "recurrence_weight") if k in row}
                card = [sid, row["overallProb"], row["contribution"], weight, row["monthly"],
                        row.get("seasonal", ""), row["flags"], row["interval"], row["monthlyIntervals"], None, metadata]
                db.execute("INSERT INTO cards VALUES (?,?,?)", (name_ids[name], sid, encode(card)))
            if fitted:
                raise ValueError(f"{sid} has unmatched H4V rows: {list(fitted)[:4]}")
            path = target / "hotspots" / f"{sid}.json"
            write(path, rows)
            digest.update(sid.encode())
            digest.update(path.read_bytes())
            total += len(rows)
            site["score"] = math.fsum(row["contribution"] for row in rows)
            site["monthly"] = [math.fsum(row["monthly"][i] * row["rarity"] for row in rows) for i in range(12)]
            site["hasSeasonality"] = True
            counts = [math.fsum(1 - bands[i] for bands in by_taxon.values()) for i in range(12)]
            expected[sid] = [math.fsum(counts) / 12, *counts]
        if total != completed["pairs"]:
            raise ValueError(f"Exported {total} of {completed['pairs']} records")
        for index, name in enumerate(names):
            cards = [json.loads(payload) for payload, in
                     db.execute("SELECT payload FROM cards WHERE taxon=? ORDER BY site", (index,))]
            if not cards:
                raise ValueError(f"No exports for {name}")
            write(target / "species" / f"{index}.json", cards)
    scores = read(baseline / "all-species-scores.json")
    scores.update(scores=expected, hotspots=len(summary), pairs=total, hotspot_data_sha256=digest.hexdigest())
    write(target / "all-species-scores.json", scores)
    write(target / "summary.json", summary)
    release = read(baseline / "release.json")
    release.update(model="H4V", probability_model="H4V", computation_engine="H4V",
                   release_id="h4v-august-2026", published_release="h4v-august-2026",
                   native_fits_refit=True, observer_effects_refit=False, introduced_species_targeted_run=False,
                   h4v_identity=completed["identity"],
                   h4v_archive_sha256=completed["sha256"])
    write(target / "release.json", release)
    ui = read(baseline / "all-birds-ui.json")
    ui.update(hotspots=len(summary), pairs=total, hotspot_data_sha256=digest.hexdigest())
    write(target / "all-birds-ui.json", ui)
    print(f"Validated and staged {total:,} rows for {len(summary):,} hotspots and {len(names)} species")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("target", type=Path, help="New directory for validated data")
    args = parser.parse_args()
    stage(Path(__file__).resolve().parents[1], args.run, args.target)
