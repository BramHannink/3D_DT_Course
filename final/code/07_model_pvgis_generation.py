"""Compute modelled PV generation from PVGIS hourly series at full screened capacity.

Run as standalone Python, not in the QGIS GUI. Standard library only.
Example: python -u final/code/07_model_pvgis_generation.py
The 2023 weather year is a historical example, NOT a forecast or typical-year
average. Orientation bins reduce API calls. PVGIS powers are converted to
approximate hourly energy using a one-hour interval. Cache raw responses
outside the repository, and keep the original input data unchanged.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import ssl
import subprocess
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"
# Centre of the BAG acquisition extent (shared solar resource for the district).
LAT = 52.3585948
LON = 6.45786997
YEAR = 2023
RADIATION_DB = "PVGIS-SARAH3"
LOSS_PERCENT = 14
TILT_STEP = 15
AZ_STEP = 45
EXPECTED_HOURS = 8760
_USE_WINDOWS_CURL = False


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def group_key(tilt, az):
    if not (math.isfinite(tilt) and math.isfinite(az) and 0 <= tilt <= 90):
        raise ValueError("Invalid panel orientation")
    return (int(math.floor(tilt / TILT_STEP + 0.5) * TILT_STEP),
            int(math.floor((az % 360) / AZ_STEP + 0.5) * AZ_STEP) % 360)


def name(g):
    return f"tilt{g[0]:02d}_az{g[1]:03d}"


def params(g):
    return dict(lat=LAT, lon=LON, startyear=YEAR, endyear=YEAR,
                raddatabase=RADIATION_DB, pvcalculation=1, peakpower=1,
                loss=LOSS_PERCENT, pvtechchoice="crystSi", mountingplace="free",
                trackingtype=0, angle=g[0], aspect=g[1]-180, usehorizon=1,
                outputformat="json")


def parse_profile(payload):
    result = {}
    for row in payload["outputs"]["hourly"]:
        stamp = datetime.strptime(row["time"], "%Y%m%d:%H%M").replace(tzinfo=timezone.utc)
        hour = stamp.replace(minute=0)
        if hour.year != YEAR or hour in result:
            raise ValueError("Unexpected or duplicate UTC hour in PVGIS response")
        power = float(row["P"])
        if not math.isfinite(power) or power < 0:
            raise ValueError("Invalid PVGIS power")
        result[hour] = power / 1000  # W -> kW for 1 kWp, times 1 hour = kWh/kWp
    hours = [datetime(YEAR, 1, 1, tzinfo=timezone.utc) + timedelta(hours=i)
             for i in range(EXPECTED_HOURS)]
    if set(result) != set(hours):
        raise ValueError(f"Incomplete PVGIS series ({len(result)} of {EXPECTED_HOURS} hours)")
    return [result[h] for h in hours]


def fetch_json(req):
    """Use verified HTTPS; fall back to Windows system curl on CA errors."""
    global _USE_WINDOWS_CURL
    curl = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
    if not _USE_WINDOWS_CURL:
        try:
            with urlopen(req, timeout=90) as response:
                return json.load(response)
        except URLError as exc:
            if not isinstance(exc.reason, ssl.SSLCertVerificationError):
                raise
            if os.name != "nt" or not curl.is_file():
                raise RuntimeError(
                    "PVGIS certificate verification failed. Repair Python's "
                    "trusted CA store; do not disable certificate checks."
                ) from exc
            print("  Python CA verification failed; trying Windows system curl "
                  "(HTTPS verification remains enabled).", flush=True)
            _USE_WINDOWS_CURL = True

    # -q disables user curl configuration; use only the system executable.
    # Do NOT use --insecure or disable TLS verification.
    env = os.environ.copy()
    for key in ("CURL_CA_BUNDLE", "SSL_CERT_FILE", "SSL_CERT_DIR"):
        env.pop(key, None)
    try:
        result = subprocess.run(
            [str(curl), "-q", "--proto", "=https", "--fail", "--silent",
             "--show-error", "--location", "--max-redirs", "5",
             "--proto-redir", "=https", "--compressed",
             "--connect-timeout", "20", "--max-time", "90",
             "--retry", "2", "--retry-max-time", "120",
             "--header", "Accept: application/json",
             "--user-agent", "Noetsele-UT-student-prototype/1.0",
             "--write-out", "%{stderr}\nPVGIS_HTTP:%{http_code}\t%{content_type}\t"
             "%{num_redirects}\t%{url_effective}\n", req.full_url],
            capture_output=True, timeout=220, env=env, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Windows curl request failed: {exc}") from exc
    stderr = result.stderr.decode("utf-8", errors="replace")
    errors, marker, metadata = stderr.rpartition("PVGIS_HTTP:")
    diagnostic = f"response bytes={len(result.stdout)}"
    if marker:
        fields = metadata.rstrip("\r\n").split("\t", 3)
        if len(fields) == 4:
            status, content_type, redirects, effective_url = fields
            diagnostic = (
                f"HTTP {status}, content-type={content_type or 'unknown'}, "
                f"redirects={redirects}, host={urlsplit(effective_url).hostname}, "
                f"{diagnostic}"
            )
    if result.returncode:
        raise RuntimeError(
            f"PVGIS Windows curl failed (exit {result.returncode}): "
            f"{diagnostic}; {errors.strip() if marker else stderr.strip()}"
        )
    try:
        return json.loads(result.stdout)
    except (ValueError, UnicodeError) as exc:
        body = result.stdout.lstrip()
        kind = "empty body" if not body else (
            "HTML/XML-like body" if body.startswith(b"<") else "non-JSON body")
        raise RuntimeError(
            f"PVGIS did not return valid JSON: {diagnostic}; {kind}. "
            "Check service availability or network filtering."
        ) from exc


def get_profile(g, cache):
    query = urlencode(params(g))
    signature = hashlib.sha256(query.encode()).hexdigest()[:12]
    path = cache / f"{YEAR}_{name(g)}_{signature}.json"
    if path.exists():
        with path.open(encoding="utf-8") as file:
            return parse_profile(json.load(file)), "cached"
    url = API + "?" + query
    req = Request(url, headers={"Accept": "application/json",
                                "User-Agent": "Noetsele-UT-student-prototype/1.0"})
    for attempt in range(3):
        try:
            data = fetch_json(req)
            profile = parse_profile(data)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            tmp.replace(path)
            time.sleep(1)
            return profile, "downloaded"
        except HTTPError as exc:
            body = exc.read(1000).decode("utf-8", errors="replace")
            if exc.code not in (429, 500, 502, 503, 504, 529) or attempt == 2:
                raise RuntimeError(f"PVGIS HTTP {exc.code}: {body}") from exc
            print(f"PVGIS busy ({exc.code}); retrying...", flush=True)
        except (URLError, TimeoutError) as exc:
            if attempt == 2:
                raise RuntimeError(f"PVGIS connection failed: {exc}") from exc
            print("Temporary connection problem; retrying...", flush=True)
        time.sleep(5 * (attempt+1))
    raise RuntimeError("PVGIS request failed.")


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path,
                        default=Path.home() / "Noetsele_PVGIS_cache")
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[1] / "data/processed"
    cache = args.cache_dir.resolve()
    repo = base.parents[2]
    if cache == repo or repo in cache.parents:
        raise RuntimeError("Use a cache directory outside the public Git repository.")
    cache.mkdir(parents=True, exist_ok=True)
    roofs = read_csv(base / "noetsele_pv_roofs.csv")
    buildings = read_csv(base / "noetsele_pv_buildings.csv")
    capacities = defaultdict(lambda: defaultdict(float))
    group_total = defaultdict(float)
    expected = {r["bag_id"]: float(r["capacity_kwp"]) for r in buildings}
    if len(expected) != len(buildings):
        raise RuntimeError("Duplicate building IDs.")
    paths = {
        "profiles": base / "noetsele_pv_hourly_profiles_2023.csv",
        "groups": base / "noetsele_pv_capacity_groups.csv",
        "buildings": base / "noetsele_pv_yield_buildings_2023.csv",
        "total": base / "noetsele_pv_hourly_full_capacity_2023.csv",
    }
    if any(p.exists() for p in paths.values()):
        raise RuntimeError("One or more output files already exist. Move them aside to rerun.")
    for row in roofs:
        bid = row["bag_id"]
        kwp = float(row["capacity_kwp"])
        if bid not in expected or not math.isfinite(kwp) or kwp < 0:
            raise RuntimeError("Invalid roof capacity or building ID.")
        if kwp == 0:
            continue
        if row["screening_class"] != "eligible":
            raise RuntimeError("Positive capacity on ineligible roof.")
        g = group_key(float(row["install_tilt_deg"]), float(row["install_azimuth_deg"]))
        capacities[bid][g] += kwp
        group_total[g] += kwp
    for bid, kwp in expected.items():
        if abs(sum(capacities[bid].values())-kwp) > 0.002:
            raise RuntimeError("Capacity mismatch between roof and building results: " + bid)
    groups = sorted(group_total)
    if not groups:
        raise RuntimeError("No roofs with positive capacity")
    print(f"PVGIS profiles to retrieve: {len(groups)} | historical year: {YEAR}", flush=True)
    print("Cache:", cache, flush=True)
    profiles = {}
    totals = {}
    for i, g in enumerate(groups, 1):
        print(f"[{i}/{len(groups)}] {name(g)} ...", flush=True)
        profiles[g], source = get_profile(g, cache)
        totals[g] = sum(profiles[g])
        print(f"  {source}; {totals[g]:.1f} kWh/kWp", flush=True)

    hours = [datetime(YEAR, 1, 1, tzinfo=timezone.utc) + timedelta(hours=i)
             for i in range(EXPECTED_HOURS)]
    full = [sum(group_total[g]*profiles[g][i] for g in groups)
            for i in range(EXPECTED_HOURS)]
    annual = {bid: sum(kwp*totals[g] for g, kwp in by_group.items())
              for bid, by_group in capacities.items()}
    if not math.isclose(sum(full), sum(annual.values()), rel_tol=1e-10):
        raise RuntimeError("Hourly and building annual totals disagree.")
    write_csv(paths["profiles"], ["timestamp_utc"] + [name(g) for g in groups],
              ([h.isoformat()] + [round(profiles[g][i], 7) for g in groups]
               for i, h in enumerate(hours)))
    write_csv(paths["groups"], ["bag_id", "group", "tilt_deg", "azimuth_true_deg", "capacity_kwp"],
              ([bid, name(g), g[0], g[1], round(kwp, 3)]
               for bid, by_group in sorted(capacities.items()) for g, kwp in sorted(by_group.items())))
    write_csv(paths["buildings"], ["bag_id", "capacity_kwp", "annual_generation_kwh_2023"],
              ([bid, round(kwp, 3), round(annual[bid], 3)] for bid, kwp in sorted(expected.items())))
    write_csv(paths["total"], ["timestamp_utc", "generation_kwh"],
              ([h.isoformat(), round(full[i], 4)] for i,h in enumerate(hours)))
    total_kwp = sum(group_total.values())
    print(f"Done: {EXPECTED_HOURS} hours, {len(groups)} PVGIS orientation groups.", flush=True)
    print(f"Total capacity: {total_kwp:.2f} kWp")
    print(f"Modelled 2023 generation: {sum(full)/1000:.2f} MWh")
    print(f"Specific annual yield: {sum(full)/total_kwp:.1f} kWh/kWp")
    print("Peak modelled hourly generation:", round(max(full), 2), "kWh in one hour")
    for p in paths.values():
        print("Saved:", p.name)
    print("Historical full-screened-capacity scenario only. No existing-PV or actual generation claim.")


if __name__ == "__main__":
    main()
