# ALTAIR atmospheric extinction

ALTAIR uses a balloon-mounted light source to calibrate astronomical observations. Starlight passes through the atmosphere above the balloon before it enters the part of the atmosphere shared with the balloon signal. This project estimates the extra loss along that upper path.

**Reference observation** — On 11 September 2025 at 22:02:40 UTC, the balloon was at 5,480.73 m. The model estimates a **4.856% direct-beam loss at 650 nm** above the balloon. This is a model result for one observation. The amount of scattered light collected by the camera remains an open question.

| To do this | Start here |
| --- | --- |
| Install the solver and Python wrapper | [Section 1](#1-install-libradtran-and-libradtranpy) |
| Check the saved observation without API credentials | [Section 2](#2-reproduce-the-baseline-offline) |
| Retrieve weather data and calculate both spectra | [Section 3](#3-run-the-flight-notebook) |
| Interpret the outputs and assumptions | [Section 4](#4-model-assumptions-and-limitations) |
| Continue the research | [Section 5](#5-future-work-and-research-directions) |
| Recreate the original local wrapper edits | [Optional patch](#optional-wrapper-patch) |

## 1. Install libRadtran and libradtranpy

Use Bash on Ubuntu or Windows Subsystem for Linux (WSL), with Git and Conda available. Installation requires internet access. The commands create two sibling directories. Keep the wrapper checkout in place because Python imports it directly.

### Install the solver

[libRadtran](https://www.libradtran.org/) supplies the radiative transfer executable `uvspec` and the atmospheric data files. Start in a working directory where you can clone the project.

```bash
git clone https://github.com/thomasyoung2619-cyber/Atmospheric-Extinction-Pipeline.git
cd Atmospheric-Extinction-Pipeline
conda create -n altair-rt -c conda-forge python=3.12 pip rubin-libradtran=2.0.6
conda activate altair-rt
python -m pip install "numpy>=2.0" scipy pandas astropy xarray cfgrib eccodes
```

### Install the Python wrapper

The [LSST Dark Energy Science Collaboration](https://github.com/LSSTDESC) maintains [libradtranpy](https://github.com/LSSTDESC/libradtranpy). Its [visible-light function](https://github.com/LSSTDESC/libradtranpy/blob/fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe/src/libradtranpy/libsimulateVisible.py#L130) prepares the solver input and returns a wavelength grid and a direct-beam spectrum.

Run these commands **inside the pipeline repository**. Git provides the version metadata required by the installer. Use the exact revision below to match the original wrapper checkout.

```bash
git clone https://github.com/LSSTDESC/libradtranpy.git ../libradtranpy
git -C ../libradtranpy checkout --detach fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe
python -m pip install -e ../libradtranpy
```

The baseline works with the upstream wrapper. The [optional patch](#optional-wrapper-patch) preserves the local changes made during development. No developer extras are needed.

### Check the installation

In each new terminal, activate the environment and set both spellings used by this wrapper revision before importing it.

```bash
conda activate altair-rt
export LIBRADTRAN_DIR="$CONDA_PREFIX"
export LIBRADTRANDIR="$CONDA_PREFIX"
command -v uvspec
test -d "$CONDA_PREFIX/share/libRadtran/data/atmmod" && echo "Atmosphere data found"
python -c 'from libradtranpy import libsimulateVisible as v; print(v.__file__)'
```

Expect an executable path inside `altair-rt`, the message `Atmosphere data found` and a module path ending in `libradtranpy/src/libradtranpy/libsimulateVisible.py`. Resolve any missing path before running the simulation.

## 2. Reproduce the baseline offline

From the pipeline repository root, run the [reproduction script](reproduce_altair.py).

```bash
python reproduce_altair.py
```

The script selects the 22:02:40 UTC row from the [tracking CSV](libradtran_simulation/data/parsed_tracking_panel_data.csv), uses the nearest hourly [ERA5 profile](libradtran_simulation/ATM_EXT/era5_o3_q.grib) at 22:00 UTC and copies [IC.DAT](libradtran_simulation/ATM_EXT/IC.DAT) into a temporary solver directory. It uses two rounded values from the notebook output, **519.25 hPa** balloon pressure and **0.09000** total aerosol optical depth. No TIFF, API account or live weather request is needed.

| Quantity | Offline check | Notebook 04 saved output |
| --- | ---: | ---: |
| Balloon altitude | 5,480.73 m | 5,480.73 m |
| Ozone above balloon | 283.871 DU | 283.871 DU |
| Water above balloon | 0.55815 mm | 0.5582 mm |
| Aerosol optical depth above balloon | 0.0073303 | 0.00733 |
| Direct transmission at 650 nm | 0.9514424 | 0.9514422, inferred from loss |
| Direct loss at 650 nm | **4.85576%** | **4.85578%** |

A PASS means numerical agreement within 0.001 percentage points. This tolerance checks reproducibility. It does not estimate physical uncertainty. The ground result of 12.99248% is from the saved notebook only. The offline script does not reconstruct the full ground weather inputs.

**Reference environment.** Tested against [the uploaded revision](https://github.com/thomasyoung2619-cyber/Atmospheric-Extinction-Pipeline/tree/0f744f0624259bc98c39cb996e31c4b140ab1fc1) on Linux using Python 3.12.16, libRadtran 2.0.6, the pinned wrapper source, NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.2, Astropy 8.0.3, xarray 2026.12.0, cfgrib 0.9.15.1 and eccodes 2.50.1. The test used unpacked conda-forge solver packages. The Conda installation commands are a suggested setup. The original notebook records Python 3.14.6.

## 3. Run the flight notebook

Open [LIBRADTRAN_04.ipynb](libradtran_simulation/ATM_EXT/LIBRADTRAN_04.ipynb). Versions 01–03 document earlier development and can be skipped. The notebook uses live Open-Meteo and Copernicus services and calculates two spectra.

Use a separate working copy for live downloads. The notebook writes FITS files and downloads GRIB files under existing names. Preserve the reference files for comparison.

1. Copy **only** `balloon_tracking_20250911_22-02-40_0104.tiff` into `libradtran_simulation/data/` alongside `parsed_tracking_panel_data.csv`. Obtain the image from the authorised flight archive. The two `.tiff.txt` files are metadata. They contain no image pixels. Keep the actual TIFF out of Git.
2. Follow the [Copernicus CDS API setup](https://cds.climate.copernicus.eu/how-to-api). Keep your personal token in `~/.cdsapirc` outside the repository. Accept the terms for both [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) and [ERA5 pressure levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-pressure-levels) in your own account.
3. From the pipeline repository root, activate the environment and set both variables as in Section 1. Then install the notebook dependencies and launch JupyterLab.

   ```bash
   python -m pip install jupyterlab matplotlib tifffile imagecodecs openmeteo-requests requests-cache retry-requests "cdsapi>=0.7.7"
   cd libradtran_simulation/ATM_EXT
   jupyter lab LIBRADTRAN_04.ipynb
   ```

4. Choose the `altair-rt` Python environment. Check that `Path.cwd()` ends in `ATM_EXT` after the imports. Keep `manual = False`, restart the kernel and run the cells in order. The large third cell performs the API calls. The fourth computes the two spectra. Compare the printed intermediate values with the table before comparing the final result. This live path has not been independently rerun.

### From image timestamp to transmission

| Stage | What the notebook does |
| --- | --- |
| Match the observation | Converts the TIFFs to FITS and uses the first TIFF filename to select an exact UTC match in the tracking CSV. The atmosphere calculation uses the timestamp. Image brightness is reserved for future validation. |
| Calculate viewing geometry | Astropy transforms right ascension and declination to local angles at the camera and balloon. The Kasten–Young formula gives a relative airmass of 1.0217541 above the balloon in the offline example. |
| Estimate balloon pressure | Open-Meteo supplies heights at pressure levels. `altitude_to_pressure_real` interpolates the logarithm of pressure at the recorded altitude. |
| Estimate gas columns | Open-Meteo supplies full-column water and surface pressure. ERA5 supplies total ozone and vertical profiles of ozone and specific humidity. The notebook integrates each profile over pressure to estimate the upper column. |
| Calculate spectra | Two calls to `libsimulateVisible.ProcessSimulation` return `wl1, transm1` above the ground and `wl2, transm2` above the balloon. Altitudes enter the solver in kilometres. |

**Use the second spectrum for the upper correction.** The notebook selects the sample nearest 650 nm. Direct loss in percent is `100 * (1 - transm2[idx2])`. The notebook prints the fractional loss with the label “Absorption”. It includes both absorption and scattering out of the direct beam. Neither spectrum alone measures the balloon-to-camera signal.

## 4. Model assumptions and limitations

| Assumption | Why it matters |
| --- | --- |
| Direct beam | The wrapper requests `lambda edir`. It does not integrate scattered radiance within the camera’s photometric aperture. |
| Clear sky | Both runs use a mid-latitude summer profile (`ms`), the aerosol option (`as`) and `cloudext=0`. Check sky conditions before comparing frames. |
| Aerosol distribution | The upper aerosol optical depth is `AOD_total × exp(−h / 1500) + 0.005`, with height in metres. The 1,500 m scale height and 0.005 background are assumptions. Check the altitude datum and AOD reference wavelength before transferring this model to another flight. |
| Atmospheric profiles | The code integrates mixing ratio over pressure in pascals and divides by gravitational acceleration. A water column of 1 kg/m² corresponds to 1 mm. The ozone conversion uses 2.1415 × 10⁻⁵ kg/m² per Dobson unit. Both integrals start at 1 hPa and stop at the last sampled level above the balloon. |
| Time and position | The offline profile contains one grid point. Hourly weather and the nearest grid point approximate conditions at the observation. Check the selected coordinates, longitude convention and UTC time when using a different extract. |
| Refraction | The geometry uses the same default pressure and temperature at both locations. Evaluate the effect of local conditions on the viewing angle, especially at low elevations. |
| Manual mode | `manual = True` still reads the CSV, defaults to an Arizona example and sets both airmasses to one. The single-level ERA5 request fixes 11 September 2025. Both requests use 21:00–23:00 UTC. |

## 5. Future work and research directions

Start by saving the baseline output from Section 2. The first experiment below is available now. The remaining items describe proposed work. Keep the original result available for comparison when introducing changes.

### 5.1 Complete the pressure integration

```bash
python reproduce_altair.py --boundary
```

At a balloon pressure of 519.25 hPa, the original pressure mask stops at 500 hPa. The optional experiment interpolates both profiles between 500 and 600 hPa, adds a point at 519.25 hPa and integrates the partial layer. All other inputs stay fixed.

| Above-balloon quantity | Original | With partial layer |
| --- | ---: | ---: |
| Ozone | 283.871 DU | 284.707 DU |
| Water | 0.55815 mm | 0.65136 mm |
| Direct loss at 650 nm | 4.85576% | 4.86308% |

The partial layer increases the modelled loss by **0.00732 percentage points** for this frame. To carry the change into notebook 04, update `ozone_above_altitude_era5` and `water_vapor_above_altitude_era5`. Test a balloon exactly on a pressure level as well as between levels. Check the contribution above 1 hPa separately.

### 5.2 Estimate light scattered into the camera aperture

The main open question is how much scattered light survives the same aperture and sky-background subtraction used in the photometry. Record the camera plate scale, aperture radius, background annulus, source geometry and point-spread function. Treat the distant star and the finite-distance balloon as separate source geometries.

Use an angular radiance calculation appropriate to each source. Integrate the scattered component over the photometric aperture and apply the same background subtraction as the data. Compare the recovered flux with the direct-only prediction for several aperture radii. A hemispheric diffuse flux alone cannot determine this correction.

### 5.3 Quantify uncertainty

Vary pressure, water vapour, ozone, airmass, AOD, scale height and background individually using ranges supported by the weather data or instrument calibration. Recompute dependent quantities when altitude changes. Report the change in 650 nm loss in percentage points for each input. Use joint sampling with justified correlations for a combined uncertainty estimate. Keep the numerical PASS tolerance separate.

### 5.4 Process a complete flight

Replace `images[0]` with an explicit, time-ordered loop. Generate both ERA5 dates and time windows from each observation in UTC, including midnight crossings. Cache by time and location, preserve the reference GRIBs and flag missing or duplicate tracking matches. Save one row per frame with the timestamp, altitude, selected weather record, both airmasses, both transmissions and a quality flag. Check that the reference row agrees with Section 2.

### 5.5 Validate against observations

Use matched stellar photometry and calibrated balloon observations where available. Compare like-for-like paths, apertures and wavelength bands. If the balloon source is uncalibrated, start with relative changes across frames. Plot observed minus predicted changes against altitude, airmass and time. Reserve several frames for checking the model after adjusting its parameters.

### 5.6 Extend the spectral analysis

Retain the complete wavelength grids and both transmission arrays. For each ALTAIR band, combine the source spectrum, filter throughput and detector response using consistent photon or energy units. Calculate the band transmission as the ratio of predicted detected signal with and without atmospheric attenuation. Report how far each band result differs from its single-wavelength estimate.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Wrapper version detection fails | Install from a Git clone with its `.git` directory present. |
| Missing `uvspec`, missing data or failed import | Repeat the environment checks in Section 1. Launch JupyterLab from the same terminal and restart its kernel. |
| No TIFF at `images[0]` | Check the working directory and the lower-case `.tiff` extension. |
| No tracking row at `.iloc[0]` | Compare the timestamp in the filename with the CSV in UTC, down to the second. |
| GRIB decoding error | Run `python -m cfgrib selfcheck` and confirm the download completed. |
| Offline result changes after live downloads | Compare the local GRIB files with the committed versions in a fresh checkout. |

## Optional wrapper patch

Skip this section for the 650 nm baseline. To recreate the local wrapper used during development, apply [libradtranpy_fixes.patch](libradtranpy_fixes.patch) once to a clean checkout of the revision installed above. Start in the `Atmospheric-Extinction-Pipeline` root with the environment active. The wrapper is installed in editable mode, so its source changes take effect in a new Python process. Restart any running notebook kernel.

```bash
wrapper="$(cd ../libradtranpy && pwd)" &&
patch_file="$PWD/libradtranpy_fixes.patch" &&
test "$(git -C "$wrapper" rev-parse HEAD)" = "fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe" &&
git -C "$wrapper" apply --check "$patch_file" &&
git -C "$wrapper" apply "$patch_file" &&
git -C "$wrapper" diff --stat HEAD
```

Expect three files changed, 13 insertions and 24 deletions. If the check fails, verify the revision and check for existing edits with `git -C ../libradtranpy status --short`. The author's original working copy already has these edits.

- `UVspec3.py` imports `Popen` and `PIPE` for the file-based solver call.
- `libsimulateThermal.py` uses `run_with_files` in the thermal `ProcessSimulation` function. The separate thermal `ProcessSimulationaer` function still uses the old call and is outside this example.
- `test_libsimulateVisible.py` supplies the aerosol argument and checks the returned arrays. It no longer requires a fixed 951-row file. The visible calculation in `libsimulateVisible.py` is unchanged.

Run the six visible tests from a fresh temporary directory. This isolates the wrapper's `CleanSimDir()`, which deletes a directory named `simulations` in the current working directory.

```bash
wrapper="$(cd ../libradtranpy && pwd)" &&
(
    work="$(mktemp -d)" && cd "$work" &&
    python -m unittest discover -v -s "$wrapper/tests/libradtranpy" -p 'test_libsimulateVisible.py'
)
```

The patched tests passed on Linux with libRadtran 2.0.6. The offline script printed **4.85576%** at 650 nm with both wrapper versions. This comparison checks reproducibility for one observation. The patch does not address scattering into the camera aperture or change the atmospheric integration.

The [upstream MIT licence](LICENSE-libradtranpy.txt) accompanies the wrapper changes.
