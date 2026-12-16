# Changelog: BEAT Python version

The Python version of BEAT (Biologging ECG Analysis Tool) is a stand-alone
app converted from MATLAB BEAT v5.0. Its results match v5.0's exactly
(same filter, same automatic detection, same sheets) unless listed below
under "Changed from MATLAB v5.0". Newest first; dates are day-month-year.

## [6.1.0] – 16-12-2026

Filtering, automatic detection and the sheets are unchanged from 6.0.0.

### New
- **Heart rate labels**: tick **Show HR labels** in Preferences (Review and
  Extreme beats) to show the heart rate above every beat, in the beat's
  colour. x's have none. Crowded labels stack up to three rows; those that
  still do not fit are hidden until you zoom in. Off to start with.
- **Show hover labels** (Preferences): untick to hide the heart rate and RR
  interval shown when hovering over a marker. Comments still show.
- **Extreme beats: Red / Green / Both** chooses which of the extreme beats
  Previous / Next go to. The cut-offs stay those of all beats, and every
  beat stays on the plot. Back to Both each time a deployment opens.
- **Uncertain** tab (beside Arrhythmias): steps through every uncertain
  (green) beat.
- **Previous / Next loop round** at the last / first beat of a list. A popup
  asks the first time.
- **Check for updates**: the button at the top right shows your version and
  looks for a newer one on GitHub. BEAT goes online only when you click it,
  and never installs anything itself.

### Changed
- Green beats are now called "uncertain" in the app (was "possible"). The
  sheets keep their column names (`NumPossibleBeats`).
- Shorter notes in the Extreme beats panel, so it fits smaller windows.

## [6.0.0] – 13-12-2026

### Same as MATLAB v5.0 (checked)
- Filtering: identical to MATLAB's filtfilt (all four reference deployments).
- Automatic detection: identical candidates, measurements and beats to v5.0
  on all four reference deployments (Frankie 1516, Nando-2 246, Chelo 1168,
  gm260922-H6 8594 beats), on MATLAB's filtered ECG and through the whole
  Python pipeline.
- All sheets are written in v5.0's format, so MATLAB v5.0 and the Python
  version can open each other's deployments: `<deployment>_Settings.csv`,
  `<deployment>_Heartbeats.csv`, `HeartRate_Reference_Settings.csv`,
  `HeartRate_Progress.csv`, `HeartRate_Deployment_Information.csv`.
  (Saving gm260922-H6's review unchanged gives a Heartbeats file identical
  to MATLAB's.)
- Review: every click, key and marker of v5.0 (certain / possible beats,
  x's, arrhythmias, comments, Shift+drag spans, undo, snapping), Min heart
  rate x's, saving (orange / green button, Ctrl+S), progress logging at
  Save & finish session, % complete, extreme beats.

### New
- **One window with tabs**: Deployment | Tag on/off times | Filter |
  Automatic detection | Review | Extreme beats, unlocking in order. Nothing
  to type into a script.
- **New deployment form** on the Deployment tab: data file, species,
  sampling rate and columns (guessed from the column names), with a tinted
  preview of the file.
- **The deployment list** shows each deployment's species, progress (from
  the progress sheet) and last session.
- **Saving during the first run-through**: the deployment's settings sheet
  is saved after each step (new last column `settings.setupStep`), so an
  unfinished set-up can be picked up later, straight at the next step.
  MATLAB v5.0 ignores the extra column.
- **Going back** to Tag on/off times or Filter at any time: changes reach the
  review when you return to it ("Back to Review"). Filter: beats stay as
  they are. Tag on/off: v5.0's Adjust tag on/off rules (beats inside kept,
  added parts get automatic detections, a popup before beats outside are
  removed, or the new times undone).
- **Automatic detection is view-only** once a review exists (saved, or with
  edits). "Redo automatic detection…" asks first; the saved review is
  copied to `<deployment>_Heartbeats_backup_<date>_<time>.csv` before the
  new one is saved over it.
- **One popup when a saved review opens**: where each stage was left off,
  with Continue at the checkpoint / Continue from the start / View only.
  View only can be switched to editing with **Start editing**.
- **Review settings**: Min heart rate is typed (then Enter) and has its own
  **Undo** button; an **Automatic x's** tick box gives full manual control
  (existing x's stay; no new ones are added after edits).
- **Preferences** (snap distance, click tolerance, marker gap, window length,
  and the extreme beats percent / number) are saved for you on this
  computer, with a Defaults button.
- **Extreme beats** is its own tab with the same review: going back to Review
  returns to exactly where you were. Its panel has two tabs, **Extreme
  beats** and **Arrhythmias**.
- Long steps (importing, detection) run in the background; the app stays
  responsive. A quick-load copy of the imported data
  (`<deployment>_imported_python.npz`) makes reopening fast.
- If a sheet is open in Excel when saving, a popup asks to close it and
  Retry (or Skip); edits stay in the window.
- **Windows and Mac apps** (Mac: Apple chip and Intel), built automatically
  by GitHub for each release. If the project folder cannot be written to
  (e.g. a Windows-formatted drive on a Mac), BEAT still opens the data and
  says so, instead of stopping.

### Changed from MATLAB v5.0
- **Starting values for a new deployment**: filter and detection settings
  are the **median** of all earlier deployments of the same species (v5.0:
  the most recent one). Filter order and neighbours are rounded; Invert ECG
  goes by the majority (a tie: the most recent). Min / Max heart rate still
  use v5.0's method (from the reviewed heart rates of the species).
- **Filter changes during a review are always recorded** at the next save
  (v5.0 asked "Update sheets / Just for this session"), so the sheet always
  matches the filter the review was done with. In view-only mode they are
  never recorded.
- **Extreme beats** open with about **5** typical beats on each side of the
  beat being checked (v5.0: 3). The automatic y-zoom to the beats (when a
  large artefact is in view) happens without a note.
- **Adjusting the tag on/off times** no longer saves the review first; the
  backup of the saved review is made at the next save instead.
- The polarity suggestion on the Filter tab was dropped.
- **Look**: the app uses the Ottawa Senators palette (black, red #DA1A32,
  gold, white), with a Light / Dark / Match my computer choice in ⚙. The red
  beat markers (circles and x's) are now that red (v5.0: a slightly darker
  red), and arrhythmias are Senators gold #B79257 (v5.0: orange); green and
  the comment ring are unchanged (the ring is light grey in dark mode).
- Min heart rate changes in the review are undone with their own Undo
  button rather than Z.
- **Snapping a new marker**: as v5.0, it goes on the highest point within
  the snap distance of the click; but if that point is at the edge of the
  search window (the click was just beside a peak), it now carries on uphill
  to the top of that peak (up to 0.25 s), instead of landing on the side of
  the peak. Marker heights and clicks also look times up in the time column
  itself rather than working them out from the sampling rate.
