# VeriForm

VeriForm is a desktop app for editing candidate biodata and viewing or exporting records from an SQLite `Entries` table. Build it on the operating system where it will run.

## Features

- Load a candidate by CASS reference and edit biodata.
- View student rows with the relevant biodata fields from `Entries`.
- Show passport-image thumbnails from the `Entries.Image` BLOB in the student list.
- Filter the Entries view by CentreNo. In the database, CentreNo is stored in `Entries.CentreCode`.
- Search the visible list by partial surname, first name, or other name; matching ignores case and keeps the selected CentreNo filter.
- Export students for the selected CentreNo to a tab-separated `.txt` file with CentreNo, name, date of birth, NIN, and phone number.
- Export a student roster for the selected centre to PDF.

## Requirements

- Python 3 with Tk support (`python3-tk` on many Linux distributions).
- The SQLite database file used by the app.
- The project-specific `Disability` module imported by `Veriform.py`.

Install the packages listed in `requirements.txt`.

On Linux:

```bash
python3 -m pip install -r requirements.txt
```

On Windows:

```powershell
py -3 -m pip install -r requirements.txt
```

`Disability` is not included in this project folder or in `requirements.txt`; provide that module from its source before running or building the app.

## Configure the database

Before running or building the app, set `DB_PATH` near the top of `Veriform.py` to the full path of the intended `.cnt` SQLite database. Use a path valid for the target operating system.

The database must include the `Entries` table and the related `Centres` and `Sex` tables used by school selection and PDF export.

## Run from Python

From this folder on Linux:

```bash
python3 Veriform.py
```

On Windows:

```powershell
py -3 Veriform.py
```

The **Standard Entry** menu offers two paths:

- **Update Student Data** opens the candidate biodata editor.
- **View School Candidates** requires a CentreNo and opens the Entries table filtered to that centre. If you do not know the code, choose **Choose CentreNo from Entries** to load unique codes directly from `Entries.CentreCode`.

From the Entries window, choose a task and, where needed, select a CentreNo:

- **View All Entries** displays all records.
- **View Students by CentreNo** filters the table to the selected centre.
- **Export Centre TXT** exports only the selected centre's students. The save dialog defaults to the Desktop when available.
- **Export School PDF** exports the selected centre's roster.

Use **Search names** to find students by surname, first name, or other name in the currently displayed list. Search is case-insensitive; **Clear** removes the name filter.

The student list hides `Origin`, `SponsorTypecode`, `UserID`, `eMail`, `LGAofOrigin`, `PushedOnline`, `Subject`, and `Cas` to keep the view focused. These fields remain in the database, and exports are unchanged. The list also shows passport thumbnails and the image BLOB byte size rather than raw binary. Sex values `1` and `2` display as Male and Female. Missing images show a placeholder; unreadable images are marked and reported.

## Build

PyInstaller builds for the operating system where it runs; it does not cross-compile Windows executables from Linux.

### Build for Linux

On Linux, build a Linux executable:

```bash
python3 -m PyInstaller --noconfirm --onefile --windowed --collect-all customtkinter --name Veriform Veriform.py
```

Run it with:

```bash
./dist/Veriform
```

### Build a standalone Windows executable

Build the Windows executable on a Windows machine (or a Windows build runner), not Linux. The build machine needs Python 3 and the packages in `requirements.txt`. The `--onefile` executable bundles the Python runtime and the Python packages used by the app, so the target Windows 10 computer does not need Python, pip, or those packages installed.

On the Windows build machine, open PowerShell in this folder, provide the `Disability` module if your copy of the app requires it, and run:

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m PyInstaller --noconfirm --onefile --windowed --collect-all customtkinter --name Veriform Veriform.py
```

PyInstaller creates `dist/Veriform.exe`. Copy that file to the target Windows 10 computer and run it directly; Python and the requirements do not need to be installed there.

The SQLite `.cnt` database is not bundled into the EXE. Set `DB_PATH` to the database location before building, and make the database available at that path on the target computer.

To use the optional Bash launcher instead of starting the EXE directly, copy `Veriform.exe` beside `Veriform.sh`:

```powershell
Copy-Item dist\Veriform.exe .
```

`Veriform.sh` is a Windows EXE launcher, not a separate Entries application. It launches the adjacent `Veriform.exe` and forwards any command-line arguments. Run it from Git Bash on Windows:

```bash
./Veriform.sh
```

The database path is configured in `Veriform.py` before building the executable.

## Data handling

TXT exports contain personal information, including NIN and date of birth. Store and share exported files securely.
