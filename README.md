# MossView

MossView is a desktop and command-line application for reading, processing, and visualizing Mössbauer spectrum data from NORMOS-compatible `.MOS`, `.MCS`, and `.JOB` files.

It provides:

- A graphical interface for selecting and comparing files.
- Raw and corrected spectrum plots.
- NORMOS parameter analysis and `.RES` report generation.
- Optional matching `.PLT` data comparison.
- Exported PNG plots and text reports.
- Automatic fallback to the Downloads folder when output cannot be written beside the source file.

![MossView screenshot](docs/screenshot.png)

## Requirements

- Python 3.8 or newer.
- NumPy and Matplotlib.
- CustomTkinter and tkinterdnd2 for the graphical interface.

Windows is the primary tested platform, but the source scripts can also run on macOS and Linux when Tkinter and the required Python packages are available.

## Quick Start

From the repository root:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Launch the graphical interface

Windows, macOS, or Linux:

```bash
python core-app/gui.py
```

You can also open an initial file pair from the terminal:

```bash
python core-app/gui.py "data-control/<file-name>.mos" "data-control/<file-name>.job"
```

The GUI is the easiest option for first-time users. Use **Open files**, select a `.MOS` or `.MCS` file and its matching `.JOB` file, and then use the plot and export controls.

### Run the command-line processor

The CLI requires both a Mössbauer data file and a NORMOS job file:

```bash
python core-app/cli.py "data-control/<file-name>.mos" "data-control/<file-name>.job"
```

Set the output resolution if needed:

```bash
python core-app/cli.py "data-control/<file-name>.mos" "data-control/<file-name>.job" --dpi 300
```

Show all CLI options:

```bash
python core-app/cli.py --help
```

## Available Terminal Commands

| Purpose                                   | Command                                                                                |
| ----------------------------------------- | -------------------------------------------------------------------------------------- |
| Open the GUI                              | `python core-app/gui.py`                                                               |
| Open the GUI with sample files            | `python core-app/gui.py "data-control/<file-name>.mos" "data-control/<file-name>.job"` |
| Display CLI help                          | `python core-app/cli.py --help`                                                        |
| Process a `.MOS` and `.JOB` pair          | `python core-app/cli.py "path/to/data.mos" "path/to/control.job"`                      |
| Process an `.MCS` and `.JOB` pair         | `python core-app/cli.py "path/to/data.mcs" "path/to/control.job"`                      |
| Set the PNG resolution                    | `python core-app/cli.py "data.mos" "control.job" --dpi 300`                            |
| Build the Windows portable GUI            | `core-app\build.bat`                                                                   |
| Build the Linux portable GUI              | `bash core-app/build.sh`                                                               |
| Build the unified GUI and CLI executables | `python -m PyInstaller mossview.spec --noconfirm`                                      |

When using the unified PyInstaller specification, it creates:

- `dist/mossview/mossview` or `dist/mossview/mossview.exe` for the GUI.
- `dist/mossview/mossview-terminal` or `dist/mossview/mossview-terminal.exe` for the CLI.

## Input Files

### `.MOS` or `.MCS`

The spectrum data file contains channel counts. MossView supports the repository's Mössbauer text/XML representations and extracts the available channel data before plotting.

### `.JOB`

The job file provides NORMOS parameters used to interpret the spectrum, including velocity limits and acquisition parameters. MossView reads parameters such as `VMAX`, `ND`, `TRIANG`, `NLTEXT`, `PFP`, and background-related values when available.

### `.PLT`

When a matching `.PLT` file is found beside the `.MOS` or `.JOB` file, MossView can use it as a reference series for comparison or correction.

## CLI Output

After a successful run, MossView writes output beside the selected `.MOS` or `.MCS` file:

- `<spectrum-name>.png` — raw spectrum plot.
- `<spectrum-name>.res` — generated report when correction is needed.
- `<spectrum-name>-correctly.png` — corrected spectrum plot when correction is needed.

If the source directory is protected or cannot be written, MossView saves the files to the user's Downloads folder and reports the fallback path in the terminal.

## GUI Workflow

1. Start MossView with `python core-app/gui.py`.
2. Open a `.MOS`/`.MCS` file and a matching `.JOB` file.
3. Review the detected file information and physical parameters.
4. Update or export the plot.
5. Open the separate plot window or inspect the detector report.
6. Use the export action to save generated reports and figures.

The GUI can be started with a pair of paths as arguments, for example:

```bash
python core-app/gui.py "path/to/data.mos" "path/to/control.job"
```

## Processing Overview

1. Read and parse the `.MOS` or `.MCS` channel data.
2. Read the matching `.JOB` parameters.
3. Locate a matching `.PLT` file if one exists.
4. Detect correction requirements and process the spectrum.
5. Generate raw and, when needed, corrected plots.
6. Write reports and plots to disk.

The correction and folding features are intended to assist analysis. Results should be reviewed against the original NORMOS inputs and the scientific requirements of the experiment.

## Sample Files

The repository includes examples under `data-control/` and `legado/executables/`:

```bash
python core-app/cli.py "data-control/<file-name>.mos" "data-control/<file-name>.job"
```

Additional historical Mössbauer fixtures are available in `legado/executables/`.

## Repository Layout

| Path                  | Purpose                                                   |
| --------------------- | --------------------------------------------------------- |
| `core-app/gui.py`     | Graphical application entry point.                        |
| `core-app/cli.py`     | Command-line application entry point.                     |
| `core-app/lib/`       | Parsing, analysis, plotting, pairing, and file utilities. |
| `core-app/locales/`   | English and Portuguese GUI translations.                  |
| `core-app/assets/`    | Icons and graphical assets.                               |
| `data-control/`       | Working `.MOS`, `.JOB`, `.RES`, and plot examples.        |
| `legado/`             | Historical executables and legacy references.             |
| `docs/screenshot.png` | GUI screenshot used in this README.                       |
| `mossview.spec`       | Unified PyInstaller build for GUI and CLI executables.    |
| `requirements.txt`    | Python runtime dependencies.                              |

## Building from Source

Install dependencies and PyInstaller:

```bash
python -m pip install -r requirements.txt
python -m pip install pyinstaller
```

### Windows

```powershell
core-app\build.bat
```

Or use the unified specification:

```powershell
python -m PyInstaller mossview.spec --noconfirm
```

### Linux

```bash
bash core-app/build.sh
```

The build scripts create portable executables under `dist/`.

## Development

Run the test suite from the repository root:

```bash
python -m pytest
```

Run a focused test module:

```bash
python -m pytest tests/test_mossview.py
```

## Releases

Release versions are controlled by `version.txt`:

- `release` is used for stable releases.
- `pre-release` is used for beta releases.

Stable releases run from the `main` branch. Beta releases run from the `beta` branch.
Installed builds check GitHub Releases in the background. Stable builds receive
stable releases only; beta builds can receive beta releases and migrate to stable.
After confirmation, the Windows installer runs silently and relaunches MossView.
Application logs are written to `%LOCALAPPDATA%\MossView\mossview.log` and rotated.

Stable releases also trigger the [WinGet workflow](.github/workflows/winget.yml) to open a pull request
updating `JLBBARCO.MossView` in [winget-pkgs](https://github.com/microsoft/winget-pkgs).
To enable it, add a classic personal access token with `public_repo` and `workflow`
scopes as the `WINGET_TOKEN` repository secret, and fork `microsoft/winget-pkgs`
under the `JLBBARCO` account. The package's first version must already be accepted
in WinGet before automated updates can run.

## License

Distributed under the MIT License. See [LICENSE](LICENSE).
