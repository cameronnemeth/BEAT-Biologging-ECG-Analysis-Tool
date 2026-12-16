# **BEAT: Biologging ECG Analysis Tool**

<img src="Python/beat/resources/beat_icon.png" alt="BEAT logo" width="120" align="right">

BEAT processes ECG data from animal-borne tags. It detects heartbeats (R waves)
semi-automatically, lets you review and correct them by hand, and produces a
table of beat times, RR intervals and instantaneous heart rates. It was built so
that data are easy both to process and to review and edit afterwards, whether by
the original processor or by someone else.

In brief, BEAT: (1) imports the data; (2) crops it to the period the tag was on
the animal; (3) filters the ECG; (4) automatically detects heartbeats; and (5)
lets you review and edit them, saving the results and the settings used.

## Two versions

| | **BEAT app (version 6)** | **BEAT for MATLAB (version 5.0)** |
|---|---|---|
| What it is | A stand-alone app for Windows and Mac | A MATLAB script |
| Needs | Nothing else: download, unzip, run | MATLAB (licence) and its Signal Processing Toolbox |
| Folder | [`Python/`](Python) | [`MATLAB/`](MATLAB) |
| Status | **Recommended.** New features are added here | Final version: no further updates |

Both versions give **the same results**: the app's filter and automatic
detection were checked to match MATLAB v5.0 exactly, and both read and write
the same files, so a deployment started in one can be opened in the other. The
differences are listed in [`Python/CHANGELOG.md`](Python/CHANGELOG.md).

## Getting the app

### Windows

1. Download `BEAT-<version>-Windows.zip` from the
   [Releases page](https://github.com/cameronnemeth/BEAT-Biologging-ECG-Analysis-Tool/releases).
2. Unzip it somewhere permanent, e.g. `C:\Users\<you>\Apps\BEAT`.
3. Double-click `BEAT.exe` inside it. To start BEAT from the desktop, right-click
   `BEAT.exe` → Show more options → Send to → Desktop (create shortcut).
   Keep `BEAT.exe` next to its `_internal` folder: copying `BEAT.exe` on its own
   somewhere else does not work.
4. The app is not signed yet, so the first time Windows may say "Windows
   protected your PC": click **More info**, then **Run anyway**.

### Mac

1. Download the Mac zip from the
   [Releases page](https://github.com/cameronnemeth/BEAT-Biologging-ECG-Analysis-Tool/releases):
   `BEAT-<version>-Mac-AppleSilicon.zip` for Macs with an Apple chip (M1, M2, ...)
   or `BEAT-<version>-Mac-Intel.zip` for Macs with an Intel processor (Apple
   menu → About This Mac shows which).
2. Unzip it and drag **BEAT.app** into **Applications**.
3. The app is not signed yet, so the first time macOS says "BEAT" Not Opened:
   click **Done** (not Move to Trash), then open **System Settings → Privacy &
   Security**, scroll down to "BEAT" was blocked… and click **Open Anyway**. After
   that it opens normally. (If there is no Open Anyway button, open Terminal and
   run `xattr -dr com.apple.quarantine /Applications/BEAT.app`.)
4. On a Mac, Cmd does what Ctrl does (e.g. Cmd+S saves).

**Drives shared with Windows:** a Mac can read, but not write to, a drive
formatted for Windows (NTFS), so BEAT cannot save there. Use a drive formatted
as exFAT (both systems can write to it) or a folder on the Mac itself.

### Updating

Click **Check for updates** (top right in BEAT, beside the version number) to see
if there is a newer version; it opens the download page. (Version 6.0.0 does not
have this button: look on the Releases page.)

To update, replace the BEAT folder (Windows) or BEAT.app (Mac) with the new one. Your
preferences and your data are kept.

## Your data: the project folder

BEAT works on a **project folder** that holds one folder per tag deployment.
The first time it opens, the app asks for this folder (you can change it at any
time with the 📁 button). Each deployment needs a `Data` folder with the data
file in `Raw` or `Processed`. Data files are plain text (`.txt` or `.csv`) with
a column of ECG values, plus either a time column (in seconds) or a known
sampling rate; depth and acceleration columns are optional and are shown
alongside the ECG.

```text
HeartRate/                               ← the project folder
│
├── bb260613-A2/
│   └── Data/
│       └── Raw/
│           └── bb260613-A2.txt          ← data in Raw (.txt)
│
├── gm240124-C1/
│   └── Data/
│       └── Raw/
│           └── gm240124-C1.csv          ← data in Raw (.csv)
│
└── mn250303-H4/
    └── Data/
        ├── Raw/                         ← can be empty, or hold the original files
        └── Processed/
            └── mn250303-H4.csv          ← data in Processed (e.g. already prepared)
```

BEAT writes its results next to the data (`Data/Processed/<deployment>_Settings.csv`
and `<deployment>_Heartbeats.csv`) and keeps three project-wide sheets in the
project folder: `HeartRate_Reference_Settings.csv`, `HeartRate_Progress.csv` and
`HeartRate_Deployment_Information.csv`. The original data files are never changed.

(The MATLAB version also needs `BEAT.m` and the protocol inside the project
folder; see [`MATLAB/README.md`](MATLAB/README.md).)

## Using BEAT

The app guides you through each step in tabs, left to right: **Deployment**
(open or set up a deployment), **Tag on/off times**, **Filter**, **Automatic
detection**, **Review** and **Extreme beats**. Every setting has a short
description beside it.

The protocol ([`MATLAB/BEAT_Protocol.pdf`](MATLAB/BEAT_Protocol.pdf)) takes you
through the MATLAB version step by step; a protocol for the app is in progress.

## AI usage disclosure

BEAT was developed with the assistance of Claude (Anthropic), a generative AI
assistant, used through claude.ai (model: Claude Opus 5.5).

**Where it was used**
- **Code:** Claude drafted the MATLAB code for BEAT.m, and the Python code of the
  app (including its conversion from MATLAB), in response to the author's
  requests, one change at a time. The author made all design decisions: the
  workflow, what each window and tab shows, how beats are edited and marked,
  which settings are recorded, and how output files are structured.
- **Documentation:** Claude helped draft and edit comments in the code, parts of
  the protocol, and parts of the README and CHANGELOG files.

**How outputs were checked**
The author reviewed changes before adding them and tested each version on real
tag deployments from several species (e.g., short-finned pilot whale,
loggerhead turtle). Restructuring changes were checked against earlier
versions; for example, detected beat counts were confirmed identical before and
after filtering and detection were moved into functions. For the app, the
filter, the automatic detection (every candidate peak, measurement and detected
beat) and the saved files were compared with MATLAB v5.0 on four reference
deployments and found identical.
