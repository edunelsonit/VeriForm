# VeriForm

VeriForm is a Windows app for editing candidate biodata and viewing or exporting records from an SQLite `Entries` table.

## Features

- Load a candidate by CASS reference and edit biodata.
- View student rows with the relevant biodata fields from `Entries`.
- Show passport-image thumbnails from the `Entries.Image` BLOB in the student list.
- Filter the Entries view by CentreNo. In the database, CentreNo is stored in `Entries.CentreCode`.
- Search the visible list by partial surname, first name, or other name; matching ignores case and keeps the selected CentreNo filter.
- Export students for the selected CentreNo to a tab-separated `.txt` file with CentreNo, name, date of birth, NIN, and phone number.
- Export a student roster for the selected centre to PDF.
- Use the hosted browser/PWA site with a local Windows companion to view and export Entries.

## Requirements

- A Windows computer.
- Python 3 when running from source or building an executable.
- The SQLite database at the fixed path below.
- The project-specific `Disability` module imported by `Veriform.py`.

Install the packages listed in `requirements.txt` on Windows:

```powershell
py -3 -m pip install -r requirements.txt
```

`Disability` is not included in this project folder or in `requirements.txt`; provide that module from its source before running or building the app.

## Database location

Every Windows computer must have the database at this same path:

```text
C:\26KG2365-X45C7-4CEF-G3FA-AWQ44R7YE325\W_A_E_C_D_a_t_a_b_a_s_e.cnt
```

The desktop and browser apps both use this fixed location by default. The database is not bundled into either executable.
If the database folder or file is missing, the app explains that WAEC 2026 students have not been registered on this PC. It does not create an empty database.

The database must include the `Entries` table and the related `Centres` and `Sex` tables used by school selection and PDF export.

## Run from Python

From PowerShell in this folder:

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

## Hosted browser and PWA

The public site at `https://nelsonict.com.ng/` hosts only the static browser interface. Candidate records remain on each Windows PC; the site cannot access a PC's database unless its local VeriForm companion is running. Staff sign in to a local account configured on that PC.

### Deploy the site to cPanel

1. Enable HTTPS for `nelsonict.com.ng`.
2. Upload the contents of `web/`, including the hidden `.htaccess` file, to the domain's document root (commonly `public_html/`).
3. Use the site over HTTPS. The companion accepts requests only from the HTTPS `nelsonict.com.ng` and `www.nelsonict.com.ng` origins.

This deployment uses static hosting; it does not put candidate data or staff accounts on cPanel and does not require PHP or MySQL.

### Build and run the Windows companion

Build on Windows after installing the requirements:

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m PyInstaller --noconfirm --onefile --console --collect-all reportlab --add-data "web;web" --name VeriFormCompanion veriform_web.py
```

The executable is `dist\VeriFormCompanion.exe`. The target PC does not need Python or the listed packages. Confirm the database is at the fixed path above, then create a local staff account for the current Windows user:

```powershell
.\dist\VeriFormCompanion.exe --add-user
```

Use a unique password of at least 12 characters. The account's password hash is stored under that Windows user's `%LOCALAPPDATA%\VeriForm`; it is not uploaded to the website. Each Windows user who needs access must create an account on that PC.
Repeat the `--add-user` command for each additional staff account on that Windows user profile.

Start the companion:

```powershell
.\dist\VeriFormCompanion.exe
```

It opens the hosted site and must remain running while the user views or exports records. The browser only sees the database on the PC running the companion. Sign-in tokens stay in memory and expire after eight hours; the PWA caches only static site files.

To install the PWA, visit `https://nelsonict.com.ng/` in Chrome or Edge and choose **Install app**. The companion must still be running to access student records.
If the browser asks for permission to access the local network, allow it for the site so it can connect to the companion.

The companion trusts the hosted site origin. Protect the cPanel account with strong credentials and multi-factor authentication, and review site changes before publishing; a compromised site could access a signed-in user's local records.

## Build

Build Windows executables on a Windows machine (or a Windows build runner), not Linux. The build machine needs Python 3 and the packages in `requirements.txt`. The `--onefile` executable bundles the Python runtime and required packages, so the target computer does not need Python or pip installed.

On the Windows build machine, open PowerShell in this folder, provide the `Disability` module if your copy of the app requires it, and run:

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m PyInstaller --noconfirm --onefile --windowed --collect-all customtkinter --name Veriform Veriform.py
```

PyInstaller creates `dist/Veriform.exe`. Copy that file to the target Windows computer and run it directly; Python and the requirements do not need to be installed there.

Keep the SQLite `.cnt` database at the fixed path above on the target computer.

To use the optional Bash launcher instead of starting the EXE directly, copy `Veriform.exe` beside `Veriform.sh`:

```powershell
Copy-Item dist\Veriform.exe .
```

`Veriform.sh` is a Windows EXE launcher, not a separate Entries application. It launches the adjacent `Veriform.exe` and forwards any command-line arguments. Run it from Git Bash on Windows:

```bash
./Veriform.sh
```

## Data handling

TXT exports contain personal information, including NIN and date of birth. Store and share exported files securely.
