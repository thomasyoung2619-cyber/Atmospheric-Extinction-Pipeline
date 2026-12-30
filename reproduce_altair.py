"""Offline check of the 22:02:40 UTC above-balloon example in LIBRADTRAN_04.

Place beside libradtran_simulation/ at the repository root. After setup:
    python reproduce_altair.py
    python reproduce_altair.py --boundary
The optional experiment changes only the bottom integration boundary.
"""
import argparse
import csv
import os
import shutil
import tempfile
from pathlib import Path

import astropy.units as u
import numpy as np
import xarray as xr
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time
from astropy.utils import iers

ROOT = Path(__file__).resolve().parent / "libradtran_simulation"
MODEL = ROOT / "ATM_EXT"
STAMP = "2025-09-11 22:02:40"
PRESSURE = 519.25  # hPa, rounded value printed in notebook 04
TOTAL_AOD = 0.09000  # printed Open-Meteo value
REFERENCE = 0.0485578  # original saved loss fraction, not a fit parameter


def flight_row():
    with (ROOT / "data" / "parsed_tracking_panel_data.csv").open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["timestamp_utc"] == STAMP]
    if len(rows) != 1 or float(rows[0]["balloon_alt"]) != 5480.73:
        raise ValueError("Expected one tracking row at 22:02:40 UTC and 5480.73 m.")
    return rows[0]


def airmass(row):
    iers.conf.auto_download = False
    point = SkyCoord(row["ra"], row["dec"], unit=(u.hourangle, u.deg), frame="icrs")
    balloon = EarthLocation(lat=float(row["balloon_lat"]) * u.deg,
                            lon=float(row["balloon_lon"]) * u.deg,
                            height=float(row["balloon_alt"]) * u.m)
    frame = AltAz(obstime=Time(STAMP, scale="utc"), location=balloon,
                  pressure=1013.25 * u.hPa, temperature=15 * u.deg_C,
                  relative_humidity=0.0)  # retain the notebook's refraction settings
    z = 90.0 - point.transform_to(frame).alt.deg
    if not 0 <= z < 90:
        raise ValueError("Unexpected viewing direction.")
    return 1 / (np.cos(np.radians(z)) + 0.50572 * (96.07995 - z) ** -1.6364)


def columns(boundary):
    with xr.open_dataset(MODEL / "era5_o3_q.grib", engine="cfgrib",
                         backend_kwargs={"indexpath": ""}) as ds:
        # This particular ERA5 extract has one grid point and three UTC hours.
        if ds.sizes["latitude"] != 1 or ds.sizes["longitude"] != 1:
            raise ValueError("Use the original single-point ERA5 extract.")
        d = ds.sel(time=np.datetime64("2025-09-11T22:00:00")).isel(
            latitude=0, longitude=0).sortby("isobaricInhPa")
        p = d.isobaricInhPa.values
        keep = p < PRESSURE
        if not (p[keep][-1] == 500 and p[~keep][0] == 600):
            raise ValueError("Unexpected ERA5 pressure grid.")

        def integrate(name):
            v = d[name].values
            levels, mixing = p[keep], v[keep]
            if boundary:
                levels = np.append(levels, PRESSURE)
                mixing = np.append(mixing, np.interp(PRESSURE, p, v))
            # hPa to Pa, then hydrostatic conversion to kg/m²
            return np.trapezoid(mixing, levels * 100) / 9.80665

        return integrate("o3") / 2.1415e-5, integrate("q")


def run(row, x, boundary=False):
    from libradtranpy.libsimulateVisible import ProcessSimulation
    ozone, water = columns(boundary)
    height = float(row["balloon_alt"])
    aod = TOTAL_AOD * np.exp(-height / 1500) + 0.005
    # Isolate all wrapper-generated files, including IC.DAT.
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as work:
        shutil.copyfile(MODEL / "IC.DAT", Path(work) / "IC.DAT")
        try:
            os.chdir(work)
            wl, direct = ProcessSimulation(x, water, ozone, PRESSURE, aer_num=aod,
                                            prof_str="ms", proc_str="as",
                                            cloudext=0, altitude=height / 1000)
        except SystemExit as exc:
            raise RuntimeError("uvspec failed. Inspect the wrapper log above.") from exc
        finally:
            os.chdir(original)
    idx = np.argmin(abs(wl - 650.0))
    if not np.isclose(wl[idx], 650) or not np.isfinite(direct[idx]):
        raise ValueError("Missing or invalid 650 nm result.")
    loss = 1 - direct[idx]
    print("Interpolated lower boundary" if boundary else "Notebook 04 baseline")
    print(f"  Ozone {ozone:.3f} DU | water {water:.5f} mm | AOD {aod:.7f}")
    print(f"  T(650 nm) = {direct[idx]:.7f} | direct loss = {100*loss:.5f}%")
    return loss


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boundary", action="store_true",
                        help="also include the partial 500 to 519.25 hPa layer")
    args = parser.parse_args()
    if not shutil.which("uvspec"):
        raise SystemExit("Activate the libRadtran environment first. uvspec is missing.")
    row = flight_row()
    x = airmass(row)
    print(f"{STAMP} UTC | {row['balloon_alt']} m | airmass {x:.7f}")
    loss = run(row, x)
    # Numerical agreement check only. This is not a physical uncertainty estimate.
    if abs(loss - REFERENCE) > 1e-5:
        raise SystemExit("Check your ERA5 file, wrapper revision and solver versions.")
    print("PASS within 0.001 percentage points of the saved notebook value.")
    if args.boundary:
        other = run(row, x, boundary=True)
        print(f"Change in direct loss: {100*(other-loss):+.5f} percentage points")


if __name__ == "__main__":
    main()
