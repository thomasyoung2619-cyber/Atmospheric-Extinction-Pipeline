# ALTAIR atmospheric extinction

Estimate the fraction of direct starlight lost in the atmosphere **above a balloon**. A ground camera observes the balloon through the lower atmosphere, while starlight also passes through the upper column. The upper-column calculation supplies the extra correction needed when comparing the two along a matched line of sight.

**Start with the offline check.** It reproduces the above-balloon result for 11 September 2025 at 22:02:40 UTC. The expected direct-beam loss is about **4.856% at 650 nm** at a balloon altitude of **5,480.73 m**. The full notebook also models the column above the ground.

| Goal | Entry point | Inputs |
| --- | --- | --- |
| Check the 650 nm result | `python reproduce_altair.py` | Tracking CSV, ERA5 profile, IC.DAT and two saved weather values |
| Investigate the integration limit | `python reproduce_altair.py --boundary` | Same files, no additional downloads |
| Rerun the original data retrieval and both spectra | [LIBRADTRAN_04.ipynb](libradtran_simulation/ATM_EXT/LIBRADTRAN_04.ipynb) | Original image, matching CSV, internet access and Copernicus credentials |

The numbered notebooks are successive versions. Start with **04**. There is no need to run 01–03.

## Software and acknowledgements

This project uses [**libradtranpy**](https://github.com/LSSTDESC/libradtranpy), the Python wrapper developed by the [LSST Dark Energy Science Collaboration (DESC)](https://github.com/LSSTDESC). All four simulation notebooks call [`libsimulateVisible.ProcessSimulation`](https://github.com/LSSTDESC/libradtranpy/blob/fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe/src/libradtranpy/libsimulateVisible.py#L130). The wrapper prepares the atmospheric inputs, runs [libRadtran](https://www.libradtran.org/)'s `uvspec` solver and returns the wavelength grid and direct-beam spectrum to Python.

The offline check uses [upstream revision `fd70d2a`](https://github.com/LSSTDESC/libradtranpy/commit/fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe). The original flight analysis used a locally modified copy. The [optional patch](libradtranpy_fixes.patch) preserves those changes. Follow the setup below to run either version.

## 1. Set up the software

Commands use Bash on Ubuntu or WSL. Install Git and Conda first. The commands below install both the libRadtran solver and the [LSSTDESC/libradtranpy wrapper](https://github.com/LSSTDESC/libradtranpy). A network connection is needed for installation. Run these commands from a directory where you can create two sibling repositories.

```bash
git clone https://github.com/thomasyoung2619-cyber/Atmospheric-Extinction-Pipeline.git
git clone https://github.com/LSSTDESC/libradtranpy.git
git -C libradtranpy checkout --detach fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe
cd Atmospheric-Extinction-Pipeline

conda create -n altair-rt -c conda-forge python=3.12 pip rubin-libradtran=2.0.6
conda activate altair-rt
python -m pip install "numpy>=2.0" scipy pandas astropy xarray cfgrib eccodes
python -m pip install -e ../libradtranpy
```

Use a Git clone because the installer uses Git version metadata. The developer extras are unnecessary.

In each new terminal, activate the environment and set both spellings used by this wrapper revision before importing it.

```bash
conda activate altair-rt
export LIBRADTRAN_DIR="$CONDA_PREFIX"
export LIBRADTRANDIR="$CONDA_PREFIX"
command -v uvspec
test -d "$CONDA_PREFIX/share/libRadtran/data/atmmod" && echo "Atmosphere data found"
python -c 'from libradtranpy import libsimulateVisible as v; print(v.__file__)'
```

Check that the executable and atmosphere data exist and that the printed module path points into the wrapper clone. The visible-light calculation ran with the pinned upstream source without any thermal-wrapper patches.

### Optional local wrapper changes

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

## 2. Reproduce one observation offline

From the repository root, run

```bash
python reproduce_altair.py
```

The script reads the tracking row and the 22:00 UTC profile from the committed files. It uses two rounded Open-Meteo values printed in notebook 04, **519.25 hPa** at the balloon and **0.09000** total aerosol optical depth. It runs the solver in a temporary directory. It leaves the data files untouched and requires neither a TIFF nor a weather API account.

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

## 3. Run the original notebook with live data

Use a fresh working copy. The notebook writes FITS files and downloads GRIB files under existing names. Preserve the reference files for comparison.

1. Copy **only** `balloon_tracking_20250911_22-02-40_0104.tiff` into `libradtran_simulation/data/` alongside `parsed_tracking_panel_data.csv`. Obtain the image from the authorised flight archive. The two `.tiff.txt` files are metadata. They contain no image pixels. Keep the actual TIFF out of Git.
2. Follow the [Copernicus CDS API setup](https://cds.climate.copernicus.eu/how-to-api). Keep your personal token in `~/.cdsapirc` outside the repository. Accept the terms for both [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) and [ERA5 pressure levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-pressure-levels) in your own account.
3. From the repository root, in the same activated environment, run

```bash
python -m pip install jupyterlab matplotlib tifffile imagecodecs openmeteo-requests requests-cache retry-requests "cdsapi>=0.7.7"
cd libradtran_simulation/ATM_EXT
jupyter lab LIBRADTRAN_04.ipynb
```

4. Choose the `altair-rt` Python environment. Check that `Path.cwd()` ends in `ATM_EXT` after the imports. Keep `manual = False`, restart the kernel and run the cells in order. The large third cell performs the API calls. The fourth computes the two spectra. Compare the printed intermediate values with the table before comparing the final result. This live path has not been independently rerun.

### What the code actually does

1. **Find the observation.** The code converts every TIFF to FITS, then uses the first unsorted TIFF filename to find an exact UTC match in the CSV. The filename supplies the time. Pixel intensities do not enter the atmospheric model. This is why the offline example works without an image.
2. **Calculate the path length.** Astropy transforms the recorded right ascension and declination into local viewing angles at the ground and balloon. Kasten–Young gives two relative air masses. The offline check gives 1.0217541 above the balloon.
3. **Build the atmosphere.** Open-Meteo supplies water vapour, surface pressure, aerosol optical depth and heights of pressure levels. The notebook interpolates log pressure at the balloon altitude. ERA5 supplies total ozone for the ground run and vertical ozone and humidity profiles for the upper run.
4. **Integrate the upper column.** For a mass mixing ratio q, the column mass per area is approximately ∫ q dp / g, using pressure in pascals. Water in kg/m² is numerically equal to water depth in mm. Ozone mass per area is divided by 2.1415 × 10⁻⁵ to obtain Dobson units. Aerosol optical depth is modelled as total AOD × exp(−height / 1500 m) + 0.005.
5. **Run the model twice.** Both calls use mid-latitude summer (`ms`), the aerosol option (`as`) and zero cloud optical depth. Input altitudes are converted from metres to kilometres. `transm1` represents the full column above the ground and `transm2` the column above the balloon. The notebook takes the closest wavelength to 650 nm in each spectrum.

The printed label “Absorption” is misleading. The [visible wrapper](https://github.com/LSSTDESC/libradtranpy/blob/fd70d2a704e177dd0c8e98c1bcdd8267dd5c42fe/src/libradtranpy/libsimulateVisible.py) requests `lambda edir`. Report **direct-beam loss** as 100 × (1 − T) percent. Absorption and scattering out of the direct beam both contribute. This calculation does not integrate light scattered into the camera's photometric aperture. The upper-column correction is the second result directly. Neither call isolates the measured balloon-to-camera signal.

## 4. Follow-up checks

**Partial pressure layer.** Run `python reproduce_altair.py --boundary`. The original mask takes only pressure levels strictly below 519.25 hPa in numerical value. This stops the integral at 500 hPa. The optional test interpolates between 500 and 600 hPa and adds a point at the balloon pressure, keeping the other inputs fixed.

| Above-balloon quantity | Original | With partial layer |
| --- | ---: | ---: |
| Ozone | 283.871 DU | 284.707 DU |
| Water | 0.55815 mm | 0.65136 mm |
| Direct loss at 650 nm | 4.85576% | 4.86308% |

The change is +0.00732 percentage points for this observation. Both calculations still start at the 1 hPa level. Check the missing top column separately. A camera-aperture scattering calculation remains a separate research question.

**Before changing flights.** Manual mode still reads the CSV, assumes unit air mass, and defaults to an Arizona example. The single-level request fixes 11 September 2025 and both ERA5 requests fix 21:00–23:00 UTC. Derive both dates and hours from the observation in UTC, including midnight crossings. Check that the grid covers the intended location, that longitude conventions agree and that the aerosol reference wavelength matches the wrapper. The notebook uses default refraction parameters at both locations. Review these before treating the result as a calibrated measurement.

**Troubleshooting.** An empty `images[0]` means the notebook found no lower-case `.tiff` at the expected path. An empty `.iloc[0]` means there was no exact UTC tracking match. For GRIB errors, check `python -m cfgrib selfcheck`. For a wrapper import error, rerun the environment checks in section 1 and restart the kernel from that shell.
