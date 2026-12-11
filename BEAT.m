%% BEAT.m
% BEAT: Biologging ECG Analysis Tool
% Semi-automated R-wave detection and interactive review for ECG tag data
%
%
% Version 5.0
%
%
% Created by: Cameron Nemeth, with Claude
% Email: ncnemeth@hawaii.edu
% Last modified: 11-12-2026
%
% CHANGES IN VERSION 5.0 (from 4.2)
%   In this section:
%     1. Automatic R-wave detection (new shape and rhythm detector)
%     2. Detection tuning window
%     3. Review window
%     4. Arrhythmias
%     5. Extreme beats (final check of the slowest and fastest heart rates)
%     6. New deployment and setup
%     7. Sheets (files written by BEAT)
%     8. Code (for the Python version)
%
%   1. AUTOMATIC R-WAVE DETECTION
%   - New detector: the SHAPE AND RHYTHM DETECTOR replaces the old one.
%     The old detector kept every peak that stood out enough, so noise that
%     stood out was marked as beats, and real beats in noisy stretches were
%     missed. The new detector also uses what makes a beat a beat: it LOOKS
%     like the other beats, and it comes at a steady RHYTHM. In short:
%       1) Every peak that stands out a little is a candidate.
%       2) The detector picks the series of candidates that best keeps a
%          steady rhythm, within the Min and Max heart rate.
%       3) It learns this deployment's beat shape from the clearest of
%          those beats (locally, so it follows slow changes).
%       4) It picks again, now mainly by how well each peak matches that
%          shape, and keeps the rhythm near the local heart rate (so it
%          does not settle on half the real heart rate).
%       5) It repeats step 4 with the shape learned from its most
%          confident beats, then drops the beats it is unsure of
%          (Strictness) and oversized peaks (e.g. surfacing).
%     Full details are in the AUTOMATIC R-WAVE DETECTION section and in
%     detectShapeRhythm. Only red beats are placed (no greens). Each run
%     takes a few seconds.
%   - Tested against about 10,000 hand-reviewed beats (one pilot whale and
%     four loggerhead turtles): the corrections needed (missed + false
%     beats) fell from 10,566 with the old detector to 4,455 (58% fewer),
%     and fell on every deployment. The testing was done in a separate
%     script (BEAT_DetectorTest.m), which is not needed to use BEAT.
%   - The old detector is no longer an option (earlier versions of BEAT are
%     kept in the Backups folder).
%   - Used for new deployments and for the parts added by Adjust tag
%     on/off. Existing reviews are never changed.
%
%   2. DETECTION TUNING WINDOW
%   - The settings are in two tabs:
%       Main: Min and Max heart rate, usually the only values to check,
%         with their descriptions.
%       Advanced: Strictness and Shape cut-off ("Choosing beats"), then the
%         peak measurements as before ("Peak measurements": stands-out,
%         steepness, width, noise window, oversized peaks). Hover over a
%         setting's name to see what it does (a line at the top says so).
%   - Two new settings (both explained in DETECTION SETTINGS):
%       Strictness (default 1): drops beats the detector is unsure of.
%         0 = keep all; higher = fewer false beats, more missed.
%       Shape cut-off (default 0.85): how closely a peak must match the
%         typical beat shape (1 = identical). Lower if beat shape varies;
%         higher = fewer false beats, more missed.
%   - Min heart rate is now set here too: it ends the detector's rhythm at
%     long gaps, as well as setting the review's x's. It can still be
%     changed in the review panel. (Its value in the script moved from
%     REVIEW SETTINGS to DETECTION SETTINGS.)
%   - Starting values for Min and Max heart rate come from the other
%     deployments of the same species: from the heart rates reviewed in
%     them, if any are found (with a generous margin), or else the widest
%     range used for the species (lowest Min, highest Max). Where every
%     starting value came from is printed in the Command Window.
%
%   3. REVIEW WINDOW
%   - Hover label: resting the pointer on a marker shows its heart rate and
%     RR interval (e.g. "72.4 bpm (RR 0.83 s)"), or "no prior beat" for an
%     x, "arrhythmia" for an arrhythmia, plus the beat's comment if it has
%     one. The label flips to the left of markers near the right edge.
%   - Changing markers without removing them: Shift+click on a marker
%     switches red (certain) <-> green (possible); Ctrl+click (or
%     right-click) switches circle <-> x; A+click switches arrhythmia on /
%     off (section 4). x's and arrhythmias are always certain, so
%     Shift+click does nothing on them. The first beat always stays an x,
%     and a beat after a gap longer than Min heart rate allows turns back
%     into an x. Changed beats keep their comments; Z undoes each change.
%     The instructions above the plot list every click.
%   - After the comment box (C) closes, by OK or Cancel, the review window
%     comes back to the front, so the keys work again without clicking.
%   - Ctrl+S (Cmd+S on a Mac) = Save & keep working. Both buttons are kept.
%   - Auto-scroll: Shift+dragging a selection past the left or right edge
%     of the plot scrolls that way, faster the further past the edge (0.25
%     to 4 windows per second); holding still keeps it scrolling. Stops on
%     moving back inside, letting go, or reaching the recording's start or
%     end. Spans longer than the window can now be selected and deleted.
%   - % complete: a bold line above the plot shows the current stage and
%     how far through it you are, e.g. "First pass: 42%", "First pass
%     complete | Review: 35%" or "Review complete (100%)". The stage comes
%     from the progress sheet. The point used is the last edit this session
%     (add, remove, change, comment, or the right edge of a deleted span);
%     before any edit, the saved checkpoint for that stage. % complete =
%     (point - tag on) / (tag off - tag on). It is worked out when the
%     window opens and at each save (not after every edit, to keep clicking
%     fast); a complete stage is always 100%.
%   - Adjust tag on/off... (Settings tab; first pass and review, not
%     view-only): saves, then the overview window of the whole recording
%     opens with the current tag times (Continue / Keep current times), and
%     the review reopens on the same deployment. Every beat inside the new
%     times is kept exactly as it was (time, colour, x, arrhythmia,
%     comment). Parts ADDED to the tag-on period get automatic detections
%     (new beats are red, with pre-placed x's only among themselves). If
%     beats would fall outside, a popup gives the count first; a dated
%     backup (<deployment>_Heartbeats_backup_<date>_<time>.csv) is always
%     saved before a change. The settings sheets are updated without the
%     "settings differ" popup. The where-you-left-off popup then also
%     offers "Go to added section". Progress (complete / checkpoints) is
%     not changed: the reviewer updates it at Save & finish session.
%   - The panel on the right is now two tabs: Settings (as before) and
%     Extreme beats (section 5). In a first pass only Settings shows; the
%     Extreme beats tab is added (same window) if Check extreme beats is
%     chosen at Save & finish session.
%
%   4. ARRHYTHMIAS
%   - Hold the A key and click to mark a beat as an arrhythmia: an orange
%     circle (an orange x if it has no prior beat). A + click on empty
%     space adds one (snapped to the peak); A + click on a marker turns
%     arrhythmia on or off, keeping its comment. Z undoes it.
%   - Arrhythmias are always certain (Certainty 1), so Shift + click does
%     nothing on them. Works in a first pass and in a review; the
%     automatic detection never marks one. The counts line above the plot
%     shows how many.
%   - Heart rate around arrhythmias: an arrhythmic beat keeps its RR
%     interval and heart rate in the Heartbeats file (nothing is lost), but
%     the two RR intervals around it (the one ending at the arrhythmic beat
%     and the one after it) are LEFT OUT of the heart rate mean, median,
%     SD, min and max in the deployment information sheet, of the Min / Max
%     heart rate starting values, and of the extreme beats. These intervals
%     are not the normal rhythm: one early beat and the pause after it
%     would otherwise set the max and min heart rate.
%
%   5. EXTREME BEATS (final check of the slowest and fastest heart rates)
%   - New tab in the review panel. Previous / Next buttons, or the down /
%     up arrow keys, go through the slowest and fastest heart rates (heart
%     rate = 60 / the RR interval ending at the beat) one at a time, in
%     time order. x's, arrhythmias and the beat after each arrhythmia are
%     left out.
%   - The beat being checked is drawn as a STAR in its own colour (red,
%     green or orange); every other beat looks as usual. A counter above
%     the plot shows e.g. "Extreme beat 5 of 76".
%   - Each jump centres the beat and zooms to 3 typical RR intervals on each
%     side (median RR of the beats within 30 s), always keeping the previous
%     beat in view, between +-0.5 s and +-30 s.
%   - Opening the tab goes straight to extreme beat 1 (or back to the beat
%     being checked, after a look at the Settings tab).
%   - Edit as usual; edits are saved as usual. Editing the beat being
%     checked (removing it, or Shift / Ctrl / A + click) hides the star:
%     the window is then a normal review until Previous / Next. Each
%     Previous / Next first refreshes the list from your edits (a removed
%     false beat drops out), then carries on from where you were.
%   - How many: a menu chooses Percent of beats or Number of beats. Either
%     is the TOTAL, split evenly between the two ends (5% = 2.5% slowest +
%     2.5% fastest; 100 = 50 slowest + 50 fastest), with at least 1 and at
%     most half the beats at each end. The tab shows the count and the bpm
%     cut-offs. Beats on exactly a cut-off are included (RR intervals are
%     whole samples, so ties happen), so the count can be a beat or two
%     over. Choice and values are remembered.
%   - Only arrhythmias (tick box): Previous / Next go through every
%     arrhythmia instead ("Arrhythmia 3 of 12"). Ticking or unticking it
%     goes straight to the first one.
%   - If something in view is more than 4x the height of the beats (an
%     artefact), the y-axis zooms to +-2x the beat height while the tab is
%     open, noted above the plot as "(y-axis zoomed to the beats)".
%   - Time range: Set start / Set end, then click the plot (or type the
%     times), then Crop to range. The view (drag, zoom, arrows, auto-scroll,
%     jumps) and the beats checked then stay inside that range, noted above
%     the plot as "Cropped to ... s", until Whole deployment.
%   - Save & finish session now saves, then first asks: Check extreme beats
%     or End session. Check keeps the window open on the tab at extreme beat
%     1 (nothing recorded yet); Save & finish session again then asks the
%     progress questions once and closes. Asked once per session.
%
%   6. NEW DEPLOYMENT AND SETUP
%   - Only one window is open at a time: the overview window (tag on/off)
%     now closes after Continue, like the setup, filter and detection
%     windows.
%   - After Browse... (choosing the deployment folder), the setup window
%     comes back to the front.
%
%   7. SHEETS (files written by BEAT)
%   - <deployment>_Heartbeats.csv: new column Arrhythmia (1 = arrhythmia,
%     else 0), after NoPriorBeat. Older files load with no arrhythmias and
%     get the column at the next save.
%   - Settings sheets (deployment and reference): new columns
%     settings.strictness and settings.shapeCutoff. Older sheets still load
%     (using the script's values) and get the columns the next time the
%     deployment is opened, without the "settings differ" popup.
%   - HeartRate_Deployment_Information.csv:
%       New columns NumArrhythmias (after NumPossibleBeats), and
%       MinHeartRate_bpm and MaxHeartRate_bpm (after SDHeartRate_bpm),
%       useful for spotting beats to double-check.
%       FIX: heart rate mean, median and SD are now TIME-WEIGHTED. Each
%       beat's heart rate is weighted by the length of its RR interval: a
%       3 s interval counts three times as much as a 1 s interval, because
%       the heart spent three times as long at that rate. Weighted this
%       way, the mean comes out exactly equal to 60 / mean RR (total beats
%       / total time), and the same weighting is used for the median and
%       SD. Earlier versions averaged per beat, which over-weights fast
%       heart rates (fast stretches simply contain more beats). Example:
%       one minute at 60 bpm then one minute at 20 bpm is 40 bpm over time,
%       but 50 bpm per beat (60 values of 60 and 20 of 20). Min and max are
%       extremes, not averages, so they are not weighted.
%       The heart rate columns leave out the RR intervals around
%       arrhythmias (section 4); NumRRIntervals still counts every interval.
%       Existing deployments get updated values the next time each one is
%       saved.
%   - HeartRate_Progress.csv: new columns PercentageComplete (after
%     FirstPassComplete) and ReviewPercentageComplete (after
%     ReviewComplete). The current stage's % is written at every save (only
%     if it changed); 100 once a stage is marked complete. Older sheets get
%     the columns automatically. If the sheet is open in Excel during a
%     normal save, a red line is printed and the next save tries again.
%     Columns are now found by name, so more can be added safely.
%   - Save & finish session: the checkpoint box is pre-filled with the last
%     edit this session (or the right edge of the view if there were no
%     edits), and the % complete written comes from the checkpoint entered.
%   - Files open in Excel: if any sheet BEAT writes (Heartbeats, Settings,
%     reference, progress or deployment information) cannot be saved,
%     usually because it is open in Excel, a popup now names the file and
%     asks you to close it and click Retry (or Skip). Before, some of these
%     only printed a warning in the Command Window, easy to miss.
%
%   8. CODE (for the Python version)
%   - Detection: new functions detectShapeRhythm (the detector),
%     shapeRhythmPass, slopeShapes, beatTemplates, rhythmChain,
%     localBeatInterval, beatConfidence, offRhythm, shapeRhythmConstants
%     (the detector's fixed values: not settings) and speciesHRBounds (Min
%     / Max heart rate starting values). detectBeats (the old detector) is
%     kept unchanged; it is now only used to find and measure every peak.
%     Rewritten: detectionTuningWindow (two tabs; no startSource input),
%     detectTuneRun, detectTuneUpdate. detectAddedParts uses the new
%     detector with a 120 s margin on each side.
%   - Arrhythmias: new review state R.arrh (true / false per beat; undo
%     steps hold it too) and R.aHeld / R.downA (A key held); plot handles
%     R.hOrange, R.hOrangeX. New functions reviewKeyRelease,
%     arrhythmiaAffected, extremeHeartRates. buildHeartbeatTable has a new
%     input (arrh).
%   - Extreme beats: new functions beatHeartRates, extremeFlags,
%     extremeRecompute, updateExtremeText, extSetPct, extSetMode,
%     extSetArrOnly, extTabChanged, extremeStep, extremeShow, extremeGoFirst,
%     extremeCounterText, extremeYClip, viewBounds, clampToView (every way
%     of moving the view goes through it), beatsInRange, extCrop, extWhole,
%     extPickBound, extSetBound, startExtremeCheck. fitToVisible and
%     markerOffset honour a 'yClip' range stored on the ECG axes
%     (setappdata), used only by the Extreme beats tab. Plot handle
%     R.hStar; state R.ext (on, pct, mode, num, lowCut, highCut, cur,
%     arrOnly, last), R.crop, R.pickMode, R.extOffered, R.hTabGroup,
%     R.hTabExt, R.hExt.
%   - Sheets: new functions timeWeightedHR (time-weighted mean, median and
%     SD of heart rate, used by updateDeploymentInfo) and writeWithRetry
%     (every sheet write goes through it: Retry/Skip popup;
%     writeProgressRows no longer has an askRetry input).
%   - Review window: new functions reviewHover, bringToFront,
%     progressStatus, percentAt, updateProgressText, saveProgressPercent,
%     progressColumns, readProgressRows, writeProgressRows, autoScrollStep,
%     startAutoScroll, stopAutoScroll, deleteTimer. logProgress was
%     rewritten to use the shared progress-sheet functions; finishReview
%     was reordered. New review state fields: R.hHover, R.lastEditTime,
%     R.progressText, R.scrollPx, R.scrollTimer (deleted when the review
%     window closes).
%
% -------------------------------------------------------------------------
%
% HOW TO USE
%   1. Keep this script directly in the top-level project folder (e.g.
%      D:\HeartRate): the folder that contains the deployment folders. Not
%      in a subfolder, and not inside a deployment folder. The project
%      folder can have any name and be anywhere.
%
%   2. Put each deployment in its own folder next to the script (any name),
%      with a "Data" folder inside it and a "Raw" folder inside that. The
%      script creates "Processed" if it does not exist. The data text file
%      (any name) can be in either Raw or Processed (e.g. a file already
%      prepared from the raw data), and can be:
%        - a LabChart "Export As Text" file with the block header, or
%        - a file with one row of column names above the numbers, or
%        - a file of numbers only (no column names).
%      Columns can be separated by tabs, commas or spaces, and time must be
%      in seconds. Other files (e.g. the LabChart file itself) can sit in
%      these folders too; you choose which file to use in the setup window.
%      If a file with the same name is in both folders, the one in
%      Processed is used.
%
%   3. Press Run (F5). A popup asks what to do:
%
%      NEW DEPLOYMENT - each window waits for you before moving on:
%        a. Setup window: choose the deployment folder, raw data file,
%           species and columns (check them against the preview), plus
%           notes. Continue.
%        b. Overview: type the tag on/off times (press Enter) or click Set
%           on plot, then click the plot. Continue.
%        c. Filter tuning: adjust the filter while looking at the data.
%           Apply & continue.
%        d. Detection tuning: check the red circles sit on the R waves;
%           usually only Min and Max heart rate (Main tab) need checking.
%           Apply & continue.
%        e. Review: edit the beats (instructions above the plot and in the
%           REVIEW section below). Save & keep working / Save & finish
%           session (which first offers a check of the extreme beats).
%
%      EXISTING DEPLOYMENT (continue a first pass, or review):
%        Pick the deployment folder. Every setting is read from its
%        settings sheet and the review opens directly (Continue review or
%        View only). To view the data with a different filter, use the
%        Change filter... button in the review.
%
%   4. When finished, these files will exist:
%        Processed\<deployment>_Heartbeats.csv
%            Every beat: Time (s, original recording time), Certainty
%            (1 = certain, 2 = possible), NoPriorBeat (1 = no known beat
%            before it), Arrhythmia (1 = marked as an arrhythmia, else 0),
%            RRInterval (s), HeartRate (bpm), Segment (1, 2, 3, ...: a new
%            segment starts at each beat with NoPriorBeat = 1) and Comment.
%            RRInterval and HeartRate are empty (NaN) where NoPriorBeat = 1.
%            Arrhythmic beats keep their RRInterval and HeartRate here
%            (nothing is lost); they are left out of the heart rate
%            statistics in the deployment information sheet (below).
%        Processed\<deployment>_Settings.csv
%            The settings used for this deployment. Existing deployments
%            are reopened with these.
%        <deployment>_imported_time_depth_ecg.mat (in the same folder as
%        the data file: Raw or Processed)
%            Time, ECG, depth and acceleration, copied from the data file so
%            later runs load in seconds. Safe to delete; it is rebuilt
%            automatically.
%        HeartRate_Reference_Settings.csv (in the project folder)
%            The settings used for every deployment (sorted by species),
%            for comparison; also the source of starting values and of the
%            "species" ranges shown in the tuning windows.
%        HeartRate_Progress.csv (in the project folder)
%            Who processed and reviewed each deployment, when, how far
%            (checkpoint time), whether each stage is complete and its %
%            complete (PercentageComplete, ReviewPercentageComplete), plus a
%            Comments column that keeps every note added (date, name and
%            role first; notes separated by semicolons). % complete =
%            (last edit - tag on) / (tag off - tag on), updated at every
%            save; 100 once a stage is marked complete. The other columns
%            are only written at Save & finish session.
%        HeartRate_Deployment_Information.csv (in the project folder)
%            One row per deployment, refreshed every time the review is
%            saved: tag on/off and duration, numbers of beats, segments and
%            RR intervals, segment lengths, beats per segment, % of the
%            tag-on period with clean ECG, number of arrhythmias, heart
%            rate (mean, median, SD, min, max), status (from the progress
%            sheet) and the progress comments. Heart rate mean, median and
%            SD are time-weighted: each beat's heart rate is weighted by
%            the length of its RR interval, so the mean = 60 / mean RR (see
%            timeWeightedHR). The heart rate statistics LEAVE OUT the two RR
%            intervals around each arrhythmia (the one ending at the
%            arrhythmic beat and the one after it), as these are not the
%            normal rhythm: one early beat and the pause after it would
%            otherwise set the max and min heart rate.
%
% VALUES IN THIS SCRIPT
%   The FILTERING, AUTOMATIC R-WAVE DETECTION and REVIEW sections start with
%   values (e.g. settings.highPassHz = 1). For a new deployment these are
%   only starting values, used when no deployment of the same species has
%   been processed yet; they are adjusted in the tuning windows. Existing
%   deployments ignore them. The REVIEW section's personal preferences
%   (window length, snap distance, click tolerance, marker gap) are
%   defaults only: once changed in the review panel, your own values are
%   used.
%
% All paths are built relative to this script's location, so the whole
% project folder can be moved or shared without changing any code.
%

%% ---- START: NEW OR EXISTING DEPLOYMENT ----------------------------------
% A popup asks what to do:
%   New deployment: a setup window opens to choose the deployment folder,
%     raw data file, species and columns (nothing is typed into the script).
%   Existing deployment (continue a first pass, or review): pick the
%     deployment folder; every recorded setting is read from its settings
%     sheet, and the overview, tuning windows and automatic detection are
%     skipped.
clear; clc; close all;

% How this run starts. This is not a setting: it is not recorded in the
% settings sheets.
%   'ask'      = a popup asks each run (recommended)
%   'new'      = always a new deployment (setup window)
%   'existing' = always an existing deployment (folder picker)
run.mode = 'ask';

% --- Reopening after "Adjust tag on/off..." in the review window: the same
%     deployment opens again with no popups, and the overview window is
%     shown so the tag times can be changed. reviewAdjustTag leaves this
%     note on the MATLAB root object (groot), which "clear" does not erase;
%     it is read once here and removed.
reopen = [];
if isappdata(groot, 'BEATreopen')
    reopen = getappdata(groot, 'BEATreopen');
    rmappdata(groot, 'BEATreopen');
end
adjustTag = ~isempty(reopen);              % true = this run is "Adjust tag on/off"
if adjustTag, run.mode = 'existing'; end

% --- The project folder: where this script is saved (checked again in PATHS)
try
    projectDir = fileparts(matlab.desktop.editor.getActiveFilename);   % file open in the Editor
catch
    projectDir = '';
end
if isempty(projectDir), projectDir = pwd; end

% --- New or existing?
if strcmp(run.mode, 'ask')
    modeChoice = questdlg(sprintf(['What would you like to do?\n\n' ...
        'New deployment: a setup window opens to choose the folder, file, ' ...
        'species and columns; you are then guided through each step.\n\n' ...
        'Existing deployment: continue a first pass or review. Pick the ' ...
        'deployment folder; everything is read from its saved files.']), ...
        'BEAT', 'New deployment', ...
        'Existing deployment (continue first pass or review)', 'New deployment');
    if isempty(modeChoice)
        error('No option was chosen. Run the script again.');
    end
    if startsWith(modeChoice, 'New')
        run.mode = 'new';
    else
        run.mode = 'existing';
    end
end
if ~any(strcmp(run.mode, {'new', 'existing'}))
    error('run.mode must be ''ask'', ''new'' or ''existing''.');
end
isExisting = strcmp(run.mode, 'existing');
settings   = struct();                     % filled by the setup window or the settings sheet
sheetVals  = struct();                     % recorded settings (existing deployments only)

if isExisting
    % --- Existing deployment: pick its folder, read its settings sheet
    if adjustTag
        depDir = reopen.depDir;            % same deployment as before
    else
        depDir = uigetdir(projectDir, 'Choose the deployment folder to open');
    end
    if isequal(depDir, 0)
        error('No deployment folder was chosen. Run the script again.');
    end
    [~, depName]  = fileparts(depDir);     % the deployment folder's name
    settingsSheet = fullfile(depDir, 'Data', 'Processed', [depName '_Settings.csv']);
    beatsSheet    = fullfile(depDir, 'Data', 'Processed', [depName '_Heartbeats.csv']);
    if ~isfile(settingsSheet) || ~isfile(beatsSheet)
        error(['"%s" does not have a saved settings sheet and Heartbeats file yet:\n' ...
            '  %s\n  %s\nRun it as a new deployment instead.'], ...
            depName, settingsSheet, beatsSheet);
    end
    sheetVals = readSettingsSheet(settingsSheet);
    settings  = useSheetValues(settings, sheetVals);
    settings.deployment = depName;         % always the folder actually chosen
    fprintf('Existing deployment: %s\nSettings read from: %s\n', depName, settingsSheet);
else
    % --- New deployment: setup window (see setupWindow in LOCAL FUNCTIONS)
    settings = setupWindow(projectDir, fullfile(projectDir, 'HeartRate_Reference_Settings.csv'));
    if isempty(settings)
        error('Setup was cancelled. Run the script again.');
    end
    fprintf('New deployment: %s\nData file: %s\nSpecies: %s\n', ...
        settings.deployment, settings.rawFile, settings.species);
end

% Any setting missing (e.g. a sheet from before acceleration was added)
% counts as empty
for f = {'timeChannel', 'depthChannel', 'accelX', 'accelY', 'accelZ', ...
        'sampleRateHz', 'notes', 'tagOnTime', 'tagOffTime'}
    if ~isfield(settings, f{1}), settings.(f{1}) = []; end
end

%% ---- PATHS (no editing needed) --------------------------------------
% Find the project folder (MATLAB's version of R's here()): the folder that
% contains this script and the deployment folders. Some MATLAB versions run
% a temporary copy of the script (e.g. when there are unsaved changes), so a
% few likely places are checked, and the first one that contains the
% deployment folder is used.
candidates = {fileparts(mfilename('fullpath'))};            % where the script is running from
try
    candidates{end + 1} = fileparts(matlab.desktop.editor.getActiveFilename);   % file open in the Editor
catch
end
candidates{end + 1} = pwd;                                  % MATLAB's current folder

rootDir = '';
for c = 1:numel(candidates)
    if ~isempty(candidates{c}) && isfolder(fullfile(candidates{c}, settings.deployment))
        rootDir = candidates{c};
        break
    end
end
if isempty(rootDir)
    error(['Could not find the deployment folder "%s".\nFolders checked:\n  %s\n' ...
        'Make sure the script is saved in the project folder, and that ' ...
        'settings.deployment is spelled exactly like the folder name.'], ...
        settings.deployment, strjoin(candidates(~cellfun('isempty', candidates)), '\n  '));
end
fprintf('Project folder: %s\n', rootDir);

paths.root      = rootDir;
paths.processed = fullfile(rootDir, settings.deployment, 'Data', 'Processed');

% The data file (settings.rawFile) can be in Processed or Raw. Processed is
% checked first; if the same file name is in both, the one in Processed is
% used. paths.raw is the full path of the file actually used.
inProcessed = fullfile(paths.processed, settings.rawFile);
inRaw       = fullfile(rootDir, settings.deployment, 'Data', 'Raw', settings.rawFile);
if isfile(inProcessed)
    paths.raw = inProcessed;
    if isfile(inRaw)
        fprintf('Note: %s is in both Processed and Raw; using the one in Processed.\n', ...
            settings.rawFile);
    end
elseif isfile(inRaw)
    paths.raw = inRaw;
else
    error(['Data file not found in Processed or Raw:\n  %s\n  %s\n' ...
        'Check settings.deployment and settings.rawFile.'], inProcessed, inRaw);
end
fprintf('Data file: %s\n', paths.raw);
if ~isfolder(paths.processed)
    mkdir(paths.processed);
    fprintf('Created output folder: %s\n', paths.processed);
end

%% ---- TOOLBOX CHECK ---------------------------------------------------
% Filtering and peak detection later on need the Signal Processing Toolbox.
if isempty(ver('signal'))
    warning(['Signal Processing Toolbox is not installed. It will be needed ' ...
        'for filtering and peak detection. Install via Home > Add-Ons.']);
else
    fprintf('Signal Processing Toolbox: found\n');
end

%% ---- IMPORT -------------------------------------------------------------
% Reads time, ECG, depth and acceleration from the raw text file. Three kinds of file are
% recognized automatically:
%   1. LabChart "Export As Text" with the block header: column names come
%      from the ChannelTitle line, and the first (unnamed) column is time,
%      which the script calls 'Time'.
%   2. A file with one row of column names above the numbers
%      (e.g. Time,ECG,Depth). If there are several lines above the numbers,
%      the last one is taken as the column names.
%   3. A file of numbers only (no column names).
% Columns may be separated by tabs, commas or spaces. The columns to use
% come from the setup window (new deployment) or the settings sheet
% (existing deployment), by name or by column number. Time must be in
% seconds. ECG is required; depth is optional (none: the Depth column is
% left empty, NaN, and there is no depth strip). Acceleration is optional
% too: each axis chosen is added to the data as AccX, AccY or AccZ.
% Sampling rate: worked out from the time column (the typical gap between
% consecutive times). If there is no time column, it is the rate entered
% in the setup window, and times are counted from 0 s at the first row.
% The file type, the columns used and the sampling rate are printed in the
% Command Window on every run, so they can be checked.
%
% The first run reads the text file (slow) and saves a .mat copy of just
% the time, depth and ECG columns next to the text file (Raw or Processed)
% (<deployment>_imported_time_depth_ecg.mat). Later runs load that copy
% instead (fast). If the text file has been modified since the copy was
% saved (e.g. a re-export), a popup asks whether to re-import it. The copy
% is also rebuilt automatically if the raw file name or any column setting
% changes. To force a fresh import, delete that .mat file.
cacheFile = fullfile(fileparts(paths.raw), ...                      % same folder as the data file
    [settings.deployment '_imported_time_depth_ecg.mat']);

% The column settings for this run, as one line of text, so the saved copy
% can be checked against them
channelKey = sprintf('time=%s | ecg=%s | depth=%s | acc=%s/%s/%s | rate=%s', ...
    settingToText(settings.timeChannel), settingToText(settings.ecgChannel), ...
    settingToText(settings.depthChannel), settingToText(settings.accelX), ...
    settingToText(settings.accelY), settingToText(settings.accelZ), ...
    settingToText(settings.sampleRateHz));

useCache = isfile(cacheFile);              % is there a saved copy?

if useCache
    % If the raw text file was modified after the saved copy was made,
    % ask whether to re-import it.
    rawInfo   = dir(paths.raw);
    cacheInfo = dir(cacheFile);
    if rawInfo.datenum > cacheInfo.datenum
        reimportChoice = questdlg(['The raw data file has changed since it was last ' ...
            'imported. Re-import it?'], ...
            'Newer raw file found', ...
            'Re-import', 'Use saved copy', 'Re-import');
        if strcmp(reimportChoice, 'Re-import')
            useCache = false;
        else
            fprintf('Using saved copy. It may not match the newer raw file.\n');
        end
    end
end

if useCache
    cached = load(cacheFile);
    % Re-read the text file if the saved copy came from a different raw
    % file, or used different column settings, than this run
    if ~isfield(cached, 'rawFile') || ~strcmp(cached.rawFile, settings.rawFile)
        fprintf('Saved copy came from a different raw file. Re-reading text file.\n');
        useCache = false;
    elseif ~isfield(cached, 'channelKey') || ~strcmp(cached.channelKey, channelKey)
        fprintf('Column settings changed since last import. Re-reading text file.\n');
        useCache = false;
    end
end

if useCache
    data       = cached.data;
    fs         = cached.fs;
    importInfo = cached.importInfo;
    fprintf('Loaded saved import: %s\n', cacheFile);
else
    % --- 1-3) The file's layout: header lines, how columns are separated,
    %     and the column names, if any (see readFileLayout in LOCAL FUNCTIONS)
    L = readFileLayout(paths.raw);
    nHeader  = L.nHeader;   sepChar = L.sepChar;   fileSep  = L.fileSep;
    nCols    = L.nCols;     names   = L.names;     interval = L.interval;
    fileType = L.fileType;

    % --- 4) Which columns hold time, ECG and depth (name or number -> number)
    timeIdx  = findColumn(settings.timeChannel,  names, nCols, 'settings.timeChannel');
    ecgIdx   = findColumn(settings.ecgChannel,   names, nCols, 'settings.ecgChannel');
    depthIdx = findColumn(settings.depthChannel, names, nCols, 'settings.depthChannel');
    accAxes  = {'X', 'Y', 'Z'};
    accIdx   = [findColumn(settings.accelX, names, nCols, 'settings.accelX'), ...
        findColumn(settings.accelY, names, nCols, 'settings.accelY'), ...
        findColumn(settings.accelZ, names, nCols, 'settings.accelZ')];   % 0 = axis not used
    if ecgIdx == 0
        error('settings.ecgChannel must be set (a column name or number).');
    end
    if timeIdx == 0 && isempty(settings.sampleRateHz)
        error(['settings.timeChannel is empty (no time column), so ' ...
            'settings.sampleRateHz is needed (e.g. 250).']);
    end

    % --- 5) Build a read format that keeps only the needed columns
    wanted = unique([timeIdx, ecgIdx, depthIdx, accIdx]);   % sorted = order in the file
    wanted = wanted(wanted > 0);                    % 0 = column not used
    fmt = repmat({'%*f'}, 1, nCols);                % %*f = skip this column
    fmt(wanted) = {'%f'};                           % %f  = keep this column
    fmt = [strjoin(fmt, '') '%*[^\n]'];             % ignore any trailing text (comments)

    % --- 6) Read the data
    fprintf('Reading %s (this may take a few minutes)...\n', settings.rawFile);
    if isempty(sepChar)
        sepArgs = {};                               % spaces: MATLAB's default splitting
    else
        sepArgs = {'Delimiter', sepChar};
    end
    fid = fopen(paths.raw, 'r');
    C = textscan(fid, fmt, sepArgs{:}, 'HeaderLines', nHeader, 'ReturnOnError', true);
    reachedEnd = feof(fid);
    fclose(fid);

    if ~reachedEnd
        warning(['Reading stopped before the end of the file. The file may ' ...
            'contain more than one LabChart block, or a line that is not ' ...
            'numbers. Only the part before it was loaded.']);
    end

    % --- 7) Pick out the columns (textscan returns them in file order)
    n = min(cellfun(@numel, C));                    % same length for every column
    getCol = @(col) C{wanted == col}(1:n);
    ecgVals   = getCol(ecgIdx);
    if depthIdx > 0
        depthVals = getCol(depthIdx);
    else
        depthVals = NaN(n, 1);                      % no depth in this file
    end
    accVals = cell(1, 3);                           % acceleration, one cell per axis
    for a = find(accIdx > 0)                        % only the axes in use
        accVals{a} = getCol(accIdx(a));
    end

    % --- 8) Time (s) and sampling rate
    if timeIdx > 0
        timeVals = getCol(timeIdx);
        fs = 1 / median(diff(timeVals));            % typical gap between samples
        rateNote = 'from the time column';
        if ~isempty(settings.sampleRateHz)
            fprintf(['Note: settings.sampleRateHz (%g) is ignored because the ' ...
                'file has a time column.\n'], settings.sampleRateHz);
        end
        if ~isnan(interval) && abs(1 / fs - interval) > 0.01 * interval
            warning(['The time column gives %g Hz, but the LabChart header says ' ...
                '%g Hz. Check the export.'], fs, 1 / interval);
        end
    else
        fs = settings.sampleRateHz;
        timeVals = (0:n - 1)' / fs;                 % 0, 1/fs, 2/fs, ... seconds
        rateNote = 'from settings.sampleRateHz';
    end
    data = table(timeVals, ecgVals, depthVals, 'VariableNames', {'Time', 'ECG', 'Depth'});
    for a = find(accIdx > 0)                        % only the axes in use
        data.(['Acc' accAxes{a}]) = accVals{a};     % new columns AccX, AccY, AccZ
    end
    clear C timeVals ecgVals depthVals accVals

    % --- 9) Summary of what was read (printed now and on every later run)
    accText = 'none';
    if any(accIdx > 0)
        accParts = arrayfun(@(a) describeColumn(['Acc ' accAxes{a}], accIdx(a), names), ...
            find(accIdx > 0), 'UniformOutput', false);
        accText = strjoin(accParts, '  |  ');
    end
    importInfo = sprintf(['File type: %s (columns separated by %s)\n' ...
        'Columns used: %s  |  %s  |  %s\n' ...
        'Acceleration: %s\n' ...
        'Sampling rate: %g Hz (%s)\n'], fileType, fileSep, ...
        describeColumn('Time',  timeIdx,  names), ...
        describeColumn('ECG',   ecgIdx,   names), ...
        describeColumn('Depth', depthIdx, names), accText, fs, rateNote);

    % --- 10) Save a fast-loading copy, recording where it came from
    rawFile = settings.rawFile;
    save(cacheFile, 'data', 'fs', 'channelKey', 'rawFile', 'importInfo', '-v7.3');
    fprintf('Saved import to: %s\n', cacheFile);
end
fprintf('%s', importInfo);                     % file type, columns used, sampling rate

% --- Basic checks
dt = diff(data.Time);
nIrregular = sum(abs(dt - 1/fs) > 0.5/fs);
fprintf('\nSamples: %d | Sampling rate: %g Hz | Duration: %.2f h\n', ...
    height(data), fs, (data.Time(end) - data.Time(1)) / 3600);
fprintf('Irregular time steps: %d\n', nIrregular);
fprintf('NaN values - ECG: %d, Depth: %d\n', sum(isnan(data.ECG)), sum(isnan(data.Depth)));








%% ---- OVERVIEW PLOT AND TAG ON/OFF -----------------------------------------
% NEW deployment: shows the whole recording, in seconds: acceleration and
% depth strips at the top (if chosen) and the raw ECG below. Type the tag
% on/off times in the boxes (press Enter) or click Set on plot and then
% click the plot; recorded times (if processed before) are pre-filled.
% Continue checks both are set and moves on.

% EXISTING deployment: no window; the recorded tag times are used.
% ADJUST TAG ON/OFF (button in the review): the same window as for a new
% deployment, pre-filled with the current times, with a Keep current times
% button. If beats would fall outside the new times, a popup gives the count
% first; a dated backup of the Heartbeats sheet is saved before anything
% changes. Parts ADDED to the tag-on period get automatic detections
% (REVIEW section); every existing beat is kept exactly as it was.
% The data are then cropped to the tag-on period. Original recording times
% are kept throughout.

t      = data.Time;
tagOn  = settings.tagOnTime;
tagOff = settings.tagOffTime;
oldTagOn  = tagOn;                         % the times before any adjustment
oldTagOff = tagOff;
adjustChanged = false;                     % true = Adjust tag on/off changed the times
adjustAdded   = zeros(0, 2);               % parts added to the tag-on period [from to] (s)

% --- Which thin strips to show above the ECG (top to bottom: acceleration,
% depth). These are reused by the later windows too.
accNames = intersect({'AccX', 'AccY', 'AccZ'}, data.Properties.VariableNames, 'stable');
hasDepth = ~isempty(settings.depthChannel);
nStrips  = ~isempty(accNames) + hasDepth;  % 0, 1 or 2

if isExisting && ~adjustTag
    % --- Existing deployment: no overview window; the recorded times are used
    if isempty(tagOn) || isempty(tagOff) || tagOn < t(1) || tagOff > t(end) || tagOff <= tagOn
        error(['The tag on/off times in the settings sheet (%s - %s s) do not fit ' ...
            'this recording (%.3f to %.3f s).'], settingToText(tagOn), ...
            settingToText(tagOff), t(1), t(end));
    end
    fprintf('\nUsing tag on/off times from the settings sheet: %.3f - %.3f s\n', tagOn, tagOff);
else
    % --- New deployment: recorded times that do not fit this recording are cleared
    if ~isempty(tagOn) && (tagOn < t(1) || tagOn > t(end))
        fprintf('Recorded tag on time (%.3f s) is outside this recording: cleared.\n', tagOn);
        tagOn = [];
    end
    if ~isempty(tagOff) && (tagOff < t(1) || tagOff > t(end))
        fprintf('Recorded tag off time (%.3f s) is outside this recording: cleared.\n', tagOff);
        tagOff = [];
    end
    if ~isempty(tagOn) && ~isempty(tagOff) && tagOff <= tagOn
        fprintf('Recorded tag off time is not after tag on: both cleared.\n');
        tagOn = [];  tagOff = [];
    end

    % --- Build the figure: strips on top, ECG panel below
    overviewFig = figure('Name', 'Overview', 'NumberTitle', 'off', ...
        'Units', 'normalized', 'Position', [0.05 0.1 0.9 0.8]);
    [stripPos, mainPos] = panelLayout(nStrips, 1, 0.14, 0.94, 0.14, 0.03);
    [stripAx, stripLines, stripSigs] = addStrips(overviewFig, stripPos, accNames, hasDepth, data);
    axECG = axes(overviewFig, 'Position', mainPos(1, :));   % tall ECG panel
    hECG  = plot(axECG, NaN, NaN, 'k');    % raw ECG: black, so the tag lines stand out
    ylabel(axECG, 'ECG');
    xlabel(axECG, 'Time (s)');
    grid(axECG, 'on');

    axAll = [stripAx axECG];               % every panel, top to bottom
    axTop = axAll(1);                      % the title goes on the top panel
    linkaxes(axAll, 'x');                  % zoom/pan all panels together
    setTimeOnlyNavigation(overviewFig, axAll);   % zoom/pan change time only
    for s = 1:numel(stripAx)               % always refit y to the visible traces
        keepYFitted(stripAx(s), stripLines([stripLines.Parent] == stripAx(s)));
    end
    keepYFitted(axECG, hECG);
    set(axAll, 'XLim', [t(1) t(end)]);

    % --- Redraw the traces whenever the visible time range changes
    hOverview    = [stripLines hECG];      % every plotted line
    sigsOverview = [stripSigs, {data.ECG}];   % the matching data columns
    addlistener(axECG, 'XLim', 'PostSet', ...
        @(~, ~) refreshTraces(axECG, hOverview, t, sigsOverview, fs));
    refreshTraces(axECG, hOverview, t, sigsOverview, fs);   % first draw

    % --- Tag on/off: type a time, or click Set on plot; then Continue
    if adjustTag
        title(axTop, {['Adjust tag on/off: the current times are shown. Type new times (s) ' ...
            'below and press Enter, or click Set on plot and then click the plot.'], ...
            ['Then Continue. Keep current times changes nothing. Your beats, colours, ' ...
            'x''s and comments are kept; added parts get automatic detections.']});
    else
        title(axTop, ['Tag on/off: type the times (s) below and press Enter, or click ' ...
            'Set on plot and then click the plot. Zoom/pan to check, then click Continue.']);
    end
    bg = overviewFig.Color;
    uicontrol(overviewFig, 'Style', 'text', 'String', 'Tag on (s):', 'Units', 'normalized', ...
        'Position', [0.03 0.025 0.08 0.035], 'HorizontalAlignment', 'right', ...
        'BackgroundColor', bg, 'FontSize', 10);
    S.hOn = uicontrol(overviewFig, 'Style', 'edit', 'String', settingToText(tagOn), ...
        'Units', 'normalized', 'Position', [0.12 0.025 0.09 0.04], 'FontSize', 10, ...
        'Callback', @(src, ~) tagEdited(overviewFig, 'On', src));
    uicontrol(overviewFig, 'Style', 'pushbutton', 'String', 'Set on plot', ...
        'Units', 'normalized', 'Position', [0.22 0.02 0.10 0.05], ...
        'Callback', @(~, ~) setTagTime(overviewFig, 'On'));
    uicontrol(overviewFig, 'Style', 'text', 'String', 'Tag off (s):', 'Units', 'normalized', ...
        'Position', [0.35 0.025 0.08 0.035], 'HorizontalAlignment', 'right', ...
        'BackgroundColor', bg, 'FontSize', 10);
    S.hOff = uicontrol(overviewFig, 'Style', 'edit', 'String', settingToText(tagOff), ...
        'Units', 'normalized', 'Position', [0.44 0.025 0.09 0.04], 'FontSize', 10, ...
        'Callback', @(src, ~) tagEdited(overviewFig, 'Off', src));
    uicontrol(overviewFig, 'Style', 'pushbutton', 'String', 'Set on plot', ...
        'Units', 'normalized', 'Position', [0.54 0.02 0.10 0.05], ...
        'Callback', @(~, ~) setTagTime(overviewFig, 'Off'));
    if adjustTag                           % narrower Continue, plus Keep current times
        uicontrol(overviewFig, 'Style', 'text', 'Units', 'normalized', ...
            'Position', [0.655 0.015 0.115 0.06], 'HorizontalAlignment', 'left', ...
            'BackgroundColor', bg, 'FontSize', 9, 'ForegroundColor', [0.2 0.2 0.6], ...
            'String', {'Typed a time? Press', 'Enter to draw its line.'});
        uicontrol(overviewFig, 'Style', 'pushbutton', 'String', 'Keep current times', ...
            'Units', 'normalized', 'Position', [0.775 0.02 0.10 0.05], ...
            'Tooltip', 'Close without changing the tag on/off times', ...
            'Callback', @(~, ~) keepTags(overviewFig));
        uicontrol(overviewFig, 'Style', 'pushbutton', 'String', 'Continue', ...
            'Units', 'normalized', 'Position', [0.88 0.02 0.10 0.05], 'FontWeight', 'bold', ...
            'BackgroundColor', [0.2 0.45 0.8], 'ForegroundColor', 'w', ...
            'Callback', @(~, ~) finishTags(overviewFig));
    else
        uicontrol(overviewFig, 'Style', 'text', 'Units', 'normalized', ...
            'Position', [0.655 0.015 0.135 0.06], 'HorizontalAlignment', 'left', ...
            'BackgroundColor', bg, 'FontSize', 9, 'ForegroundColor', [0.2 0.2 0.6], ...
            'String', {'Typed a time? Press Enter', 'to draw its line.'});
        uicontrol(overviewFig, 'Style', 'pushbutton', 'String', 'Continue', ...
            'Units', 'normalized', 'Position', [0.80 0.02 0.16 0.05], 'FontWeight', 'bold', ...
            'BackgroundColor', [0.2 0.45 0.8], 'ForegroundColor', 'w', ...
            'Callback', @(~, ~) finishTags(overviewFig));
    end

    % --- Store what the buttons need, inside the figure
    S.axTop    = axTop;                    % panel that holds the title
    S.axAll    = axAll;                    % every panel (tag lines go on all)
    S.axECG    = axECG;
    S.t        = t;
    S.fs       = fs;
    S.tagOn    = tagOn;
    S.tagOff   = tagOff;
    S.accepted = false;
    overviewFig.UserData = S;
    drawTagLines(overviewFig);

    uiwait(overviewFig);                   % pause the script until Continue
    if adjustTag
        % --- Adjust tag on/off: closing the window or Keep current times = no change
        if isvalid(overviewFig) && overviewFig.UserData.accepted
            tagOn  = overviewFig.UserData.tagOn;
            tagOff = overviewFig.UserData.tagOff;
        end
        if isvalid(overviewFig), delete(overviewFig); end
        [tagOn, tagOff, adjustChanged, adjustAdded] = confirmTagAdjust(tagOn, tagOff, ...
            oldTagOn, oldTagOff, beatsSheet, depName);
    else
        if ~isvalid(overviewFig) || ~overviewFig.UserData.accepted
            error('The overview was closed before Continue. Run the script again.');
        end
        tagOn  = overviewFig.UserData.tagOn;
        tagOff = overviewFig.UserData.tagOff;
        delete(overviewFig);               % close it: one window open at a time
    end
    fprintf(['\nTag on/off times used: %.3f - %.3f s\n' ...
        '(recorded in the settings sheets when the review window opens)\n'], tagOn, tagOff);
end                                      % (if ~isExisting)

% --- Crop the data to the tag-on period (original times are kept)
keep = data.Time >= tagOn & data.Time <= tagOff;
data = data(keep, :);

fprintf('Cropped to %.3f - %.3f s: %d samples (%.2f h)\n', ...
    tagOn, tagOff, height(data), (tagOff - tagOn) / 3600);







%% ---- FILTERING ------------------------------------------------------------
% Makes a filtered copy of the ECG, used for beat detection and review.
% The raw ECG (data.ECG) is never changed. Band-pass filter from
% highPassHz to lowPassHz, run forward and then backward (filtfilt) so
% filtered peaks stay at the same times as the raw peaks.
%   NEW deployment: the filter tuning window opens. Change a value (press
%     Enter after typing) and the whole deployment is re-filtered and
%     redrawn. Reset returns to the starting values; Apply & continue uses
%     the current values and moves on.
%   EXISTING deployment: the recorded filter is applied; no window.

% ----- FILTER SETTINGS -----
% Starting values for a NEW deployment, used only if neither this deployment
% nor any other deployment of the same species has been processed before
% (otherwise the starting values come from those, as the window says).
% EXISTING deployments ignore these and use the values recorded in their
% settings sheet. The values used are recorded automatically.
%
% High-pass cutoff (Hz): removes slow drift (baseline wander from breathing,
%   body movement, electrode shifts, depth changes). Raising it flattens the
%   baseline more, but too high can shrink wide/slow QRS complexes.
%   Typical: 0.5-5 Hz.
settings.highPassHz = 1;

% Low-pass cutoff (Hz): removes fast jitter. Lowering it smooths more, but
%   too low can blunt sharp R peaks. Must be below half the sampling rate.
%   Typical: 25-50 Hz.
settings.lowPassHz = 40;

% Filter order: how sharply the filter cuts off around the two cutoffs.
%   Higher = sharper, but can add small ripples ("ringing") next to large
%   peaks. Typical: 2-4; 4 unless there is a reason to change it.
settings.filterOrder = 4;

% Invert ECG: true if R waves point DOWNWARD on this tag. A suggestion is
%   shown each run. Only the filtered copy is flipped; the raw ECG never is.
settings.invertECG = false;

% --- Values actually used: recorded (existing) or starting values (new)
filterFields = {'highPassHz', 'lowPassHz', 'filterOrder', 'invertECG'};
if isExisting
    settings = useSheetValues(settings, sheetVals);
else
    [startVals, startSource] = startingValues(settings, filterFields, paths);
    settings = useSheetValues(settings, startVals);
    fprintf('\nFilter starting values from: %s\n', startSource);
end

% --- Report missing values (NaN). The filter cannot run over gaps, so they
% are filled in temporarily, then set back to NaN in the filtered copy.
nNaN = sum(isnan(data.ECG));
fprintf('\nECG missing values (NaN) in tag-on period: %d (%.3f%%)\n', ...
    nNaN, 100 * nNaN / height(data));
if nNaN > 0
    fprintf('  Filled temporarily for filtering; they stay NaN in the filtered copy.\n');
end

% --- Filter: tuning window (new) or straight away (existing)
if isExisting
    [data.ECG_filtered, polarityNote] = filterECG(data.ECG, fs, settings.highPassHz, ...
        settings.lowPassHz, settings.filterOrder, settings.invertECG);
else
    rangeTxt = speciesRanges(settings, filterFields, paths);   % used for this species
    [tuned, data.ECG_filtered, polarityNote] = filterTuningWindow(data, fs, ...
        settings, startSource, accNames, hasDepth, nStrips, rangeTxt);
    settings = useSheetValues(settings, tuned);   % the values chosen in the window
end
fprintf('Polarity check: largest deflections point %s\n', polarityNote);
fprintf('Filtered ECG: %g-%g Hz band-pass, order %d, zero-phase, inverted: %s\n', ...
    settings.highPassHz, settings.lowPassHz, settings.filterOrder, ...
    mat2str(settings.invertECG));






%% ---- AUTOMATIC R-WAVE DETECTION -------------------------------------------
% Finds the R waves in the filtered ECG (new deployments only).
%   NEW deployment: the detection tuning window opens. Change a value
%     (press Enter after typing) and detection reruns on the whole
%     deployment; the red circles and counts update. Reset returns to the
%     starting values; Apply & continue uses these beats and moves on.
%   EXISTING deployment: skipped; the beats come from the Heartbeats file.
%
% HOW THE DETECTION WORKS (shape and rhythm detector, from version 5.0;
% full details in detectShapeRhythm, near the end of the script)
%   Real beats look alike and come at a steady rhythm; noise peaks do
%   neither. So instead of keeping every peak that stands out enough, the
%   detector:
%   1) Finds every peak that stands out at least a little (half the
%      Stands-out and Steepness ratios below), and gives each a starting
%      score for how much it stands out.
%   2) Rhythm chain: picks the series of peaks with the best total score
%      where each beat interval is close to the one before it, between
%      60 / Max HR and 60 / Min HR seconds apart. A longer gap ends the
%      series and a new one starts (e.g. after a noisy stretch).
%   3) Learns this deployment's BEAT SHAPE (the slope of the ECG around the
%      peak) and typical height from the clearest beats of step 2, locally
%      (within a minute either side), so it follows slow changes.
%   4) Scores every peak again, mainly by how well its shape matches
%      (Shape cut-off), with a soft penalty for a very different height,
%      and runs the rhythm chain again. A local heart-rate estimate (from
%      how often beat-shaped peaks repeat) keeps the chain from settling on
%      half the real heart rate.
%   5) Repeats step 4 with the shape learned from its most confident beats
%      (cleaner than step 2's), which mainly helps noisy recordings.
%   6) Gives each beat a CONFIDENCE (how much better it fits than any other
%      peak in the same beat slot) and drops the unsure ones (Strictness);
%      then removes oversized peaks (e.g. surfacing artefacts).
%   Tested against about 10,000 hand-reviewed beats (pilot whale and four
%   loggerhead turtles): 58% fewer corrections (missed + false beats) than
%   the detector of versions up to 4.2 (which kept every peak passing the
%   stands-out, steepness and width limits), and better on every deployment
%   tested. Only red beats are placed automatically (no greens).

% ----- DETECTION SETTINGS -----
% Starting values for a NEW deployment (adjust them in the tuning window).
% EXISTING deployments ignore these and use the values recorded in their
% settings sheet; settings sheets from before version 5.0 have no
% Strictness or Shape cut-off, and use the values here. The values used are recorded automatically.
% Starting values come from this deployment's own settings sheet (if it was
% processed before), else the most recent deployment of the same species,
% else the values below. Min and Max heart rate are an exception (unless
% this deployment was processed before): they come from the heart rates
% reviewed in the other deployments of the same species, or, if none can
% be found, the widest range used for the species (lowest Min HR, highest
% Max HR in HeartRate_Reference_Settings.csv); see speciesHRBounds.

% ---- Main tab ----

% Minimum heart rate (bpm): the slowest plausible heart rate.
%   Detection: a gap longer than 60 / minHR seconds ends the rhythm chain;
%   the detector starts a new one after it (e.g. 3 bpm = gaps over 20 s).
%   Review: any beat whose gap from the previous beat is longer than
%   60 / minHR seconds is an x. Used when a review starts AND after every
%   edit in the review; it only ever adds x's. Can be changed in the review
%   panel (recorded in the settings sheets).
%   Set it slightly below the slowest real heart rate you expect, so real
%   slow beats (e.g. deep dives) are not flagged.
settings.minHR = 3;

% Maximum heart rate (bpm): two beats can never be closer together than
%   this allows (120 bpm = 0.5 s). Set it slightly above the fastest real
%   heart rate you expect (e.g. at the surface).
settings.maxHR = 20;

% ---- Advanced tab ----

% Strictness: how sure the detector must be before it keeps a beat.
%   Each chosen beat gets a CONFIDENCE: how much better it fits (shape,
%   height and timing in the rhythm) than the next-best peak in the same
%   beat slot (within about a third of a beat interval). If another peak
%   fitted almost as well (e.g. a dense cluster of noise peaks), the
%   confidence is low. Beats with a confidence below Strictness are
%   dropped; you will see them as gaps in the review.
%   0 = keep every beat. 1 (default) dropped about 3% of real beats but
%   30-37% of false peaks in testing. Higher = fewer false beats, more
%   missed. Typical: 0-2.
settings.strictness = 1;

% Shape cut-off: how closely a peak must match the typical beat shape.
%   Every peak's shape (the slope of the filtered ECG within 80 ms either
%   side of its tip) is compared with the typical beat shape for that part
%   of the recording (learned from the clearest beats within a minute
%   either side). The match runs from 1 (identical) to 0 (unrelated).
%   Peaks below the cut-off are penalised, more heavily the further below
%   they fall, so they are rarely chosen. In testing, real beats mostly
%   matched at about 0.95-0.99 and false peaks at about 0.8.
%   Lower it (e.g. 0.75) for recordings where beat shape varies: more beats
%   found, but more false peaks. Raise it (e.g. 0.90): fewer false peaks,
%   more missed. Typical: 0.75-0.90.
settings.shapeCutoff = 0.85;

% Peak measurements (how every peak is measured before the shape and
% rhythm are judged):

% Stands-out ratio (AMPLITUDE): how many times taller a peak must be than
%   the typical background signal nearby. Peaks need only HALF of this to
%   be considered, and standing out more raises their score a little.
%   Raise it if noise bumps get red circles; lower it if small real beats
%   are missed. Typical: 3-20.
settings.minStandOut = 20;

% Steepness ratio (SLOPE): how many times steeper a peak's rise or fall must
%   be than the typical background nearby. R waves are sharp; slower bumps
%   (T waves, movement) are not. Peaks need only HALF of this, as above.
%   Raise it to reject rounded bumps; lower it if real beats are missed.
%   Typical: 3-20.
settings.minSteepness = 3;

% Maximum width (ms): the widest a peak can be and still count as an R wave,
%   measured at half its height above zero (the filtered ECG is centred on
%   zero, so this measures the sharp tip of the R wave). Peaks up to TWICE
%   this are considered. Lower it to reject broad bumps; raise it if
%   real beats are missed for being too wide. Typical: 50-120 ms.
settings.maxWidthMs = 80;

% Noise window (s): how many seconds around each peak are used to judge the
%   "typical background". Shorter adapts faster to noisy patches; longer is
%   steadier. Typical: 3-10 s.
settings.noiseWindowS = 3;

% Oversized-peak filter (removes e.g. surfacing artifacts): a detected beat
%   is removed if its prominence is more than maxRelSize times the median
%   prominence of its neighbouring beats (nNeighbors on each side).
%   Lower maxRelSize to remove more large peaks; raise it if real beats are
%   being removed. Typical: 2-5 times, 3-10 neighbours each side.
settings.maxRelSize = 3;
settings.nNeighbors = 3;


% --- Values actually used, and detection (new deployments only)
detectFields = {'minHR', 'maxHR', 'strictness', 'shapeCutoff', ...
    'minStandOut', 'minSteepness', 'maxWidthMs', 'noiseWindowS', 'maxRelSize', 'nNeighbors'};
if isExisting
    settings = useSheetValues(settings, sheetVals);   % recorded values; no detection
else
    [startVals, startSource] = startingValues(settings, detectFields, paths);
    settings = useSheetValues(settings, startVals);
    fprintf('\nDetection starting values from: %s\n', startSource);

    % Min / max heart rate from the other deployments of this species (not
    % if this deployment was processed before: its own values are kept)
    hrSource = startSource;
    if ~isfile(fullfile(paths.processed, [settings.deployment '_Settings.csv']))
        [hrB, hrSrc] = speciesHRBounds(paths, settings);
        if ~isempty(hrB)
            settings.minHR = hrB.minHR;
            settings.maxHR = hrB.maxHR;
            hrSource = hrSrc;
        end
    end
    fprintf('Min / max heart rate starting values (%g - %g bpm) from: %s\n', ...
        settings.minHR, settings.maxHR, hrSource);

    rangeTxt = speciesRanges(settings, detectFields, paths);   % used for this species
    [tuned, beats, cand, nOversized] = detectionTuningWindow(data, fs, settings, ...
        accNames, hasDepth, nStrips, rangeTxt);
    settings = useSheetValues(settings, tuned);       % the values chosen in the window

    % --- Summary
    fprintf(['Detector: shape and rhythm (heart rate %g - %g bpm, strictness %g, ' ...
        'shape cut-off %g)\n'], settings.minHR, settings.maxHR, ...
        settings.strictness, settings.shapeCutoff);
    fprintf('Peaks in the signal: %d | Detected beats: %d\n', height(cand), height(beats));
    fprintf('Removed as oversized (> %gx neighbouring beats, likely surfacing artifacts): %d\n', ...
        settings.maxRelSize, nOversized);
    if height(beats) > 1
        fprintf('Typical heart rate (median gap between detected beats): %.1f bpm\n', ...
            60 / median(diff(beats.Time)));
    end
end







%% ---- REVIEW: EDIT BEATS AND MARK BREAKS -----------------------------------
% Edits are saved to <deployment>_Heartbeats.csv in the Processed folder
% when you click Save & keep working or Save & finish session (bottom right). Save
% every few minutes: unsaved edits are lost if MATLAB closes unexpectedly.
% The CSV (and the project sheets) can be open in Excel while you work, but
% Excel blocks saving to a file it has open: a popup then names the file;
% close it in Excel and click Retry (your edits are kept either way).
%
% MARKERS
%   Red circle    = certain beat  (Certainty 1)
%   Green circle  = possible beat (Certainty 2; You are ~80% sure that beat is real)
%   Red x         = certain beat with no known beat before it (NoPriorBeat 1).
%                   Its RRInterval and HeartRate are NaN. The next beat
%                   after an x DOES get an RR interval, measured from the x.
%   Orange circle = arrhythmia (Arrhythmia 1): a beat you judge to be out of
%                   the normal rhythm (e.g. an early or extra beat). Always
%                   certain (Certainty 1). An arrhythmia with no known beat
%                   before it is an orange x. Its RR interval and heart rate
%                   are kept in the Heartbeats file, but it and the beat
%                   after it are left out of the heart rate statistics and
%                   of the extreme beats (see Extreme beats tab below).
%   The first beat of the deployment is always an x (nothing comes before it).
%
% MOUSE AND KEYS
%   Click on empty space        -> add a red circle
%   Shift + click               -> add a green circle
%   Ctrl + click                -> add a red x
%   A + click (hold the A key)  -> add an orange circle (arrhythmia)
%   Click on any marker         -> remove it (any color or shape)
%   Shift + click on a marker   -> toggle red (certain) <-> green (possible);
%                                  no change on an x or an arrhythmia (both
%                                  are always certain)
%   A + click on a marker       -> toggle arrhythmia on / off (orange <-> red;
%                                  a green beat becomes an orange one). Keeps
%                                  its comment; x's stay x's (orange x).
%   Ctrl + click on a marker    -> toggle circle <-> x (a green circle becomes
%                                  a red x). The first beat always stays an x,
%                                  and a beat after a gap longer than Min heart
%                                  rate allows turns back into an x.
%                                  Toggled beats keep their comments.
%   Drag / scroll               -> move / zoom in time
%   Shift + drag                -> select a time span (shaded blue band).
%                                  Dragging past the left or right edge of
%                                  the plot scrolls that way (faster the
%                                  further past the edge; hold still to keep
%                                  scrolling), so a span can be longer than
%                                  the window. Stops when you move back
%                                  inside, let go, or reach the recording's
%                                  start or end.
%   Delete or Backspace         -> remove every marker in the selected span;
%                                  the first beat AFTER the span becomes an x
%   Esc (or any click)          -> cancel the selection
%   Left / right arrow keys     -> move back / forward by most of a window
%   Up / down arrow keys        -> next / previous extreme beat (only while
%                                  the Extreme beats tab is open)
%   Z                           -> undo the last edit (repeat to undo more)
%   C (pointer over a marker)   -> add, edit or remove a comment on that beat
%                                  After the comment box closes (OK or
%                                  Cancel), the review window comes back to
%                                  the front, ready for the next key press.
%                                  (beats with a comment get a black ring)
%   %   Hover over a marker         -> label shows its heart rate and RR interval
%                                  (or "no prior beat" for an x), plus its
%                                  comment if it has one
%   Save & keep working button  -> save now and carry on (orange = unsaved
%                                  changes, green = everything saved)
%   Ctrl + S (Cmd + S on a Mac) -> same as Save & keep working
%   Save & finish session button -> save, then offer to check the extreme
%                                  beats (once per session; opens at extreme
%                                  beat 1). Otherwise, or the next time:
%                                  record progress and close
%   Closing the window (X)      -> asks to save first if there are unsaved changes
%   Adjust tag on/off... (Settings tab, not in view-only)
%                               -> save, then change the tag on/off times in
%                                  the overview window; the review reopens
%                                  with beats kept and added parts detected
%   Panel on the right, Settings tab
%                               -> Min heart rate (gaps longer than 60/min HR s
%                                  always become x's, after every edit), your
%                                  preferences, and Change filter... (view the
%                                  data with a different filter; beats stay put)
%   Panel on the right, Extreme beats tab (review only; in a first pass it
%   appears only after Check extreme beats at Save & finish session)
%                               -> a final check of the slowest and fastest
%                                  heart rates, one beat at a time.
%                                  Previous / Next, or the down / up arrow
%                                  keys, go to each one in time order,
%                                  centred and zoomed to about 3 beats on
%                                  each side (counter above the plot, e.g.
%                                  "Extreme beat 5 of 76"). Opening the tab
%                                  goes straight to extreme beat 1 (or back
%                                  to the beat being checked, if you left
%                                  the tab and came back). The beat being
%                                  checked is drawn as a STAR in its own
%                                  colour (red, green or orange); every
%                                  other beat looks as usual. Edit as usual;
%                                  edits are saved as usual. Editing the
%                                  star beat (removing it, or Shift / Ctrl /
%                                  A + click) hides the star: the window is
%                                  then a normal review until Previous /
%                                  Next, which refresh the list from your
%                                  edits and carry on from that beat.
%                                  Percent or Number (menu) is the TOTAL,
%                                  split evenly (5% = 2.5% slowest + 2.5%
%                                  fastest; 100 = 50 slowest + 50 fastest),
%                                  at least 1 at each end. x's are never
%                                  included, nor are arrhythmias and the
%                                  beat after each one (checked separately:)
%                                  Only arrhythmias (tick box): Previous /
%                                  Next go through every arrhythmia instead
%                                  ("Arrhythmia 3 of 12"). Ticking or
%                                  unticking it goes straight to the first
%                                  one of that kind.
%                                  Time range: Set start / Set end, then
%                                  click the plot (or type the times), then
%                                  Crop to range: the view (drag, zoom,
%                                  arrows) and the extreme beats stay inside
%                                  that range until Whole deployment.
%                                  While the tab is open, if something in
%                                  view is far larger than the beats (an
%                                  artefact), the y-axis zooms to the beats.
%   After typing in the panel, press Enter, then click the plot to use the
%   keyboard shortcuts again.
%   When a saved review opens, a popup shows where an unfinished first pass
%   or review reached, and can go there (60 s on each side).
%   New markers snap to the highest point of the filtered ECG near the click.
%   NOTE: MATLAB treats a RIGHT click the same as Ctrl + click (adds a red x,
%   or toggles a marker between circle and x) and a MIDDLE click the same as
%   Shift + click (adds a green circle, or toggles a marker red/green).

% SAVING
%   Save & keep working saves to <deployment>_Heartbeats.csv in the
%   Processed folder, with columns: Time, Certainty, NoPriorBeat,
%   Arrhythmia, RRInterval, HeartRate, Segment, Comment. Heartbeats files
%   from before version 5.0 have no Arrhythmia column: they load with no
%   arrhythmias, and get the column at the next save. The button is orange while
%   there are unsaved changes and green once everything is saved.
%   Save & finish session saves, then (once per session) offers to check
%   the extreme beats first (the window stays open on the Extreme beats tab
%   at extreme beat 1; click Save & finish session again when done). It
%   then asks for progress details (recorded in HeartRate_Progress.csv in
%   the project folder) and closes the window. Every save also updates the
%   % complete columns of the progress sheet and
%   HeartRate_Deployment_Information.csv.

% ---- REVIEW SETTINGS ------------------------------------------------------
% breakFactor and breakNeighbors: values for a NEW deployment. (Min heart
% rate, which also sets the x's, is now in the DETECTION SETTINGS section.)
% EXISTING deployments ignore these and use the values recorded in their
% settings sheet. The personal preferences further down (window length,
% snap distance, click tolerance, marker gap) are defaults: values you
% set in the review panel are used instead.

% PRE-PLACED x's: when a review STARTS from the automatic detections, a
%   beat starts as an x if the gap before it is EITHER:
%     - longer than the slowest plausible heart rate allows (minHR, set in
%       the DETECTION SETTINGS section), OR
%     - more than breakFactor times the typical gap between nearby beats
%       (median of breakNeighbors gaps on each side). This catches single
%       missed beats.
%
% Minimum heart rate (settings.minHR): see the DETECTION SETTINGS section.
%   Any beat whose gap from the previous beat is longer than 60 / minHR
%   seconds is an x, when a review starts and after every edit.

% Break factor: how much longer than the typical nearby gap a gap must be to
%   get an x. Example: beats every 1.5 s, factor 1.5 -> any gap over
%   1.5 x 1.5 = 2.25 s gets an x. One missed beat doubles the gap (3.0 s),
%   so it is caught; normal variation (e.g. 1.4-1.7 s) is not.
%   Lower it to catch more missed beats (but more x's on real slowdowns);
%   raise it for fewer x's on real slowdowns (but some missed beats may be
%   missed). Typical: ~ 1.4-2.
settings.breakFactor = 1.5;

% Break neighbours: how many gaps on each side define the "typical gap".
%   Typical: 3-10.
settings.breakNeighbors = 5;

% --- Values actually used: recorded (existing) or starting values (new)
reviewFields = {'breakFactor', 'breakNeighbors'};   % (minHR: chosen in detection)
if isExisting
    settings = useSheetValues(settings, sheetVals);
else
    [startVals, startSource] = startingValues(settings, reviewFields, paths);
    settings = useSheetValues(settings, startVals);
    fprintf('Review x-placement values from: %s\n', startSource);
end

% Personal preferences: how the review window behaves for you. These are
% defaults only: once you change them in the review panel (Preferences),
% your values are saved for you on this computer and used instead. 

% Review window length (s) when the window first opens. Zoom freely after.
% Really not much of an effect here.
settings.reviewWindowS = 20;

% Snap distance (ms): a new marker is placed on the highest point of the
%   filtered ECG within this distance of your click. Raise it if markers land
%   beside the peak; lower it if they jump to a neighboring bump.
%   Typical: 50-150 ms.
settings.snapMs = 100;

% Click tolerance (pixels): how close a click must be to a marker to count
%   as clicking ON it (which removes it). Raise it if removing markers takes
%   precise aim; lower it if clicks near a marker remove it by accident.
%   Typical: 5-12 px.
settings.clickTolerancePx = 8;


% Marker gap (% of plot height): the space between each peak and its
%   marker, as a percentage of the height of the trace on screen, so it
%   looks the same however far you zoom. Raise it if markers cover the
%   peaks; lower it if they float too far above them. Typical: 2-10.
settings.markerGapPct = 5;


% --- Your saved preferences (set in the review panel) replace the defaults
prefNames = {'reviewWindowS', 'snapMs', 'clickTolerancePx', 'markerGapPct'};
for j = 1:numel(prefNames)
    if ispref('BEAT', prefNames{j})
        settings.(prefNames{j}) = getpref('BEAT', prefNames{j});
    end
end

% ---- Record the settings used: deployment sheet + reference sheet ---------
% Every setting that can change from deployment to deployment is written to:
%   <deployment>\Data\Processed\<deployment>_Settings.csv   (this deployment)
%   HeartRate_Reference_Settings.csv in the project folder    (all deployments,
%     sorted by Species, then Deployment)
% Tag on/off are the times actually used (from the overview or the sheet).
% Columns added in version 5.0 (newIn50) that an older sheet does not have
% yet are simply added, without counting as a difference.
% If this deployment's sheet already exists and any value differs from this
% run, a popup lists the differences and offers to update the sheets,
% continue without updating (e.g. to try a different filter), or stop
% (e.g. to fix a value that was copied into the script incorrectly).
recNames = {'Species', 'Deployment', 'settings.rawFile', 'settings.tagOnTime', ...
    'settings.tagOffTime', 'settings.timeChannel', 'settings.ecgChannel', ...
    'settings.depthChannel', 'settings.accelX', 'settings.accelY', ...
    'settings.accelZ', 'settings.sampleRateHz', ...
    'settings.highPassHz', 'settings.lowPassHz', 'settings.filterOrder', ...
    'settings.invertECG', 'settings.minStandOut', 'settings.minSteepness', ...
    'settings.maxWidthMs', 'settings.noiseWindowS', 'settings.maxHR', ...
    'settings.maxRelSize', 'settings.nNeighbors', 'settings.minHR', ...
    'settings.breakFactor', 'settings.breakNeighbors', 'settings.strictness', ...
    'settings.shapeCutoff', 'Notes'};
recVals  = {settings.species, settings.deployment, settings.rawFile, tagOn, ...
    tagOff, settings.timeChannel, settings.ecgChannel, ...
    settings.depthChannel, settings.accelX, settings.accelY, ...
    settings.accelZ, settings.sampleRateHz, ...
    settings.highPassHz, settings.lowPassHz, settings.filterOrder, ...
    settings.invertECG, settings.minStandOut, settings.minSteepness, ...
    settings.maxWidthMs, settings.noiseWindowS, settings.maxHR, ...
    settings.maxRelSize, settings.nNeighbors, settings.minHR, ...
    settings.breakFactor, settings.breakNeighbors, settings.strictness, ...
    settings.shapeCutoff, settings.notes};
recVals  = cellfun(@settingToText, recVals, 'UniformOutput', false);   % all as text

settingsFile  = fullfile(paths.processed, [settings.deployment '_Settings.csv']);
referenceFile = fullfile(paths.root, 'HeartRate_Reference_Settings.csv');

% --- Compare with this deployment's existing sheet, if there is one
recordSettings = true;                     % false = leave both sheets untouched this run
newIn50 = {'settings.strictness', 'settings.shapeCutoff'};
if isfile(settingsFile)
    old       = readcell(settingsFile, 'Delimiter', ',', 'DatetimeType', 'text');   % keep dates as text
    oldHeader = cellfun(@settingToText, old(1, :), 'UniformOutput', false);
    diffs     = {};
    for c = 1:numel(recNames)
        col = find(strcmp(oldHeader, recNames{c}), 1);
        if isempty(col) && any(strcmp(recNames{c}, newIn50))
            continue                       % new column: added quietly, not a difference
        elseif isempty(col) || size(old, 1) < 2
            oldVal = '(missing)';
        else
            oldVal = settingToText(old{2, col});
        end
        if ~strcmpi(oldVal, recVals{c})                % ignores TRUE vs true
            diffs{end + 1} = sprintf('%s:   sheet = %s,   this run = %s', ...
                recNames{c}, oldVal, recVals{c});        %#ok<AGROW>
        end
    end
    if ~isempty(diffs) && adjustChanged    % only the tag times changed, on purpose
        fprintf('Tag on/off adjusted: updating the settings sheets.\n');
    elseif ~isempty(diffs)
        settingsChoice = questdlg(sprintf(['These settings differ from the saved ' ...
            'settings sheet for %s:\n\n%s\n\n' ...
            'Update sheets: record this run''s settings.\n' ...
            'Continue without updating: use this run''s settings but keep the ' ...
            'saved record unchanged (e.g. to try a different filter).\n' ...
            'Stop: end the run without changing anything.'], settings.deployment, ...
            strjoin(diffs, '\n')), 'Settings differ from saved sheet', ...
            'Update sheets', 'Continue without updating', 'Stop', 'Stop');
        switch settingsChoice
            case 'Update sheets'
                % recordSettings stays true: both sheets are rewritten below
            case 'Continue without updating'
                recordSettings = false;
                fprintf('Continuing WITHOUT updating the settings sheets.\n');
            otherwise                      % 'Stop', or the popup was closed
                error(['Stopped: settings differ from %s\nNothing was changed. Run ' ...
                    'again and choose another option to carry on.'], settingsFile);
        end
    end
end

if recordSettings
    % --- Write this deployment's sheet (header row + one row of values)
    if writeWithRetry(@() writecell([recNames; recVals], settingsFile), settingsFile, ...
            'Run BEAT again later to record the settings.')
        fprintf('Settings recorded in: %s\n', settingsFile);
    end

    % --- Update the reference sheet: replace or add this deployment's row, then sort
    refRows = cell(0, numel(recNames));
    if isfile(referenceFile)
        ref       = readcell(referenceFile, 'Delimiter', ',', 'DatetimeType', 'text');   % keep dates as text
        ref       = cellfun(@settingToText, ref, 'UniformOutput', false);
        refHeader = ref(1, :);
        for r = 2:size(ref, 1)                         % match columns by name
            row = repmat({''}, 1, numel(recNames));
            for c = 1:numel(recNames)
                col = find(strcmp(refHeader, recNames{c}), 1);
                if ~isempty(col), row{c} = ref{r, col}; end
            end
            refRows(end + 1, :) = row;                 %#ok<AGROW>
        end
    end
    refRows(strcmp(refRows(:, 2), settings.deployment), :) = [];   % drop old row for this deployment
    refRows(end + 1, :) = recVals;                                 % add the current one
    sortKey = cellfun(@(s, d) lower([s char(1) d]), refRows(:, 1), refRows(:, 2), ...
        'UniformOutput', false);                                   % Species, then Deployment
    [~, order] = sort(sortKey);
    refRows = refRows(order, :);
    if writeWithRetry(@() writecell([recNames; refRows], referenceFile), referenceFile, ...
            'Run BEAT again later to update the reference sheet.')
        fprintf('Reference sheet updated: %s\n', referenceFile);
    end
end                                        % (if recordSettings)

% ---- Starting beats: saved review or automatic detections -----------------
reviewFile = fullfile(paths.processed, [settings.deployment '_Heartbeats.csv']);
viewOnly   = false;
startFresh = true;
if adjustTag, startFresh = false; end      % Adjust tag on/off: carry on the saved review

if isfile(reviewFile) && ~adjustTag        % (no popup when reopening after Adjust tag on/off)
    if isExisting                          % existing deployment: no Start over
        reviewChoice = questdlg(sprintf(['Saved beats found:\n%s\n\n' ...
            'Continue the review (edit), or view it only?'], reviewFile), ...
            'Existing deployment', 'Continue review', 'View only', 'Continue review');
    else
        reviewChoice = questdlg(sprintf(['A saved review was found:\n%s\n\n' ...
            'Continue it, view it only, or start over from the automatic detections?'], ...
            reviewFile), 'Saved review found', ...
            'Continue review', 'View only', 'Start over', 'Continue review');
    end
    switch reviewChoice
        case 'Continue review'
            startFresh = false;
        case 'Start over'
            confirmChoice = questdlg(sprintf(['Start over?\n\n%s will be OVERWRITTEN ' ...
                'with the automatic detections.\nAll edits made in the current review ' ...
                'will be lost.'], [settings.deployment '_Heartbeats.csv']), ...
                'Confirm overwrite', 'Yes, overwrite', 'Cancel', 'Cancel');
            if ~strcmp(confirmChoice, 'Yes, overwrite')
                startFresh = false;        % cancelled: continue the saved review
                fprintf('Start over cancelled. Continuing the saved review.\n');
            end
        otherwise                          % 'View only', or the popup was closed
            startFresh = false;
            viewOnly   = true;
    end
end

if startFresh
    bTime    = beats.Time;                 % from the automatic detection
    bCert    = ones(size(bTime));          % all start as certain (red)
    bNoPrior = preplaceBreaks(bTime, settings.minHR, ...
        settings.breakFactor, settings.breakNeighbors);
    bComment = repmat({''}, numel(bTime), 1);   % no comments yet
    bArr     = false(numel(bTime), 1);     % the detection never marks arrhythmias
    fprintf('Starting review from %d automatic detections (%d pre-placed x''s).\n', ...
        numel(bTime), sum(bNoPrior));
else
    opts = detectImportOptions(reviewFile);
    if any(strcmp(opts.VariableNames, 'Comment'))
        opts = setvartype(opts, 'Comment', 'string');   % read comments as text
    end
    saved    = readtable(reviewFile, opts);
    bTime    = saved.Time;
    bCert    = saved.Certainty;
    bNoPrior = saved.NoPriorBeat == 1;
    if any(strcmp(saved.Properties.VariableNames, 'Comment'))
        cm = saved.Comment;
        cm(ismissing(cm)) = "";                         % empty cell = no comment
        bComment = cellstr(cm);
    else
        bComment = repmat({''}, numel(bTime), 1);       % older files: no comments
    end
    if any(strcmp(saved.Properties.VariableNames, 'Arrhythmia'))
        bArr = saved.Arrhythmia == 1;                   % NaN (empty) -> false
    else
        bArr = false(numel(bTime), 1);                  % files before 5.0: none
    end
    fprintf('Loaded saved review (%d beats): %s\n', numel(bTime), reviewFile);
end

% ---- Adjust tag on/off: drop beats now outside the tag-on period (the
%      count was confirmed and a backup saved), and add automatic
%      detections in the ADDED parts only. Every other beat keeps its time,
%      colour, x and comment exactly; new beats are red, and only they get
%      pre-placed x's (the first beat of an added start, long gaps).
if adjustChanged
    inWin = bTime >= tagOn & bTime <= tagOff;
    bTime = bTime(inWin);  bCert = bCert(inWin);
    bNoPrior = bNoPrior(inWin);  bComment = bComment(inWin);  bArr = bArr(inWin);
    addT = detectAddedParts(data.Time, data.ECG_filtered, fs, settings, adjustAdded, bTime);
    if ~isempty(addT)
        isNew = [false(numel(bTime), 1); true(numel(addT), 1)];
        [allT, order] = sort([bTime; addT]);
        isNew = isNew(order);
        npNew = preplaceBreaks(allT, settings.minHR, settings.breakFactor, ...
            settings.breakNeighbors);                       % x rules for the new beats
        np = [bNoPrior; false(numel(addT), 1)];
        np = np(order);
        np(isNew) = npNew(isNew);                           % existing beats unchanged
        cert = [bCert; ones(numel(addT), 1)];
        cm   = [bComment(:); repmat({''}, numel(addT), 1)];
        ar   = [bArr; false(numel(addT), 1)];               % new beats: not arrhythmias
        bTime = allT;  bNoPrior = np;  bCert = cert(order);  bComment = cm(order);
        bArr = ar(order);
    end
    for a = 1:size(adjustAdded, 1)
        fprintf('Added %.1f - %.1f s to the tag-on period: %d automatic detection(s).\n', ...
            adjustAdded(a, 1), adjustAdded(a, 2), ...
            sum(addT >= adjustAdded(a, 1) & addT <= adjustAdded(a, 2)));
    end
end

% ---- Any beat after a gap longer than minHR allows is an x (adds x's only)
nNewX = 0;
if ~viewOnly
    [bNoPrior, nNewX] = enforceMinHR(bTime, bNoPrior, settings.minHR);
    if nNewX > 0 && ~startFresh
        fprintf('%d beat(s) after gaps over %.3g s were made x''s (min heart rate %g bpm).\n', ...
            nNewX, 60 / settings.minHR, settings.minHR);
    end
end

% ---- Review window: acceleration/depth strips + filtered ECG with markers --
reviewFig  = figure('Name', ['Review: ' settings.deployment], 'NumberTitle', 'off', ...
    'Units', 'normalized', 'Position', [0.05 0.05 0.9 0.85]);
[stripPos, mainPos] = panelLayout(nStrips, 1, 0.08, 0.87, 0.11, 0.03, 0.78);   % room above for instructions, panel on the right
[rStripAx, rStripLines, rStripSigs] = addStrips(reviewFig, stripPos, accNames, hasDepth, data);
revAxECG = axes(reviewFig, 'Position', mainPos(1, :));

revECG   = plot(revAxECG, NaN, NaN, 'k');
hold(revAxECG, 'on');
revRed   = plot(revAxECG, NaN, NaN, 'o', 'LineStyle', 'none', 'MarkerSize', 7, ...
    'MarkerFaceColor', [0.85 0 0], 'MarkerEdgeColor', [0.85 0 0]);
revGreen = plot(revAxECG, NaN, NaN, 'o', 'LineStyle', 'none', 'MarkerSize', 7, ...
    'MarkerFaceColor', [0 0.6 0], 'MarkerEdgeColor', [0 0.6 0]);
orange   = [1 0.5 0];                              % arrhythmia colour
revOrange = plot(revAxECG, NaN, NaN, 'o', 'LineStyle', 'none', 'MarkerSize', 7, ...
    'MarkerFaceColor', orange, 'MarkerEdgeColor', orange);   % arrhythmia
revX     = plot(revAxECG, NaN, NaN, 'x', 'LineStyle', 'none', 'MarkerSize', 11, ...
    'LineWidth', 2, 'Color', [0.85 0 0]);
revOrangeX = plot(revAxECG, NaN, NaN, 'x', 'LineStyle', 'none', 'MarkerSize', 11, ...
    'LineWidth', 2, 'Color', orange);              % arrhythmia with no prior beat
revStar  = plot(revAxECG, NaN, NaN, 'p', 'LineStyle', 'none', 'MarkerSize', 18, ...
    'MarkerFaceColor', [0.85 0 0], 'MarkerEdgeColor', 'k');   % the beat being checked
                                                   % (Extreme beats tab); colour set per beat
revRing  = plot(revAxECG, NaN, NaN, 'o', 'LineStyle', 'none', 'MarkerSize', 14, ...
    'LineWidth', 1.5, 'Color', 'k');               % black ring = beat has a comment
hold(revAxECG, 'off');
set([revECG revRed revGreen revOrange revX revOrangeX revStar revRing], 'PickableParts', 'none');   % clicks go to the panel itself
revSel = patch(revAxECG, NaN(4, 1), NaN(4, 1), [0.3 0.5 1], ...   % selection band, hidden until used
    'FaceAlpha', 0.2, 'EdgeColor', 'none', 'PickableParts', 'none');

% Hover label: one text box, moved to whichever marker is under the pointer
% (see reviewHover). Shows that beat's heart rate and RR interval, and its
% comment if it has one. Hidden until needed; Interpreter 'none' so
% comments show exactly as typed (e.g. underscores are not subscripts).
revHover = text(revAxECG, NaN, NaN, '', 'Visible', 'off', ...
    'BackgroundColor', [1 1 0.88], 'EdgeColor', [0.4 0.4 0.4], 'Margin', 3, ...
    'FontSize', 9, 'Interpreter', 'none', 'VerticalAlignment', 'middle', ...
    'PickableParts', 'none', 'Clipping', 'off');

ylabel(revAxECG, 'Filtered ECG');
xlabel(revAxECG, 'Time (s)');
grid(revAxECG, 'on');
revAll = [rStripAx revAxECG];              % every panel, top to bottom
linkaxes(revAll, 'x');
setTimeOnlyNavigation(reviewFig, revAll);
for a = revAll                             % MATLAB's own mouse tools are off here;
    a.Interactions = [];                   % dragging and scrolling are handled below
end
for s = 1:numel(rStripAx)                  % always refit y to the visible traces
    keepYFitted(rStripAx(s), rStripLines([rStripLines.Parent] == rStripAx(s)));
end
keepYFitted(revAxECG, [revECG revRed revGreen revOrange revX revOrangeX revStar]);

% --- Everything the mouse/key functions need, stored inside the figure
R.axTop    = revAll(1);                    % top panel: holds the instructions title
R.axECG    = revAxECG;
R.hECG     = revECG;
R.hRed     = revRed;
R.hGreen   = revGreen;
R.hOrange  = revOrange;                    % arrhythmias (orange circles)
R.hX       = revX;
R.hOrangeX = revOrangeX;                   % arrhythmias with no prior beat (orange x's)
R.hStar    = revStar;                      % the beat being checked (Extreme beats tab)
R.t        = data.Time;
R.ecg      = data.ECG_filtered;
R.fs       = fs;
R.time     = bTime;
R.cert     = bCert;
R.noPrior  = bNoPrior;
R.comment  = bComment;                     % one comment per beat ('' = none)
R.arrh     = bArr;                         % true = arrhythmia (orange)
R.hRing    = revRing;                      % black rings on commented beats
R.hHover   = revHover;                     % hover label: heart rate and comment of a beat
R.undo     = {};                           % previous states, for Z (undo)
R.viewOnly = viewOnly;
R.file     = reviewFile;
R.deployment   = settings.deployment;
R.progressFile = fullfile(paths.root, 'HeartRate_Progress.csv');
R.infoFile     = fullfile(paths.root, 'HeartRate_Deployment_Information.csv');
R.species      = settings.species;
R.tagOn        = tagOn;                    % tag times actually used (typed or clicked)
R.tagOff       = tagOff;
R.snapN    = round(settings.snapMs / 1000 * fs);    % snap distance in samples
R.tolPx    = settings.clickTolerancePx;
R.downPos  = [];
R.downType = '';
R.aHeld    = false;                        % true while the A key is held down
R.downA    = false;                        % A was held when the button was pressed
R.downXLim = [];
R.downX    = [];                           % time under the pointer when pressed
R.hSel     = revSel;                       % the selection band
R.selRange = [];                           % selected time span [start end], empty if none
R.unsaved  = false;                        % true = edits not yet saved
R.added    = adjustAdded;                  % parts just added by Adjust tag on/off [from to]
                                           % (s), offered in the where-you-left-off popup
R.hTraces  = [rStripLines revECG];         % strip lines, then the ECG (last)
R.sigs     = [rStripSigs, {data.ECG_filtered}];   % their data (the ECG can be re-filtered)
R.data     = data;                         % for the Change filter window
R.accNames = accNames;
R.hasDepth = hasDepth;
R.nStrips  = nStrips;
R.filter   = struct('highPassHz', settings.highPassHz, 'lowPassHz', settings.lowPassHz, ...
    'filterOrder', settings.filterOrder, 'invertECG', logical(settings.invertECG));
R.rangeTxt = speciesRanges(settings, filterFields, paths);   % ranges used for this species
R.settingsFile  = settingsFile;            % where a new filter is recorded
R.referenceFile = referenceFile;
R.minHR    = settings.minHR;               % gaps longer than 60/minHR s -> x
rngHR      = speciesRanges(settings, {'minHR'}, paths);
R.minHRRange = rngHR.minHR;                % range used for this species
R.snapMs   = settings.snapMs;              % preferences, shown in the panel
R.windowS  = settings.reviewWindowS;
R.markerPct = settings.markerGapPct;       % marker gap, % of plot height
% --- Extreme beats (C1): highlights the slowest and fastest heart rates for
%     a visual check. The highlighting itself is not saved; edits made
%     while it is on are saved as usual.
%     pct     - TOTAL percent flagged, split evenly: pct/2 slowest + pct/2
%               fastest (remembered on this computer, default 5)
%     mode    - 'pct' = flag a percent of the beats (pct); 'num' = flag a
%               number of beats (num), also split evenly: 100 = the 50
%               slowest + the 50 fastest. Chosen in the tab; remembered.
%     num     - TOTAL number of beats flagged in 'num' mode (default 100)
%     Both apply to the whole deployment, or to the cropped range if set.
%     on      - true while the Extreme beats tab is open: the current
%               beat (cur) is drawn as a star. The Settings tab = off.
%     arrOnly - true = "Only arrhythmias" is ticked: Previous / Next go
%               through every arrhythmia instead of the extreme beats.
%     last    - time (s) of the beat that was being checked when it was
%               edited (removed, or changed by Shift / Ctrl / A + click).
%               Editing it hides the star (cur = []) so the window works as
%               a normal review; the next Previous / Next steps on from
%               this time. [] = not in use.
%     cur     - time (s) of the current extreme beat (Previous/Next, up/down
%               arrows), [] = none yet. A time, not an index, so it stays
%               meaningful after edits; if that beat is deleted, Next/Previous
%               carry on from its time.
%     lowCut  - beats at or below this heart rate (bpm) are "slow" extremes
%     highCut - beats at or above this heart rate (bpm) are "fast" extremes
%     The cut-offs are worked out by extremeRecompute and kept fixed between
%     steps; each Previous / Next works them out again from the current
%     beats, so edits made in between count.
R.ext = struct('on', false, 'pct', getpref('BEAT', 'extremePct', 5), ...
    'mode', getpref('BEAT', 'extremeMode', 'pct'), ...
    'num', getpref('BEAT', 'extremeNum', 100), ...
    'lowCut', NaN, 'highCut', NaN, 'cur', [], 'arrOnly', false, 'last', []);
R.crop = [];                               % cropped time range [from to] (s) from the
                                           % Extreme beats tab; [] = whole deployment.
                                           % While set, the view cannot leave it
                                           % (viewBounds) and only its beats are used
                                           % for extreme beats.
R.extOffered = false;                      % true once Save & finish session has offered
                                           % the extreme beats check (asked once only)
R.pickMode = '';                           % 'from' / 'to' after Set start / Set end: the
                                           % next click on the plot sets that time
                                           % instead of editing; '' = normal clicks
R.lastEditTime = [];                       % time (s) of the last edit this session, used
                                           % for % complete; [] = no edit yet
R.progressText = '';                       % stage and % complete shown on the counts line;
                                           % worked out when the window opens and at each save
% --- Auto-scroll during Shift+drag (selecting a span past the plot's edge).
%     MATLAB only reports mouse movement when the mouse moves, so holding
%     the pointer still past the edge needs a timer to keep scrolling. It
%     runs autoScrollStep every 0.05 s while the pointer is past an edge,
%     and is stopped the rest of the time. 'drop' skips a step if the
%     previous one is still drawing, so steps never pile up.
R.scrollPx = 0;                            % pixels past the edge: + right, - left, 0 inside
R.scrollTimer = timer('ExecutionMode', 'fixedSpacing', 'Period', 0.05, ...
    'BusyMode', 'drop', 'Name', 'BEAT auto-scroll', ...
    'TimerFcn', @(~, ~) autoScrollStep(reviewFig));
% Delete the timer when the review window closes (any route), so nothing is
% left running in MATLAB afterwards.
scrollTimer = R.scrollTimer;
reviewFig.DeleteFcn = @(~, ~) deleteTimer(scrollTimer);
reviewFig.UserData = R;

% --- Connect the mouse, keys and Save buttons
reviewFig.WindowButtonDownFcn   = @(~, ~) reviewMouseDown(reviewFig);
reviewFig.WindowButtonMotionFcn = @(~, ~) reviewMouseMove(reviewFig);   % drag to move in time
reviewFig.WindowButtonUpFcn     = @(~, ~) reviewMouseUp(reviewFig);
reviewFig.WindowScrollWheelFcn  = @(~, evt) reviewScroll(reviewFig, evt);   % scroll to zoom in time
reviewFig.WindowKeyPressFcn = @(~, evt) reviewKey(reviewFig, evt);
reviewFig.WindowKeyReleaseFcn = @(~, evt) reviewKeyRelease(reviewFig, evt);   % A let go
R = reviewFig.UserData;
R.hSave = uicontrol(reviewFig, 'Style', 'pushbutton', 'String', 'Save & keep working', ...
    'Units', 'normalized', 'Position', [0.56 0.005 0.22 0.04], 'FontWeight', 'bold', ...
    'Callback', @(~, ~) saveReview(reviewFig));
R.hFinish = uicontrol(reviewFig, 'Style', 'pushbutton', 'String', 'Save & finish session', ...
    'Units', 'normalized', 'Position', [0.79 0.005 0.18 0.04], 'FontWeight', 'bold', ...
    'BackgroundColor', [0.2 0.45 0.8], 'ForegroundColor', 'w', ...
    'Callback', @(~, ~) finishReview(reviewFig));
reviewFig.UserData = R;
reviewPanel(reviewFig);                    % settings panel on the right
updateSaveButton(reviewFig);
updateProgressText(reviewFig);             % stage and % complete on the counts line
                                           % (from the progress sheet; also in view-only)

% --- First draw, starting at the beginning of the tag-on period
addlistener(revAxECG, 'XLim', 'PostSet', @(~, ~) reviewRefresh(reviewFig));
set(revAxECG, 'XLim', [data.Time(1), ...
    min(data.Time(end), data.Time(1) + settings.reviewWindowS)]);
if (startFresh || nNewX > 0 || adjustChanged) && ~viewOnly
    afterEdit(reviewFig);                  % applies the x rules; marks as unsaved
else
    drawReviewMarkers(reviewFig);
end
if ~startFresh
    reviewCheckpointPopup(reviewFig);      % where the last unfinished session reached
end

reviewFig.CloseRequestFcn = @(~, ~) closeReview(reviewFig);   % X: asks to save if needed
uiwait(reviewFig);                         % wait here until the window closes
if isvalid(reviewFig), closeReview(reviewFig); end
if isfile(reviewFile)
    heartbeats = readtable(reviewFile);    % the final datasheet, for later steps
    fprintf('Review closed. %d beats in: %s\n', height(heartbeats), reviewFile);
end

% ---- Adjust tag on/off... was clicked: run this script again on the same
%      deployment (it reads the note left by reviewAdjustTag and shows the
%      overview window). "run" is also used as a variable name above, so it
%      is cleared first to reach MATLAB's run command.
if isappdata(groot, 'BEATreopen')
    fprintf('\nReopening %s to adjust the tag on/off times...\n', settings.deployment);
    scriptFile = [mfilename('fullpath') '.m'];
    clear run
    run(scriptFile);
end




















%% ---- LOCAL FUNCTIONS -------------------------------------------------------
% Helper functions used by the sections above. MATLAB requires these to be
% at the very END of the script, so all new sections go ABOVE this one.


function [tt, yy] = minMaxDecimate(t, y, nPix)
% Reduces a long trace to the min and max of each of ~nPix slices.
% If there are already few enough points, returns them unchanged.
n = numel(t);
if n <= 2 * nPix
    tt = t; yy = y;
    return
end
binSize = floor(n / nPix);
nBins   = floor(n / binSize);
m       = nBins * binSize;
Y  = reshape(y(1:m), binSize, nBins);     % one column per slice
T  = reshape(t(1:m), binSize, nBins);
tt = [T(1, :); T(end, :)];
yy = [min(Y, [], 1); max(Y, [], 1)];
tt = tt(:);
yy = yy(:);
end

function setTagTime(overviewFig, which)
% Set on plot buttons: wait for one click on the plot, snap it to the
% nearest sample, and show it in the matching box. 'which' is 'On' or 'Off'.
S = overviewFig.UserData;
zoom(overviewFig, 'off');                 % turn off zoom/pan so the click registers
pan(overviewFig, 'off');
oldTitle = S.axTop.Title.String;
title(S.axTop, sprintf('Click on the plot to set TAG %s', upper(which)));
[x, ~] = ginput(1);                       % wait for one click
i = round((x - S.t(1)) * S.fs) + 1;       % snap to the nearest sample
i = min(max(i, 1), numel(S.t));
S.(['tag' which]) = S.t(i);               % stores in S.tagOn or S.tagOff
set(S.(['h' which]), 'String', sprintf('%.3f', S.t(i)));   % fill in the box
overviewFig.UserData = S;
drawTagLines(overviewFig);
title(S.axTop, oldTitle);
end

function drawTagLines(overviewFig)
% Draws green (tag on) and red (tag off) vertical lines on every panel.
S = overviewFig.UserData;
delete(findobj(overviewFig, 'Tag', 'tagLine'));   % remove old lines
for ax = S.axAll
    if ~isempty(S.tagOn)
        xline(ax, S.tagOn, '-', 'Tag on', 'Color', [0 0.6 0], ...
            'LineWidth', 1.5, 'Tag', 'tagLine');
    end
    if ~isempty(S.tagOff)
        xline(ax, S.tagOff, '-', 'Tag off', 'Color', [0.8 0 0], ...
            'LineWidth', 1.5, 'Tag', 'tagLine');
    end
end
end

function tagEdited(overviewFig, which, hEdit)
% A tag time was typed in a box: check it and draw its line. An empty box
% clears it; an invalid time puts the previous value back.
S   = overviewFig.UserData;
txt = strtrim(hEdit.String);
v   = str2double(txt);
if isempty(txt)
    S.(['tag' which]) = [];
elseif isnan(v) || v < S.t(1) || v > S.t(end)
    warndlg(sprintf('Tag %s must be a time in seconds between %.3f and %.3f.', ...
        lower(which), S.t(1), S.t(end)), 'Check time', 'modal');
    hEdit.String = settingToText(S.(['tag' which]));   % back to the previous value
    return
else
    S.(['tag' which]) = v;
end
overviewFig.UserData = S;
drawTagLines(overviewFig);
end

function finishTags(overviewFig)
% Continue: checks both tag times are set and in order, then lets the
% script carry on.
S = overviewFig.UserData;
if isempty(S.tagOn) || isempty(S.tagOff)
    warndlg('Please set both Tag on and Tag off before clicking Continue.', 'Missing time');
    return
end
if S.tagOff <= S.tagOn
    warndlg('Tag off must be later than Tag on.', 'Check times');
    return
end
S.accepted = true;
overviewFig.UserData = S;
uiresume(overviewFig);                    % let the script continue
end

function refreshTraces(ax, hLines, t, signals, fs)
% Redraws every panel for the time range currently visible in ax.
% Zoomed out: plots only the min and max of each pixel-wide slice.
% Zoomed in:  plots every sample. Display only - data are not changed.
% hLines:  one plotted line per panel
% signals: the matching data columns, in a cell array {depth, raw, ...}
xl   = ax.XLim;
span = xl(2) - xl(1);
if span > 20
    labelFmt = '%.0f';
elseif span > 2
    labelFmt = '%.1f';
else
    labelFmt = '%.2f';
end
ax.XAxis.Exponent        = 0;              % bottom panel holds the time labels
ax.XAxis.TickLabelFormat = labelFmt;
i1 = max(1, floor((xl(1) - t(1)) * fs) + 1);
i2 = min(numel(t), ceil((xl(2) - t(1)) * fs) + 1);
if i2 <= i1, return; end
pos  = getpixelposition(ax);
nPix = max(100, round(pos(3)));
for k = 1:numel(hLines)
    [tt, yy] = minMaxDecimate(t(i1:i2), signals{k}(i1:i2), nPix);
    set(hLines(k), 'XData', tt, 'YData', yy);
end
for k = 1:numel(hLines)                   % fit each panel to ALL of its lines
    axk = hLines(k).Parent;               % (a panel can hold several, e.g. X/Y/Z)
    fitToVisible(axk, hLines([hLines.Parent] == axk));
end
end

function fitYAxis(ax, y)
% Sets the y-axis of panel ax to fit the values y, with a 5% margin
% above and below, like LabChart's autoscale.
y = y(~isnan(y));                         % ignore missing values
if isempty(y), return; end
lo = min(y);
hi = max(y);
if hi == lo                               % flat line: avoid a zero-height axis
    lo = lo - 1;
    hi = hi + 1;
end
pad = 0.05 * (hi - lo);                   % 5% margin
newLim = [lo - pad, hi + pad];
if any(abs(ax.YLim - newLim) > 1e-9 * max(1, max(abs(newLim))))
    ax.YLim = newLim;                     % only change it if the fit differs
end
end

function setTimeOnlyNavigation(fig, axList)
% Makes zooming and panning change only the time (x) axis. The y-axes are
% then always set by auto-fit, so no peaks get cut off.
z = zoom(fig);  z.Motion = 'horizontal';  % magnifying-glass tool: time only
p = pan(fig);   p.Motion = 'horizontal';  % hand tool: time only
for a = axList
    % Mouse actions that work without picking a tool:
    % drag = pan in time, scroll = zoom in time, hover = data tips
    a.Interactions = [panInteraction('Dimensions', 'x'), ...
        zoomInteraction('Dimensions', 'x'), ...
        dataTipInteraction];
end
end

function keepYFitted(ax, hLines)
% Watches the y-axis of panel ax. If anything else changes it (e.g. MATLAB
% holding the y-axis fixed during a drag), it is refitted straight away
% to everything drawn in hLines (one or more lines/markers).
addlistener(ax, 'YLim', 'PostSet', @(~, ~) fitToVisible(ax, hLines));
end

function fitToVisible(ax, hLines)
% Fits the y-axis of panel ax to the parts of hLines inside the visible
% time range (traces and markers alike). Exception: if the panel has a
% 'yClip' range stored (review window, Extreme beats tab; see
% extremeYClip), the y-axis is set to that range instead, so a huge
% artefact in view does not squash the beats flat.
if isappdata(ax, 'yClip') && ~isempty(getappdata(ax, 'yClip'))
    fitYAxis(ax, getappdata(ax, 'yClip'));
    return
end
xl = ax.XLim;
y  = [];
for h = hLines
    inView = h.XData >= xl(1) & h.XData <= xl(2);
    y = [y, h.YData(inView)];             %#ok<AGROW>
end
fitYAxis(ax, y);
end

function refreshDetection(ax, hTraces, hBeats, t, signals, fs)
% Redraws the traces for the visible time range, then fits the ECG panel
% (the last trace) to include the red beat circles.
refreshTraces(ax, hTraces, t, signals, fs);
fitToVisible(ax, [hTraces(end), hBeats]);
end

function noPrior = preplaceBreaks(time, minHR, factor, k)
% Decides which beats START as x's: the first beat, plus any beat whose gap
% from the previous beat is too long (see REVIEW SETTINGS).
n = numel(time);
noPrior = false(n, 1);
if n == 0, return; end
noPrior(1) = true;                         % nothing before the first beat
gaps = diff(time);                         % gaps(j) = gap before beat j+1
for j = 1:numel(gaps)
    nb = [max(1, j - k) : j - 1, j + 1 : min(numel(gaps), j + k)];   % nearby gaps
    typical = median(gaps(nb));            % NaN if there are no neighbours
    if gaps(j) > 60 / minHR || gaps(j) > factor * typical
        noPrior(j + 1) = true;
    end
end
end

function reviewMouseDown(fig)
% Remembers where and how the mouse button was pressed, which time window
% was showing (for dragging), and the time under the pointer (for selecting).
R = fig.UserData;
R.downPos  = get(groot, 'PointerLocation');   % screen position, in pixels
R.downType = fig.SelectionType;               % 'normal' click, 'extend' Shift, 'alt' Ctrl, 'open' double
R.downXLim = R.axECG.XLim;                    % time window at the moment of pressing
R.downA    = R.aHeld;                         % A held = arrhythmia click
cp = R.axECG.CurrentPoint;
R.downX = cp(1, 1);                           % time under the pointer
fig.UserData = R;
end

function reviewMouseUp(fig)
% On release: if the mouse barely moved it was a click (edit); if it moved,
% it was a drag (pan), which is ignored here. A click on empty space adds a
% marker (plain = red, Shift = green, Ctrl = x, A held = orange
% arrhythmia); a click on a marker removes it (plain), toggles red/green
% (Shift), toggles circle/x (Ctrl) or toggles arrhythmia on/off (A held).
% A held takes priority over Shift and Ctrl.
stopAutoScroll(fig);                                    % releasing always ends auto-scroll
R = fig.UserData;
R.scrollPx = 0;
fig.UserData = R;
if isempty(R.downPos), return; end
moved   = norm(get(groot, 'PointerLocation') - R.downPos);
selType = R.downType;
if R.downA, selType = 'arrhythmia'; end                 % A held: arrhythmia click
R.downPos = [];
fig.UserData = R;
if moved > 3 || strcmp(selType, 'open'), return; end    % drag/selection or double-click: no edit
if ~isempty(R.pickMode)                                 % Set start / Set end: this click sets
    extSetBound(fig);                                   % a range time, nothing is edited
    return                                              % (works in view-only too)
end
if R.viewOnly, return; end                              % view only: no edits
if ~isempty(R.selRange)                                 % a click while a span is selected
    R.selRange = [];                                    % just cancels the selection
    fig.UserData = R;
    reviewTitleAndBand(fig);
    return
end

ax = R.axECG;
cp = ax.CurrentPoint;
xc = cp(1, 1);  yc = cp(1, 2);                          % click position in data units
if xc < ax.XLim(1) || xc > ax.XLim(2) || yc < ax.YLim(1) || yc > ax.YLim(2)
    return                                              % outside the ECG panel
end

R.undo{end + 1} = {R.time, R.cert, R.noPrior, R.comment, R.arrh};   % remember state for undo
if numel(R.undo) > 200, R.undo(1) = []; end

pos = getpixelposition(ax);
tol = R.tolPx * diff(ax.XLim) / pos(3);                 % click tolerance in seconds
[dist, k] = min(abs(R.time - xc));                      % nearest marker
if ~isempty(dist) && dist <= tol
    % Extreme beats tab: editing the beat being checked (the star) hides the
    % star, so the window works as a normal review until Previous / Next,
    % which step on from this beat's time (R.ext.last).
    if R.ext.on && ~isempty(R.ext.cur) && R.time(k) == R.ext.cur
        R.ext.last = R.ext.cur;
        R.ext.cur  = [];
    end
    % --- Clicked ON a marker: remove it
    % --- Clicked ON a marker: what happens depends on the key held.
    %   plain click -> remove it
    %   Shift+click -> toggle certain (red) <-> possible (green). x's are
    %                  always certain, so Shift+click on an x does nothing.
    %   Ctrl+click  -> toggle circle <-> x. A green circle becomes a red
    %   (or right)     x (x's are always certain). The first beat always
    %                  stays an x, and afterEdit's Min heart rate rule turns
    %                  a beat back into an x if the gap before it is too long.
    %                  An arrhythmia stays one (orange circle <-> orange x).
    %   A+click     -> toggle arrhythmia on / off. An arrhythmia is always
    %                  certain, so a green beat becomes certain (orange);
    %                  turned off, it is a red beat. x's stay x's.
    % The beat keeps its time and comment when toggled (only remove deletes
    % it). One undo step was already stored above, so Z reverses any of these.
    switch selType
        case 'arrhythmia'                               % A+click: arrhythmia on / off
            R.arrh(k) = ~R.arrh(k);
            if R.arrh(k), R.cert(k) = 1; end            % arrhythmias are always certain
        case 'extend'                                   % Shift+click: red <-> green
            if R.arrh(k)
                fprintf('Shift+click on an arrhythmia: no change (arrhythmias are always certain).\n');
                R.undo(end) = [];
                fig.UserData = R;
                return
            end
            if R.noPrior(k)
                fprintf('Shift+click on an x: no change (x''s are always certain).\n');
                R.undo(end) = [];                       % nothing changed: drop the undo step
                fig.UserData = R;
                return
            end
            R.cert(k) = 3 - R.cert(k);                  % 1 <-> 2
        case 'alt'                                      % Ctrl+click (or right-click): circle <-> x
            if R.noPrior(k)                             % x -> circle
                if k == 1
                    fprintf('The first beat is always an x (nothing comes before it).\n');
                    R.undo(end) = [];
                    fig.UserData = R;
                    return
                end
                R.noPrior(k) = false;
                if R.time(k) - R.time(k - 1) > 60 / R.minHR
                    fprintf(['This beat stays an x: the gap before it (%.3g s) is longer ' ...
                        'than Min heart rate allows (%.3g s).\n'], ...
                        R.time(k) - R.time(k - 1), 60 / R.minHR);
                end
            else                                        % circle -> x (always certain)
                R.noPrior(k) = true;
                R.cert(k)    = 1;
            end
        otherwise                                       % plain click: remove
            R.time(k) = [];  R.cert(k) = [];  R.noPrior(k) = [];  R.comment(k) = [];
            R.arrh(k) = [];
    end
else
    % --- Clicked on empty space: add a marker at the nearby peak
    i0 = round((xc - R.t(1)) * R.fs) + 1;               % clicked sample
    i1 = max(1, i0 - R.snapN);
    i2 = min(numel(R.t), i0 + R.snapN);
    [~, m] = max(R.ecg(i1:i2));                         % highest point nearby
    newT = R.t(i1 + m - 1);
    if any(abs(R.time - newT) < 0.5 / R.fs)             % a marker is already on that peak
        R.undo(end) = [];
        fig.UserData = R;
        return
    end
    ar = false;                                         % not an arrhythmia
    switch selType
        case 'arrhythmia', c = 1; np = false; ar = true;   % A+click: orange (arrhythmia)
        case 'extend',     c = 2; np = false;           % Shift+click: green circle
        case 'alt',        c = 1; np = true;            % Ctrl+click: red x
        otherwise,         c = 1; np = false;           % plain click: red circle
    end
    R.time    = [R.time; newT];
    R.cert    = [R.cert; c];
    R.noPrior = [R.noPrior; np];
    R.comment = [R.comment; {''}];                      % new beat: no comment
    R.arrh    = [R.arrh; ar];
    [R.time, order] = sort(R.time);                     % keep beats in time order
    R.cert    = R.cert(order);
    R.noPrior = R.noPrior(order);
    R.comment = R.comment(order);
    R.arrh    = R.arrh(order);
end
R.lastEditTime = xc;                                    % for % complete (the click position)
fig.UserData = R;
afterEdit(fig);
end

function reviewKey(fig, evt)
% Arrow keys move through time; Z undoes the last edit; Delete removes a
% selected span; C comments; Esc cancels a selection; Ctrl+S (Cmd+S on a
% Mac) saves, the same as the Save & keep working button; A (held) makes
% the next click an arrhythmia click.
fo = fig.CurrentObject;                    % typing in a panel box: keys belong to the box
if isa(fo, 'matlab.ui.control.UIControl') && strcmp(fo.Style, 'edit'), return; end

% --- Ctrl+S / Cmd+S: Save & keep working. Checked first, so the S key
%     never reaches the switch below. saveReview does nothing in view-only.
%     evt.Modifier lists the modifier keys held ('control', 'command',
%     'shift', 'alt').
if strcmp(evt.Key, 's') && any(ismember(evt.Modifier, {'control', 'command'}))
    saveReview(fig);
    return
end

R    = fig.UserData;
ax   = R.axECG;
span = diff(ax.XLim);
switch evt.Key
    case 'rightarrow'
        newLim = ax.XLim + 0.8 * span;
    case 'leftarrow'
        newLim = ax.XLim - 0.8 * span;
    case 'uparrow'                                       % next extreme beat
        extremeStep(fig, +1);                            % (Extreme beats tab open only)
        return
    case 'downarrow'                                     % previous extreme beat
        extremeStep(fig, -1);
        return
    case 'z'
        if R.viewOnly || isempty(R.undo), return; end
        [R.time, R.cert, R.noPrior, R.comment, R.arrh] = deal(R.undo{end}{:});   % restore previous state
        R.undo(end) = [];
        fig.UserData = R;
        afterEdit(fig);
        return
    case {'delete', 'backspace'}
        if R.viewOnly || isempty(R.selRange), return; end
        inSel = R.time >= R.selRange(1) & R.time <= R.selRange(2);   % markers in the span
        if any(inSel)
            if R.ext.on && ~isempty(R.ext.cur) && any(R.time(inSel) == R.ext.cur)
                R.ext.last = R.ext.cur;            % the star beat was deleted: hide
                R.ext.cur  = [];                   % the star until Previous / Next
            end
            R.undo{end + 1} = {R.time, R.cert, R.noPrior, R.comment, R.arrh};   % one undo step
            if numel(R.undo) > 200, R.undo(1) = []; end
            R.time(inSel) = [];  R.cert(inSel) = [];  R.noPrior(inSel) = [];
            R.comment(inSel) = [];  R.arrh(inSel) = [];
            R.lastEditTime = R.selRange(2);                          % % complete: right edge of the span
            nextBeat = find(R.time > R.selRange(2), 1);              % first beat after the span
            if ~isempty(nextBeat), R.noPrior(nextBeat) = true; end   % becomes an x
        end
        R.selRange = [];
        fig.UserData = R;
        afterEdit(fig);                                              % redraw (button turns orange)
        return
    case 'c'
        editComment(fig);                                    % comment on the beat under the pointer
        return
    case 'a'                                                 % A held: the next click is an
        R.aHeld = true;                                      % arrhythmia click (reviewMouseDown)
        fig.UserData = R;                                    % (let go: reviewKeyRelease)
        return
    case 'escape'
        R.selRange = [];
        fig.UserData = R;
        if ~isempty(R.pickMode), extPickBound(fig, ''); end   % cancel Set start / Set end
        reviewTitleAndBand(fig);
        return
    otherwise
        return
end
newLim = clampToView(R, newLim);                        % stay inside the recording (or crop)
ax.XLim = newLim;
end

function reviewKeyRelease(fig, evt)
% A key let go: clicks are normal clicks again (see the 'a' case in
% reviewKey). MATLAB has no "is this key held?" test for a mouse click, so
% the A key's state is tracked from its press and release.
if strcmp(evt.Key, 'a') && isvalid(fig)
    R = fig.UserData;
    R.aHeld = false;
    fig.UserData = R;
end
end

function afterEdit(fig)
% Runs after every change: the first beat, and every beat after a gap
% longer than 60/minHR s, is an x; the Save button
% turns orange (unsaved changes), and the markers are redrawn.
R = fig.UserData;
R.noPrior = enforceMinHR(R.time, R.noPrior, R.minHR);   % long gaps -> x
if ~isempty(R.noPrior), R.noPrior(1) = true; end
R.unsaved = true;
fig.UserData = R;
updateSaveButton(fig);
drawReviewMarkers(fig);
updateExtremeText(fig);                    % Extreme beats count (same cut-offs)
end

function ok = saveReview(fig)
% Writes the heartbeat datasheet (CSV). Returns true if it was saved. If
% the file cannot be written (usually because it is open in Excel), a
% popup asks you to close it and click Retry (see writeWithRetry); Skip
% keeps the edits in the window, unsaved.
R  = fig.UserData;
ok = false;
if R.viewOnly, return; end
T = buildHeartbeatTable(R.time, R.cert, R.noPrior, R.arrh, R.comment);
if ~writeWithRetry(@() writetable(T, R.file), R.file, ...
        'Your edits are kept in the window (unsaved): click Save again later.')
    return
end
ok = true;
R.unsaved = false;
fig.UserData = R;
updateSaveButton(fig);
fprintf('Saved %d beats to %s\n', numel(R.time), R.file);
printSegmentSummary(R.time, R.noPrior, R.t(end) - R.t(1));
updateDeploymentInfo(fig);                 % refresh HeartRate_Deployment_Information.csv
saveProgressPercent(fig);                  % % complete -> HeartRate_Progress.csv
updateProgressText(fig);                   % stage and % complete on the counts line
end

function closeReview(fig)
% Runs when the window's X is clicked. If there are unsaved changes, asks
% whether to save them first.
R = fig.UserData;
if ~R.viewOnly && R.unsaved
    closeChoice = questdlg('There are unsaved changes. Save them before closing?', ...
        'Unsaved changes', 'Save', 'Close without saving', 'Cancel', 'Save');
    switch closeChoice
        case 'Save'
            if ~saveReview(fig), return; end   % save failed: keep the window open
        case 'Close without saving'
            % unsaved edits are discarded
        otherwise                              % Cancel, or the popup was closed
            return
    end
end
delete(fig);
end

function T = buildHeartbeatTable(time, cert, noPrior, arrh, comment)
% The final datasheet: one row per beat.
%   Arrhythmia = 1 if marked as an arrhythmia (orange), else 0. Its
%                RRInterval and HeartRate are kept as for any beat.
%   RRInterval = time since the previous beat (s); NaN for x's
%   HeartRate  = 60 / RRInterval (bpm);          NaN for x's
%   Segment    = 1, 2, 3, ...: a new segment starts at every x, so each
%                segment is a stretch of beats with no known gap in it
%   Comment    = the beat's comment (empty if none)
if isempty(time)
    rr  = zeros(0, 1);
    seg = zeros(0, 1);
else
    rr = [NaN; diff(time)];
    rr(noPrior) = NaN;
    np = noPrior(:);
    np(1) = true;                          % the first beat always starts segment 1
    seg = cumsum(np);                      % +1 at every x
end
T = table(time, cert, double(noPrior), double(arrh(:)), rr, 60 ./ rr, seg, comment(:), ...
    'VariableNames', {'Time', 'Certainty', 'NoPriorBeat', 'Arrhythmia', 'RRInterval', ...
    'HeartRate', 'Segment', 'Comment'});
end

function drawReviewMarkers(fig)
% Places red circles, green circles, red x's, orange circles and x's
% (arrhythmias) and, while the Extreme beats tab is open, a star on the beat
% being checked (in its own colour, instead of its usual marker). Then
% updates the title and selection band, and refits the y-axis.
R   = fig.UserData;
set(R.hHover, 'Visible', 'off');                        % markers moving: hide any hover label
setappdata(R.axECG, 'yClip', extremeYClip(R));          % Extreme beats tab: y zoomed to the
                                                        % beats if an artefact would squash them
idx = round((R.time - R.t(1)) * R.fs) + 1;              % sample of each beat
idx = min(max(idx, 1), numel(R.t));
y   = R.ecg(idx) + markerOffset(R);                     % just above the peak
isX      = R.noPrior;
arr      = R.arrh;
isRed    = ~isX & ~arr & R.cert == 1;
isGreen  = ~isX & ~arr & R.cert == 2;
isOrange = ~isX & arr;                                  % arrhythmia
isXRed   = isX & ~arr;
isXOr    = isX & arr;                                   % arrhythmia with no prior beat
% Extreme beats tab open: the beat being checked (R.ext.cur) is a star in
% its own colour (orange arrhythmia, green possible, else red), drawn
% instead of its usual marker. Every other beat looks as usual.
isStar = false(size(isRed));
if R.ext.on && ~isempty(R.ext.cur)
    isStar = R.time == R.ext.cur;
end
if any(isStar)
    k = find(isStar, 1);
    if arr(k)
        starColour = [1 0.5 0];
    elseif R.cert(k) == 2
        starColour = [0 0.6 0];
    else
        starColour = [0.85 0 0];
    end
    set(R.hStar, 'MarkerFaceColor', starColour);
    [isRed, isGreen, isOrange, isXRed, isXOr] = deal(isRed & ~isStar, ...
        isGreen & ~isStar, isOrange & ~isStar, isXRed & ~isStar, isXOr & ~isStar);
end
set(R.hStar,    'XData', R.time(isStar),   'YData', y(isStar));
set(R.hRed,     'XData', R.time(isRed),    'YData', y(isRed));
set(R.hGreen,   'XData', R.time(isGreen),  'YData', y(isGreen));
set(R.hOrange,  'XData', R.time(isOrange), 'YData', y(isOrange));
set(R.hX,       'XData', R.time(isXRed),   'YData', y(isXRed));
set(R.hOrangeX, 'XData', R.time(isXOr),    'YData', y(isXOr));
hasComment = ~cellfun('isempty', R.comment);            % beats with a comment
set(R.hRing,  'XData', R.time(hasComment), 'YData', y(hasComment));
reviewTitleAndBand(fig);
fitToVisible(R.axECG, [R.hECG R.hRed R.hGreen R.hOrange R.hX R.hOrangeX R.hStar]);
end

function reviewMouseMove(fig)
% Runs whenever the mouse moves over the review window.
%   No button pressed -> hover label over a marker (see reviewHover)
%   Shift + drag      -> draws the selection band
%   plain drag        -> moves the window through time
R = fig.UserData;
if isempty(R.downPos)                             % button not pressed:
    reviewHover(fig);                             % show the hover label if over a marker
    return
end
dxPix = get(groot, 'PointerLocation') - R.downPos;
if abs(dxPix(1)) <= 3, return; end                % tiny movement: still counts as a click

if strcmp(R.downType, 'extend') && ~R.viewOnly
    % --- Shift + drag: selection from where the button was pressed to here.
    %     If the pointer is past the left or right edge of the plot, the
    %     selection's end is held at that edge and auto-scroll starts (see
    %     autoScrollStep); its speed depends on how far past the edge the
    %     pointer is, stored in R.scrollPx (pixels; + right, - left).
    cp  = R.axECG.CurrentPoint;                   % works outside the plot too
    xl  = R.axECG.XLim;
    pos = getpixelposition(R.axECG);
    pxPerS = pos(3) / diff(xl);                   % pixels per second on screen
    x = cp(1, 1);
    if x > xl(2)
        R.scrollPx = (x - xl(2)) * pxPerS;        % past the right edge
        x = xl(2);
    elseif x < xl(1)
        R.scrollPx = (x - xl(1)) * pxPerS;        % past the left edge (negative)
        x = xl(1);
    else
        R.scrollPx = 0;                           % inside the plot: no scrolling
    end
    R.selRange = sort([R.downX, x]);
    fig.UserData = R;
    reviewTitleAndBand(fig);
    if R.scrollPx ~= 0
        startAutoScroll(fig);
    else
        stopAutoScroll(fig);
    end
    return
end

% --- Plain drag: move through time
pos    = getpixelposition(R.axECG);               % panel size in pixels
span   = diff(R.downXLim);                        % seconds shown
newLim = R.downXLim - dxPix(1) * span / pos(3);   % pixels moved -> seconds moved
newLim = clampToView(R, newLim);                  % stay inside the recording (or crop)
R.axECG.XLim = newLim;
end

function autoScrollStep(fig)
% One auto-scroll step (run by R.scrollTimer every 0.05 s while a Shift+drag
% selection is held past the edge of the plot). Moves the view toward the
% pointer and stretches the selection to the new edge.
%   Speed (windows per second) = pixels past the edge / 100, kept between
%   0.25 and 4. So: just past the edge = 0.25 window/s, 100 px = 1/s,
%   400 px or more = 4/s. Change the numbers below to tune it.
% Stops when the button is released, the pointer is back inside the plot,
% or the start/end of the recording is reached.
if ~isvalid(fig), return; end
try
    R = fig.UserData;
    if isempty(R.downPos) || R.scrollPx == 0 || ~strcmp(R.downType, 'extend')
        stopAutoScroll(fig);                      % released, or back inside
        return
    end
    ax    = R.axECG;
    xl    = ax.XLim;
    span  = diff(xl);
    speed = min(4, max(0.25, abs(R.scrollPx) / 100));          % windows per second
    step  = sign(R.scrollPx) * speed * span * R.scrollTimer.Period;   % seconds this step
    newLim = xl + step;
    newLim = clampToView(R, newLim);              % stay inside the recording (or crop)
    if isequal(newLim, xl), return; end           % at the start/end: nothing to do
    ax.XLim = newLim;                             % redraws (reviewRefresh listener)

    R = fig.UserData;                             % re-read: the redraw may have updated it
    if R.scrollPx > 0
        edge = newLim(2);                         % selection end follows the edge
    else
        edge = newLim(1);
    end
    R.selRange = sort([R.downX, edge]);
    fig.UserData = R;
    reviewTitleAndBand(fig);
catch err                                         % never leave a broken timer running
    stopAutoScroll(fig);
    fprintf(2, 'Auto-scroll stopped: %s\n', err.message);
end
end

function startAutoScroll(fig)
% Starts the auto-scroll timer if it is not already running.
R = fig.UserData;
if isvalid(R.scrollTimer) && strcmp(R.scrollTimer.Running, 'off')
    start(R.scrollTimer);
end
end

function stopAutoScroll(fig)
% Stops the auto-scroll timer if it is running.
if ~isvalid(fig), return; end
R = fig.UserData;
if isfield(R, 'scrollTimer') && isvalid(R.scrollTimer) && strcmp(R.scrollTimer.Running, 'on')
    stop(R.scrollTimer);
end
end

function deleteTimer(t)
% Stops and deletes a timer (used when the review window closes).
if isvalid(t)
    stop(t);
    delete(t);
end
end

function reviewScroll(fig, evt)
% Scroll wheel zooms in time around the mouse pointer, like the other
% windows: scroll up = zoom in, scroll down = zoom out. The y-axis keeps
% auto-fitting.
R  = fig.UserData;
ax = R.axECG;
xl = ax.XLim;
cp = ax.CurrentPoint;
xc = cp(1, 1);                                    % time under the pointer
if xc < xl(1) || xc > xl(2), xc = mean(xl); end   % pointer outside: zoom around the centre
factor = 1.2 ^ evt.VerticalScrollCount;           % each scroll step zooms 20%
newLim = xc + (xl - xc) * factor;                 % point under the pointer stays put
[lo, hi] = viewBounds(R);                         % the recording, or the cropped range
span = diff(newLim);
if span < 0.5                                     % closest zoom: 0.5 s on screen
    newLim = xc + [-0.25 0.25];
    span   = 0.5;
end
if span >= hi - lo                                % furthest zoom: the whole recording (or crop)
    newLim = [lo hi];
else                                              % stay inside the recording
    if newLim(1) < lo, newLim = [lo, lo + span]; end
    if newLim(2) > hi, newLim = [hi - span, hi]; end
end
ax.XLim = newLim;
end


function reviewTitleAndBand(fig)
% Draws the selection band (if any) and updates the instructions and
% counts shown above the plot.
R = fig.UserData;
if isempty(R.selRange)
    set(R.hSel, 'XData', NaN(4, 1), 'YData', NaN(4, 1));          % hide the band
else
    a = R.selRange(1);  b = R.selRange(2);
    set(R.hSel, 'XData', [a; b; b; a], 'YData', [-1e9; -1e9; 1e9; 1e9]);   % full height
end

isX     = R.noPrior;
isRed   = ~isX & ~R.arrh & R.cert == 1;
isGreen = ~isX & ~R.arrh & R.cert == 2;
if R.viewOnly
    line1 = '\bfVIEW ONLY\rm - editing is switched off';
    line2 = '\bfDrag / scroll:\rm move / zoom in time   |   \bfLeft / right arrows:\rm move';
else
    line1 = ['\bfClick:\rm add red   |   \bfShift+click:\rm add green   |   ' ...
        '\bfCtrl+click:\rm add x   |   \bfA+click:\rm arrhythmia   |   ' ...
        '\bfOn a marker:\rm click removes, \bfShift\rm red\leftrightarrowgreen, ' ...
        '\bfCtrl\rm circle\leftrightarrowx, \bfA\rm arrhythmia on/off'];
    line2 = ['\bfDrag / scroll:\rm move / zoom   |   \bfShift+drag:\rm select a span   |   ' ...
        '\bfArrows:\rm move   |   \bfZ:\rm undo   |   \bfC\rm (pointer over a marker): comment' ...
        '   |   \bfCtrl+S:\rm save'];
end
counts = sprintf('Beats: %d   (red %d   |   green %d   |   x %d   |   arrhythmia %d)', ...
    numel(R.time), sum(isRed), sum(isGreen), sum(isX), sum(R.arrh));   % orange x's count as both
if ~isempty(R.selRange)
    nSel   = sum(R.time >= R.selRange(1) & R.time <= R.selRange(2));
    counts = [counts sprintf('      >>  %d selected: \\bfDelete\\rm to remove, \\bfEsc\\rm to cancel', nSel)];
end
% Line 4: stage and % complete (from the last save), in bold so it stands
% out. The title grows upward from the top of the plot, so this extra line
% pushes the instructions up into the space below the toolbar. A blank
% line is kept when there is no progress text, so the title never jumps.
% While the Extreme beats tab is open, the extreme-beat counter is added to
% this line, e.g. "Extreme beat 5 of 76".
line4 = R.progressText;
extTxt = extremeCounterText(R);
if ~isempty(extTxt)
    if isempty(line4)
        line4 = extTxt;
    else
        line4 = [line4 '   |   ' extTxt];
    end
end
if ~isempty(R.crop)                        % cropped: shown on any tab, as the view is limited
    cropTxt = sprintf('Cropped to %g - %g s', R.crop(1), R.crop(2));
    if isempty(line4), line4 = cropTxt; else, line4 = [line4 '   |   ' cropTxt]; end
end
if isempty(line4)
    line4 = ' ';
else
    line4 = ['\bf' line4];
end
title(R.axTop, {line1, line2, counts, line4}, 'FontWeight', 'normal');
end

function P = progressStatus(R)
% Works out which stage this deployment is in and how far through it is.
% Used for the counts line above the plot (and, from v5.0 A7 step 2, the
% PercentageComplete columns of HeartRate_Progress.csv).
%
%   Stage, from this deployment's row in HeartRate_Progress.csv:
%     ReviewComplete = Yes          -> 'Complete' (always 100%)
%     FirstPassComplete = Yes       -> 'Review'
%     otherwise (or no row yet)     -> 'First pass'
%   Progress point (time in s):
%     the last edit made this session (R.lastEditTime); before any edit,
%     the saved checkpoint for the current stage (CheckpointTime or
%     ReviewCheckpointTime); with neither, tag on (0%).
%   Percent = (point - tag on) / (tag off - tag on) x 100, rounded to a
%     whole number and kept between 0 and 100 (a point before tag on = 0).
%
% Returns a struct:
%   P.stage - 'First pass', 'Review' or 'Complete'
%   P.pct   - whole-number percent, or NaN if tag on/off are not set
%   P.point - the progress point used (s), [] if none
%   P.text  - what the counts line shows, e.g. 'First pass: 42%'
P = struct('stage', 'First pass', 'pct', NaN, 'point', [], 'text', '');

% --- This deployment's row in the progress sheet (if there is one)
fpDone = false;  revDone = false;  cpFirst = NaN;  cpReview = NaN;
if isfile(R.progressFile)
    prog = readcell(R.progressFile, 'Delimiter', ',', 'DatetimeType', 'text');
    prog = cellfun(@settingToText, prog, 'UniformOutput', false);   % all as text
    hdr  = prog(1, :);
    dCol = find(strcmp(hdr, 'Deployment'), 1);
    r    = [];
    if ~isempty(dCol) && size(prog, 1) > 1
        r = find(strcmp(prog(2:end, dCol), R.deployment), 1) + 1;   % row in the sheet
    end
    if ~isempty(r)
        col = @(name) find(strcmp(hdr, name), 1);   % column number by name ([] if missing)
        c = col('FirstPassComplete');    fpDone  = ~isempty(c) && strcmpi(prog{r, c}, 'Yes');
        c = col('ReviewComplete');       revDone = ~isempty(c) && strcmpi(prog{r, c}, 'Yes');
        c = col('CheckpointTime');       if ~isempty(c), cpFirst  = str2double(prog{r, c}); end
        c = col('ReviewCheckpointTime'); if ~isempty(c), cpReview = str2double(prog{r, c}); end
    end                                             % (str2double of '' is NaN = no checkpoint)
end

% --- Complete: always 100%, whatever was edited
if revDone
    P.stage = 'Complete';
    P.pct   = 100;
    P.text  = 'Review complete (100%)';
    return
end

% --- Current stage and its saved checkpoint
if fpDone
    P.stage = 'Review';
    cp      = cpReview;
    label   = 'First pass complete   |   Review';
else
    cp      = cpFirst;
    label   = 'First pass';
end

% --- Progress point: last edit, else saved checkpoint, else tag on
if ~isempty(R.lastEditTime)
    P.point = R.lastEditTime;
elseif ~isnan(cp)
    P.point = cp;
else
    P.point = R.tagOn;
end

% --- Percent (only if tag on/off are usable)
if isempty(R.tagOn) || isempty(R.tagOff) || R.tagOff <= R.tagOn || isempty(P.point)
    P.text = label;                                 % stage only, no percent
    return
end
P.pct  = percentAt(R, P.point);                     % whole number, 0-100
P.text = sprintf('%s: %d%%', label, P.pct);
end

function pct = percentAt(R, t)
% How far time t (s) is through the tag-on period, as a whole-number
% percent kept within 0-100:  (t - tag on) / (tag off - tag on) x 100.
% A time before tag on gives 0, after tag off gives 100. Returns NaN if t
% or the tag on/off times are missing or unusable. Used for the counts line
% (progressStatus) and the PercentageComplete columns (logProgress).
if isempty(t) || isnan(t) || isempty(R.tagOn) || isempty(R.tagOff) || R.tagOff <= R.tagOn
    pct = NaN;
    return
end
pct = min(100, max(0, round(100 * (t - R.tagOn) / (R.tagOff - R.tagOn))));
end

function updateProgressText(fig)
% Recalculates the stage and % complete (progressStatus) and redraws the
% text above the plot. Called when the review window opens and after each
% save, not after every edit, so clicking stays fast.
R = fig.UserData;
P = progressStatus(R);
R.progressText = P.text;
fig.UserData = R;
reviewTitleAndBand(fig);
end

function txt = settingToText(v)
% Turns a setting value into text for the settings sheets, so saved and
% current values can be compared exactly: numbers with up to 10 significant
% digits, true/false as 'true'/'false', and empty or missing values as ''.
% Commas become semicolons so they cannot split a CSV column.
if isempty(v)
    txt = '';
elseif iscell(v)
    txt = settingToText(v{1});
elseif islogical(v)
    txt = mat2str(v(1));
elseif isnumeric(v)
    if isnan(v(1)), txt = ''; else, txt = sprintf('%.10g', v(1)); end
elseif isstring(v)
    if ismissing(v(1)), txt = ''; else, txt = char(v(1)); end
elseif isdatetime(v)                       % a date read from a sheet: keep it as text
    if isnat(v(1)), txt = ''; else, txt = char(v(1), 'yyyy-MM-dd'); end
elseif ischar(v)
    txt = v;
else
    txt = '';                              % e.g. an empty cell read from a CSV
end
txt = strrep(strtrim(txt), ',', ';');
end


function fields = splitFields(line, sepChar)
% Splits one line of the raw file into its fields. sepChar is a tab or a
% comma; empty means "separated by one or more spaces".
if isempty(sepChar)
    fields = regexp(strtrim(line), '\s+', 'split');
else
    fields = strtrim(strsplit(line, sepChar));
end
end

function idx = findColumn(spec, names, nCols, settingName)
% Turns a column setting (a name in quotes, or a column number) into a
% column number. Empty ([] or '') returns 0, meaning "no such column".
if isempty(spec)
    idx = 0;
elseif isnumeric(spec)
    idx = spec(1);
    if idx < 1 || idx > nCols || idx ~= round(idx)
        error('%s = %g, but the file has %d columns.', settingName, idx, nCols);
    end
else
    spec = char(spec);
    if isempty(names)
        error(['%s = ''%s'', but this file has no column names. Use a column ' ...
            'number instead (counting from the left, 1 = first column).'], ...
            settingName, spec);
    end
    idx = find(strcmp(names, spec), 1);
    if isempty(idx)
        list = arrayfun(@(i) sprintf('%d = %s', i, names{i}), 1:numel(names), ...
            'UniformOutput', false);
        error('%s = ''%s'' was not found. Columns in this file:\n  %s', ...
            settingName, spec, strjoin(list, '\n  '));
    end
end
end

function txt = describeColumn(label, idx, names)
% Text such as 'ECG = column 2 (ECG)' for the import summary.
if idx == 0 && strcmp(label, 'Time')
    txt = 'Time = none (built from settings.sampleRateHz)';
elseif idx == 0
    txt = sprintf('%s = none (not in this file)', label);
elseif idx <= numel(names)
    txt = sprintf('%s = column %d (%s)', label, idx, names{idx});
else
    txt = sprintf('%s = column %d', label, idx);
end
end

function printSegmentSummary(time, noPrior, tagOnDuration)
% Prints how the beats split into segments (a segment starts at each x and
% runs to the beat before the next x), and how much of the tag-on period
% the segments cover (from each segment's first beat to its last).
if isempty(time), return; end
np = noPrior(:);
np(1) = true;
seg    = cumsum(np);
segDur = accumarray(seg, time(:), [], @(v) max(v) - min(v));   % seconds per segment
fprintf(['Segments: %d | median length %.1f min | beats cover %.0f%% of ' ...
    'the tag-on period\n'], max(seg), median(segDur) / 60, ...
    100 * sum(segDur) / tagOnDuration);
end


function editComment(fig)
% C key: add, edit or remove the comment on the marker nearest the mouse
% pointer. An empty comment removes it; Cancel changes nothing.
R = fig.UserData;
if R.viewOnly || isempty(R.time), return; end
ax = R.axECG;
cp = ax.CurrentPoint;
xc = cp(1, 1);                                     % time under the pointer
if xc < ax.XLim(1) || xc > ax.XLim(2), return; end
pos = getpixelposition(ax);
tol = 2 * R.tolPx * diff(ax.XLim) / pos(3);        % a little more generous than clicking
[dist, k] = min(abs(R.time - xc));                 % nearest marker
if dist > tol
    fprintf('To comment, hover the pointer over a marker, then press C.\n');
    return
end
% When this function ends by any route (OK, Cancel or no change), bring the
% review window back to the front so the next key press (arrows, Z, C...)
% goes to the review window rather than the Command Window. onCleanup runs
% its function when the variable "backToReview" is deleted, which MATLAB
% does automatically as editComment returns. isvalid guards against the
% window having been closed while the dialog was open.
% (Python note: the equivalent is a try/finally around the dialog that
% raises and focuses the review window.)
backToReview = onCleanup(@() bringToFront(fig)); %#ok<NASGU> kept alive until return
answer = inputdlg(sprintf('Comment for the beat at %.3f s (leave empty to remove):', ...
    R.time(k)), 'Beat comment', [1 70], R.comment(k));
if isempty(answer), return; end                    % Cancel: no change
newComment = strtrim(answer{1});
if strcmp(newComment, R.comment{k}), return; end   % unchanged
R.undo{end + 1} = {R.time, R.cert, R.noPrior, R.comment, R.arrh};   % Z can undo it
if numel(R.undo) > 200, R.undo(1) = []; end
R.comment{k} = newComment;
R.lastEditTime = R.time(k);                        % for % complete: the commented beat
fig.UserData = R;
afterEdit(fig);
end

function bringToFront(fig)
% Brings a window to the front and gives it keyboard focus. Used after
% dialogs that take focus away: the beat comment box (review window) and
% the deployment folder chooser (setup window). Does nothing if the window
% has already been closed.
if isvalid(fig)
    figure(fig);
end
end

function updateSaveButton(fig)
% Colours the Save button: orange = unsaved changes, green = all saved.
% In view-only mode there is nothing to save, so only Close is shown.
R = fig.UserData;
if R.viewOnly
    set(R.hSave, 'Visible', 'off');
    set(R.hFinish, 'String', 'Close');
    return
end
if R.unsaved
    set(R.hSave, 'String', 'Save & keep working (unsaved changes)', ...
        'BackgroundColor', [1 0.6 0.2]);
else
    set(R.hSave, 'String', 'Save & keep working (all saved)', ...
        'BackgroundColor', [0.45 0.8 0.45]);
end
end

function finishReview(fig)
% Save & finish session: saves, then (the first time in a session) offers
% to check the extreme beats BEFORE the progress popups:
%   Check extreme beats -> the window stays open on the Extreme beats tab at
%                          extreme beat 1; nothing is recorded yet. Save &
%                          finish session again then records progress and
%                          closes (without asking about extreme beats again).
%   End session         -> records progress in HeartRate_Progress.csv and
%                          closes, as before.
% So the progress popups are only ever answered once. If the save fails,
% the window stays open.
R = fig.UserData;
if R.viewOnly
    delete(fig);
    return
end
if ~saveReview(fig), return; end

% --- Offer the extreme beats check (once per session)
R = fig.UserData;
if ~R.extOffered
    R.extOffered = true;
    fig.UserData = R;
    checkChoice = questdlg(sprintf(['Your work is saved.\n\nCheck the extreme beats ' ...
        'before finishing? The slowest and fastest heart rates are shown one at a ' ...
        'time, as a star (Extreme beats tab).\n\nWhen you are done, click Save & ' ...
        'finish session again to record your progress and close.']), ...
        'Check extreme beats?', 'Check extreme beats', 'End session', 'End session');
    if strcmp(checkChoice, 'Check extreme beats')
        startExtremeCheck(fig);
        return                             % keep the window open; no progress popups yet
    end
end

logProgress(fig);                          % who / how far / complete? (asked once)
updateDeploymentInfo(fig);                 % again, so status and comments are current
delete(fig);
end

function startExtremeCheck(fig)
% From Save & finish session: opens the Extreme beats tab (adding it first
% if this is a first pass, where it is hidden until now; the Settings tab
% stays too, all in the same window), with highlighting on,
% fresh cut-offs) and goes straight to extreme beat 1 (the first in the
% cropped range, if one is set). Setting SelectedTab in code does not run
% the tab's SelectionChangedFcn, so extTabChanged is called here. The
% first beat is set directly (not via Next), so it never depends on where
% the view happened to be.
bringToFront(fig);
drawnow;                                   % let the popup close and the window redraw
R = fig.UserData;
if isempty(R.hTabExt.Parent)               % first pass: the tab was hidden; add it
    R.hTabExt.Parent = R.hTabGroup;        % back (after Settings), same window
end
R.hTabGroup.SelectedTab = R.hTabExt;
fig.UserData = R;
extTabChanged(fig);                        % highlighting on, fresh cut-offs
R  = fig.UserData;
tf = R.time(extremeFlags(R));              % extreme beats, in time order
if isempty(tf)
    fprintf('No extreme beats here.\n');
    return
end
R.ext.cur = tf(1);                         % extreme beat 1
fig.UserData = R;
extremeShow(fig);
fprintf('Checking extreme beats: 1 of %d. Save & finish session when done.\n', numel(tf));
end

function logProgress(fig)
% After Save & finish session: asks who worked on this deployment, how far
% they got and for an optional comment, then records it in
% HeartRate_Progress.csv in the project folder (one row per deployment;
% first pass and review have their own columns). Comments are never
% overwritten: each new one is added to the end of the Comments column as
% "date name (role): comment", with semicolons between comments.
%
% The checkpoint box is pre-filled with the last edit made this session
% (R.lastEditTime, the same point % complete uses); with no edits, the right
% edge of the current view. The % complete written for the chosen role
% comes from the checkpoint as confirmed in the box, or 100 if the stage is
% marked complete. Columns are found by name (progressColumns).
R = fig.UserData;
role = questdlg('Record this session in the progress sheet as:', ...
    'Progress', 'First pass', 'Review', 'Skip', 'First pass');
if ~any(strcmp(role, {'First pass', 'Review'})), return; end   % Skip, or closed

if ~isempty(R.lastEditTime)
    checkpoint = R.lastEditTime;           % where you last edited this session
else
    checkpoint = R.axECG.XLim(2);          % no edits: right edge of the current view
end
answer = inputdlg({'Your name:', ...
    'Checkpoint time (s): how far through the deployment you worked', ...
    'Comments (optional):'}, ...
    ['Progress: ' role], [1 60], {'', sprintf('%.0f', checkpoint), ''});
if isempty(answer), return; end            % Cancel: nothing recorded
complete = questdlg(sprintf('Is the %s of this deployment complete?', lower(role)), ...
    'Complete?', 'Yes', 'No', 'No');
if isempty(complete), complete = 'No'; end

% --- % complete for this stage: 100 if complete, else from the checkpoint typed
if strcmp(complete, 'Yes')
    pct = 100;
else
    pct = percentAt(R, str2double(answer{2}));
end
if isnan(pct), pctTxt = ''; else, pctTxt = sprintf('%d', pct); end

% --- This role's columns, in the same order as the values below
if strcmp(role, 'First pass')
    names = {'ProcessedBy', 'ProcessedDate', 'CheckpointTime', ...
        'FirstPassComplete', 'PercentageComplete'};
else
    names = {'ReviewedBy', 'ReviewDate', 'ReviewCheckpointTime', ...
        'ReviewComplete', 'ReviewPercentageComplete'};
end
dateStr = char(datetime('today', 'Format', 'yyyy-MM-dd'));
vals = cellfun(@settingToText, {answer{1}, dateStr, answer{2}, complete, pctTxt}, ...
    'UniformOutput', false);               % trims spaces; commas -> semicolons

% --- Read the sheet, fill in this deployment's row, write it back
cols = progressColumns();
c    = @(name) find(strcmp(cols, name), 1);   % column number by name
[rows, k] = readProgressRows(R, cols);
for j = 1:numel(names)
    rows{k, c(names{j})} = vals{j};
end
newComment = settingToText(answer{3});    % trims spaces; commas -> semicolons
if ~isempty(newComment)
    entry = sprintf('%s %s (%s): %s', dateStr, vals{1}, role, newComment);
    cm = c('Comments');
    if isempty(rows{k, cm})
        rows{k, cm} = entry;               % first comment for this deployment
    else
        rows{k, cm} = [rows{k, cm} '; ' entry];   % add to the end, keep the rest
    end
end
if writeProgressRows(R, cols, rows)        % Retry popup if open in Excel
    fprintf('Progress recorded in: %s\n', R.progressFile);
else
    fprintf(2, 'Progress was NOT recorded.\n');
end
end

function saveProgressPercent(fig)
% At every save: writes the current stage's % complete (progressStatus) to
% this deployment's row in HeartRate_Progress.csv, in PercentageComplete
% (first pass) or ReviewPercentageComplete (review). Any stage already marked
% complete gets 100 (this also fills in rows from before these columns
% existed). Nothing else in the row is changed: name, date, checkpoint and
% comments are only written by Save & finish session (logProgress).
% If nothing would change, the sheet is not rewritten. If the sheet cannot
% be written (open in Excel), a popup asks you to close it and click Retry
% (Skip: the next save tries again).
R = fig.UserData;
if R.viewOnly, return; end                 % view only: never write
P    = progressStatus(R);
cols = progressColumns();
c    = @(name) find(strcmp(cols, name), 1);   % column number by name
[rows, k] = readProgressRows(R, cols);
before = rows(k, :);

if strcmpi(rows{k, c('FirstPassComplete')}, 'Yes')
    rows{k, c('PercentageComplete')} = '100';
end
if strcmpi(rows{k, c('ReviewComplete')}, 'Yes')
    rows{k, c('ReviewPercentageComplete')} = '100';
end
if ~isnan(P.pct)
    switch P.stage
        case 'First pass', rows{k, c('PercentageComplete')}       = sprintf('%d', P.pct);
        case 'Review',     rows{k, c('ReviewPercentageComplete')} = sprintf('%d', P.pct);
    end                                    % 'Complete': already 100 above
end

if isequal(rows(k, :), before), return; end   % nothing new: leave the sheet alone
if writeProgressRows(R, cols, rows)           % Retry popup if open in Excel
    fprintf('%% complete recorded in: %s\n', R.progressFile);
end
end

function cols = progressColumns()
% The columns of HeartRate_Progress.csv, in order. Everything that reads or
% writes the sheet finds columns by these names, so a column can be added
% here without breaking anything. Older sheets missing a column get it
% (empty) the next time the sheet is written.
cols = {'Deployment', ...
    'ProcessedBy', 'ProcessedDate', 'CheckpointTime', 'FirstPassComplete', ...
    'PercentageComplete', ...
    'ReviewedBy', 'ReviewDate', 'ReviewCheckpointTime', 'ReviewComplete', ...
    'ReviewPercentageComplete', ...
    'Comments'};
end

function [rows, k] = readProgressRows(R, cols)
% Reads HeartRate_Progress.csv into rows (one per deployment, all as
% text), with columns in the order of cols, matched by column name (missing
% columns come back empty). k is this deployment's row; a new, empty row is
% added if the deployment is not in the sheet yet.
rows = cell(0, numel(cols));
if isfile(R.progressFile)
    old = readcell(R.progressFile, 'Delimiter', ',', 'DatetimeType', 'text');   % keep dates as text
    old = cellfun(@settingToText, old, 'UniformOutput', false);
    for r = 2:size(old, 1)
        row = repmat({''}, 1, numel(cols));
        for cc = 1:numel(cols)
            col = find(strcmp(old(1, :), cols{cc}), 1);
            if ~isempty(col), row{cc} = old{r, col}; end
        end
        rows(end + 1, :) = row;            %#ok<AGROW>
    end
end
k = find(strcmp(rows(:, 1), R.deployment), 1);
if isempty(k)                              % new deployment: add its row
    rows(end + 1, :) = repmat({''}, 1, numel(cols));
    k = size(rows, 1);
    rows{k, 1} = R.deployment;
end
end

function ok = writeProgressRows(R, cols, rows)
% Sorts the deployments alphabetically and writes HeartRate_Progress.csv.
% Returns true if written. If the file cannot be written (usually open in
% Excel), a popup asks you to close it and click Retry (writeWithRetry).
[~, order] = sort(lower(rows(:, 1)));      % deployments in alphabetical order
rows = rows(order, :);
ok = writeWithRetry(@() writecell([cols; rows], R.progressFile), R.progressFile, ...
    'Progress / % complete were not recorded this time (the next save tries again).');
end

function ok = writeWithRetry(writeFcn, file, skipNote)
% Runs writeFcn (which writes file). If it fails, usually because the
% file is open in Excel (Excel locks files it has open), a popup names the
% file and asks you to close it, then click Retry. Retry tries again;
% Skip gives up on this file (skipNote says what that means) and prints a
% red line in the Command Window. Returns true if the file was written.
% Every sheet BEAT writes goes through here, so a file left open in Excel
% is never skipped without you knowing.
% (Python note: a while loop around the write, with a Retry/Skip dialog in
% the except branch.)
[~, name, ext] = fileparts(file);
while true
    try
        writeFcn();
        ok = true;
        return
    catch err
        choice = questdlg(sprintf(['Could not save %s\n\nIt is probably open in ' ...
            'Excel (or another program). Close it there, then click Retry.\n\n' ...
            'Skip: %s\n\nFull path:\n%s\n\n(MATLAB said: %s)'], [name ext], skipNote, ...
            file, err.message), 'Close the file, then Retry', 'Retry', 'Skip', 'Retry');
        if ~strcmp(choice, 'Retry')
            fprintf(2, 'NOT saved: %s. %s\n', file, skipNote);   % red text
            ok = false;
            return
        end
    end
end
end

function [stripPos, mainPos] = panelLayout(nStrips, nMain, bottom, top, stripH, gap, width)
% Works out where each panel goes in a window: nStrips thin strips at the
% top (acceleration, depth) above nMain ECG panels, all the same width.
% Each position is [left bottom width height], as fractions of the window.
%   nStrips : 0, 1 or 2 thin strips (top to bottom: acceleration, depth)
%   nMain   : number of ECG panels below them (1, or 2 in the filter check)
%   bottom  : lowest edge of the bottom panel (room for time labels/buttons)
%   top     : highest edge of the top panel (room for the title above)
%   stripH  : height of a strip when there is only one
%   gap     : space between the strips and the ECG panel(s)
% With one strip, sizes are exactly those used before acceleration was
% added. With two strips, each strip is 80% as tall and the ECG panels are
% a little shorter, so everything fits. With none, ECG fills the space.
left = 0.07;
if nargin < 7, width = 0.9; end            % optional: narrower, to leave room for a panel
stripGap = 0.015;                          % space between two strips
mainGap  = 0.02;                           % space between two ECG panels
if nStrips == 2
    h = 0.8 * stripH;                      % two strips: each a bit thinner
else
    h = stripH;
end

stripPos = zeros(nStrips, 4);
y = top;
for s = 1:nStrips                          % strips, from the top down
    y = y - h;
    stripPos(s, :) = [left y width h];
    y = y - stripGap;
end
if nStrips > 0
    mainTop = y + stripGap - gap;          % below the last strip, plus the gap
else
    mainTop = top;                         % no strips: ECG starts at the top
end

mainH   = (mainTop - bottom - (nMain - 1) * mainGap) / nMain;
mainPos = zeros(nMain, 4);
for m = 1:nMain                            % ECG panels, from the top down
    mainPos(m, :) = [left, mainTop - m * mainH - (m - 1) * mainGap, width, mainH];
end
end


function [stripAx, stripLines, stripSigs] = addStrips(fig, stripPos, accNames, hasDepth, data)
% Creates the thin strips at the top of a window, from the top down:
% acceleration (one coloured line per axis in use) and/or depth. Returns
% the strip panels, their lines and the matching data columns, ready for
% refreshTraces (the lines start empty; refreshTraces fills them).
%   stripPos : strip positions from panelLayout (one row per strip)
%   accNames : acceleration columns in use, e.g. {'AccX','AccY','AccZ'}
%   hasDepth : true if a depth strip should be shown
accColors = struct('AccX', [0.85 0.33 0.10], ...   % X: orange
    'AccY', [0.47 0.67 0.19], ...   % Y: green
    'AccZ', [0.49 0.18 0.56]);      % Z: purple
stripAx    = gobjects(0);
stripLines = gobjects(0);
stripSigs  = {};
s = 0;                                     % strips made so far
if ~isempty(accNames)
    s  = s + 1;
    ax = axes(fig, 'Position', stripPos(s, :));
    hold(ax, 'on');
    labelParts = cell(1, numel(accNames));
    for a = 1:numel(accNames)
        c = accColors.(accNames{a});
        stripLines(end + 1) = plot(ax, NaN, NaN, 'Color', c);   %#ok<AGROW>
        stripSigs{end + 1}  = data.(accNames{a});               %#ok<AGROW>
        labelParts{a} = sprintf('\\color[rgb]{%g %g %g}%s', c, accNames{a}(end));
    end
    hold(ax, 'off');
    ylabel(ax, {'Accel', strjoin(labelParts, ' ')});   % 'X Y Z' in the line colours
    grid(ax, 'on');
    stripAx(end + 1) = ax;
end
if hasDepth
    s  = s + 1;
    ax = axes(fig, 'Position', stripPos(s, :));
    stripLines(end + 1) = plot(ax, NaN, NaN, 'b');
    stripSigs{end + 1}  = data.Depth;
    set(ax, 'YDir', 'reverse');            % deeper = lower on the plot
    ylabel(ax, 'Depth (m)');
    grid(ax, 'on');
    stripAx(end + 1) = ax;
end
set(stripAx, 'XTickLabel', {});            % time labels only on the bottom panel
end


function updateDeploymentInfo(fig)
% Refreshes this deployment's row in HeartRate_Deployment_Information.csv
% (project folder): summary numbers from the beats just saved, plus the
% status and comments from HeartRate_Progress.csv. NumArrhythmias = beats
% marked as arrhythmias; the heart rate columns leave out the RR intervals
% around them (see arrhythmiaAffected). One row per deployment,
% sorted alphabetically by Deployment. Runs after every successful save.
% If the sheet cannot be written (e.g. it is open in Excel), a warning is
% printed; the heartbeat file itself has already been saved.
R = fig.UserData;

% --- Summary numbers from the beats in the window (= the file just saved)
time   = R.time(:);
cert   = R.cert(:);
np     = logical(R.noPrior(:));
nBeats = numel(time);
if nBeats > 0
    np(1)    = true;                       % the first beat always starts segment 1
    seg      = cumsum(np);                 % segment number of each beat
    segDurS  = accumarray(seg, time, [], @(v) max(v) - min(v));   % seconds per segment
    segBeats = accumarray(seg, 1);         % beats per segment
    rr       = [NaN; diff(time)];
    rr(np)   = NaN;                        % no RR interval for x's
    nRR      = sum(~isnan(rr));            % RR intervals (all, for NumRRIntervals)
    % Heart rate statistics leave out the RR intervals around arrhythmias:
    % the one ending at each arrhythmic beat and the one after it (which
    % starts at the arrhythmic beat). They are not the normal rhythm: one
    % early beat and the pause after it would otherwise set the max and min.
    rr(arrhythmiaAffected(R.arrh)) = NaN;
    rrUse    = rr(~isnan(rr));             % RR intervals used for heart rate (s)
    hr       = 60 ./ rrUse;                % heart rate of each of them (bpm)
else
    segDurS = zeros(0, 1);  segBeats = zeros(0, 1);  hr = zeros(0, 1);  rrUse = zeros(0, 1);
    nRR = 0;
end
hrT      = timeWeightedHR(rrUse);          % time-weighted mean, median, SD (see that function)
tagOnDur = R.tagOff - R.tagOn;             % tag-on period (s)
segMin   = segDurS / 60;                   % segment durations in minutes

% --- Status and comments, from this deployment's row in the progress sheet
status   = 'In progress';
comments = '';
if isfile(R.progressFile)
    prog = readcell(R.progressFile, 'Delimiter', ',', 'DatetimeType', 'text');
    prog = cellfun(@settingToText, prog, 'UniformOutput', false);
    hdr  = prog(1, :);
    dCol = find(strcmp(hdr, 'Deployment'), 1);
    r    = [];
    if ~isempty(dCol)
        r = find(strcmp(prog(2:end, dCol), R.deployment), 1) + 1;   % row in the sheet
    end
    if ~isempty(r)
        fpCol  = find(strcmp(hdr, 'FirstPassComplete'), 1);
        revCol = find(strcmp(hdr, 'ReviewComplete'), 1);
        cmCol  = find(strcmp(hdr, 'Comments'), 1);
        if ~isempty(revCol) && strcmpi(prog{r, revCol}, 'Yes')
            status = 'Review complete';
        elseif ~isempty(fpCol) && strcmpi(prog{r, fpCol}, 'Yes')
            status = 'First pass complete';
        end
        if ~isempty(cmCol), comments = prog{r, cmCol}; end
    end
end

% --- This deployment's row (all as text, like the other sheets)
cols = {'Deployment', 'Species', 'Complete', 'TagOnTime_s', 'TagOffTime_s', ...
    'DeploymentDuration_h', 'NumHeartbeats', 'NumCertainBeats', 'NumPossibleBeats', ...
    'NumArrhythmias', 'NumSegments', 'NumRRIntervals', 'MeanSegmentDuration_min', ...
    'MedianSegmentDuration_min', 'SDSegmentDuration_min', 'MeanBeatsPerSegment', ...
    'MedianBeatsPerSegment', 'SDBeatsPerSegment', 'PercentCleanECG', ...
    'MeanHeartRate_bpm', 'MedianHeartRate_bpm', 'SDHeartRate_bpm', ...   % time-weighted;
    ...                                     heart rate: without the intervals around arrhythmias
    'MinHeartRate_bpm', 'MaxHeartRate_bpm', ...   % lowest/highest single interval (quality check)
    'LastUpdated', 'Comments'};
vals = {R.deployment, R.species, status, R.tagOn, R.tagOff, ...
    round(tagOnDur / 3600, 3), ...                          % hours
    nBeats, sum(cert == 1), sum(cert == 2), sum(R.arrh), numel(segDurS), nRR, ...
    twoDecimals(mean(segMin)), twoDecimals(median(segMin)), twoDecimals(std(segMin)), ...
    twoDecimals(mean(segBeats)), twoDecimals(median(segBeats)), twoDecimals(std(segBeats)), ...
    twoDecimals(100 * sum(segDurS) / tagOnDur), ...         % % of tag-on with clean ECG
    twoDecimals(hrT.mean), twoDecimals(hrT.median), twoDecimals(hrT.sd), ...   % time-weighted
    twoDecimals(min(hr)), twoDecimals(max(hr)), ...   % no x's, no intervals around arrhythmias
    char(datetime('today', 'Format', 'yyyy-MM-dd')), comments};
vals = cellfun(@settingToText, vals, 'UniformOutput', false);   % empty/NaN -> ''

% --- Existing sheet, matched by column name; replace or add this row; sort
rows = cell(0, numel(cols));
if isfile(R.infoFile)
    old = readcell(R.infoFile, 'Delimiter', ',', 'DatetimeType', 'text');   % keep dates as text
    old = cellfun(@settingToText, old, 'UniformOutput', false);
    for r = 2:size(old, 1)
        row = repmat({''}, 1, numel(cols));
        for c = 1:numel(cols)
            col = find(strcmp(old(1, :), cols{c}), 1);
            if ~isempty(col), row{c} = old{r, col}; end
        end
        rows(end + 1, :) = row;            %#ok<AGROW>
    end
end
rows(strcmp(rows(:, 1), R.deployment), :) = [];   % drop the old row for this deployment
rows(end + 1, :) = vals;                          % add the current one
[~, order] = sort(lower(rows(:, 1)));             % deployments in alphabetical order
rows = rows(order, :);

if writeWithRetry(@() writecell([cols; rows], R.infoFile), R.infoFile, ...
        'The deployment information sheet is updated again at the next save.')
    fprintf('Deployment information updated: %s\n', R.infoFile);
end
end

function aff = arrhythmiaAffected(arrh)
% True for each arrhythmic beat AND the beat after it: the RR intervals
% ending at these beats are the two around an arrhythmia (the early or
% extra beat, and the pause after it). Used to leave them out of the heart
% rate statistics (updateDeploymentInfo, speciesHRBounds) and of the
% extreme beats (extremeHeartRates). arrh: true / false per beat, in time
% order.
arrh = logical(arrh(:));
aff  = arrh | [false; arrh(1:end - 1)];
end

function S = timeWeightedHR(rr)
% Time-weighted heart rate statistics from usable RR intervals rr (s; no
% x's). Each beat's heart rate (60 / its RR interval) is weighted by the
% length of that RR interval: a 3 s interval counts three times as much as
% a 1 s interval, because the heart spent three times as long at that
% rate. This describes what the heart did over TIME, rather than per beat
% (a per-beat average over-weights fast heart rates, because fast
% stretches contain more beats).
%   Example: one minute at 60 bpm, then one minute at 20 bpm.
%     Per beat:  60 values of 60 and 20 values of 20 -> mean 50 bpm
%     Over time: 80 beats in 2 minutes               -> mean 40 bpm
%   SIMPLE EXAMPLE: six beats, so five RR intervals of 1, 1, 1, 2 and 3 s
%   (8 s in total):
%
%     beat:  |   |   |   |       |           |
%     RR:      1   1   1     2         3        (s)
%     HR:     60  60  60    30        20        (bpm, = 60 / RR)
%
%   Per beat (old):  each HR counts once
%     mean   = (60 + 60 + 60 + 30 + 20) / 5        = 46.0 bpm
%     median = middle of 20, 30, 60, 60, 60        = 60 bpm
%   Over time (new): each HR counts for as long as it lasted (its RR)
%     mean   = (60x1 + 60x1 + 60x1 + 30x2 + 20x3) / 8 s
%            = 300 / 8                              = 37.5 bpm
%            = 5 intervals in 8 s = 60 / mean RR (60 / 1.6 s)
%     median = sort by HR and add up the time: 20 bpm for 3 s (3 of 8 s),
%              then 30 bpm for 2 s (5 of 8 s). Half the time (4 s) is
%              reached during the 30 bpm interval   = 30 bpm
%   Over those 8 s the heart spent 5 s at 30 bpm or slower, yet the
%   per-beat numbers say 46 and 60 bpm, because the three fast intervals
%   take up 3 of the 5 values but only 3 of the 8 seconds.
%   Why the mean is always 60 / mean RR: each interval adds HR x RR =
%   (60 / RR) x RR = 60 to the total, whatever its length, so the total is
%   60 x the number of intervals, and dividing by the total time gives
%   60 / mean RR.
%   S.mean   = sum(w .* hr), with weights w = rr / sum(rr). This is
%              exactly 60 / mean(rr) (total beats / total time).
%   S.median = the heart rate below which half the TIME was spent (the
%              first heart rate, in sorted order, at which the summed
%              weights reach 0.5).
%   S.sd     = sqrt(sum(w .* (hr - S.mean).^2)): the spread of heart rate
%              over time, with the same weights.
% All three are NaN if there are no usable intervals.
S = struct('mean', NaN, 'median', NaN, 'sd', NaN);
rr = rr(:);
rr = rr(~isnan(rr) & rr > 0);
if isempty(rr), return; end
hr = 60 ./ rr;
w  = rr / sum(rr);                         % weights: share of the total time
S.mean = sum(w .* hr);                     % = 60 / mean(rr)
[hrS, order] = sort(hr);
cw = cumsum(w(order));                     % time spent at or below each heart rate
S.median = hrS(find(cw >= 0.5, 1));
S.sd = sqrt(sum(w .* (hr - S.mean) .^ 2));
end

function txt = twoDecimals(x)
% Number as text with exactly two decimal places (e.g. 1.8 -> '1.80');
% missing values (NaN) become ''.
if isempty(x) || isnan(x)
    txt = '';
else
    txt = sprintf('%.2f', x);
end
end

function [ecgFilt, polarityNote] = filterECG(ecg, fs, highPassHz, lowPassHz, order, invert)
% Band-pass filters the ECG and returns a filtered copy (the input is never
% changed). Runs forward and then backward (filtfilt), so filtered peaks
% stay at the same times as the raw peaks. Missing values (NaN) are filled
% in temporarily for the filter, then set back to NaN.
% Also returns a polarity suggestion (do the biggest deflections point up
% or down?), judged before any inversion. If invert is true, the filtered
% copy is flipped so R waves point up.
nanECG = isnan(ecg);
if any(nanECG)
    ecg = fillmissing(ecg, 'linear');      % the filter cannot run over gaps
end

nyq = fs / 2;                              % highest frequency the data can hold
if highPassHz <= 0 || lowPassHz >= nyq || highPassHz >= lowPassHz
    error('Check filter cutoffs: need 0 < highPassHz < lowPassHz < %g Hz.', nyq);
end
[z, p, k] = butter(order, [highPassHz lowPassHz] / nyq, 'bandpass');
[sos, g]  = zp2sos(z, p, k);               % numerically stable form of the filter
ecgFilt   = filtfilt(sos, g, ecg);         % forward and backward: no time shift
ecgFilt(nanECG) = NaN;                     % put missing values back

% --- Polarity suggestion, from the 0.1% most extreme values each way
vals = sort(ecgFilt(~isnan(ecgFilt)));
hi   = vals(max(1, round(0.999 * numel(vals))));
lo   = vals(max(1, round(0.001 * numel(vals))));
if abs(lo) > 1.2 * abs(hi)
    polarityNote = 'DOWNWARD - consider settings.invertECG = true';
elseif abs(hi) > 1.2 * abs(lo)
    polarityNote = 'UPWARD - settings.invertECG = false';
else
    polarityNote = 'UNCLEAR - check the plot by eye';
end

if invert
    ecgFilt = -ecgFilt;                    % flip the filtered copy only
end
end

function [beats, cand, nOversized] = detectBeats(t, x, fs, settings)
% (From version 5.0 the automatic detection is detectShapeRhythm, which
% calls this function only to find and measure every peak (cand); the
% beats this function picks in steps 4-6 are no longer used. Kept as the
% detector of versions up to 4.2, for reference.)
% Automatic R-wave detection on the filtered ECG x (times t, rate fs),
% using the detection values in settings (minStandOut, minSteepness,
% maxWidthMs, noiseWindowS, maxHR, maxRelSize, nNeighbors).
% Returns the detected beats, every candidate peak with its measurements
% (cand), and how many beats were removed as oversized.
if any(isnan(x))
    x = fillmissing(x, 'linear');          % detection cannot run over gaps
end

% 1) Typical background size, second by second: the median of the absolute
%    values, for the signal itself (amplitude) and its rate of change (slope)
dx         = [0; diff(x)] * fs;            % rate of change, units per second
blockLen   = round(fs);                    % 1-second blocks
nBlocks    = floor(numel(x) / blockLen);
nUse       = nBlocks * blockLen;
ampNoise   = median(abs(reshape(x(1:nUse),  blockLen, nBlocks)), 1);
slopeNoise = median(abs(reshape(dx(1:nUse), blockLen, nBlocks)), 1);
nWin       = max(1, round(settings.noiseWindowS));   % window, in 1-s blocks
ampNoise   = movmedian(ampNoise,   nWin);  % smooth over the noise window
slopeNoise = movmedian(slopeNoise, nWin);
blockTime  = t(1) + ((1:nBlocks) - 0.5) * blockLen / fs;   % centre of each block

% 2) Every upward peak, ignoring tiny wiggles (less than half the typical
%    background size)
minProm = 0.5 * median(ampNoise);
[pkHeight, pkIdx, pkWidth, pkProm] = findpeaks(x, 'MinPeakProminence', minProm, ...
    'WidthReference', 'halfheight');       % width at half the peak's height above zero

% 3) Measurements for each candidate
pkTime     = t(pkIdx);
noiseAmp   = interp1(blockTime, ampNoise,   pkTime, 'nearest', 'extrap');
noiseSlope = interp1(blockTime, slopeNoise, pkTime, 'nearest', 'extrap');
halfWin    = max(1, round(settings.maxWidthMs / 2 / 1000 * fs));
win        = min(max(pkIdx + (-halfWin:halfWin), 1), numel(dx));   % samples around each peak
pkSlope    = max(abs(dx(win)), [], 2);     % steepest rise/fall near each peak

cand = table(pkTime, pkIdx, pkHeight, pkProm, ...
    pkProm ./ noiseAmp, pkSlope ./ noiseSlope, pkWidth / fs * 1000, ...
    [NaN; diff(pkTime)], [diff(pkTime); NaN], ...
    'VariableNames', {'Time', 'Index', 'Height', 'Prominence', ...
    'StandOut', 'Steepness', 'WidthMs', 'GapBefore', 'GapAfter'});

% 4) Keep candidates that pass ALL three criteria
pass = cand.StandOut  >= settings.minStandOut & ...
    cand.Steepness >= settings.minSteepness & ...
    cand.WidthMs   <= settings.maxWidthMs;

% 5) Minimum gap: if passing peaks are closer than the maximum heart rate
%    allows, keep the one that stands out most
minGap  = round(60 / settings.maxHR * fs);          % in samples
passIdx = find(pass);
[~, order] = sort(cand.StandOut(passIdx), 'descend');
blocked = false(numel(x), 1);              % samples too close to a kept beat
isBeat  = false(height(cand), 1);
for j = passIdx(order)'
    s = cand.Index(j);
    if ~blocked(s)
        isBeat(j) = true;
        blocked(max(1, s - minGap + 1) : min(numel(x), s + minGap - 1)) = true;
    end
end

% 6) Remove oversized peaks (e.g. surfacing artifacts): compare each beat's
%    prominence with the median prominence of its neighbouring beats
beatRows = find(isBeat);                   % rows of cand that are beats, in time order
prom     = cand.Prominence(beatRows);      % their prominences
nB       = numel(beatRows);                % number of beats so far
k        = settings.nNeighbors;            % neighbours on each side
neighbourMed = NaN(nB, 1);                 % will hold each beat's neighbour median
for b = 1:nB
    nb = [max(1, b - k) : b - 1, b + 1 : min(nB, b + k)];   % neighbours, not itself
    if ~isempty(nb)
        neighbourMed(b) = median(prom(nb));
    end
end
tooBig = prom > settings.maxRelSize * neighbourMed;   % true = oversized
isBeat(beatRows(tooBig)) = false;          % drop them from the beats
nOversized = sum(tooBig);

cand.Oversized = false(height(cand), 1);   % record which candidates were removed
cand.Oversized(beatRows(tooBig)) = true;
cand.IsBeat = isBeat;
beats = cand(isBeat, :);                   % the automatically detected beats
end


function K = shapeRhythmConstants()
% Fixed values of the shape and rhythm detector. These are NOT settings:
% they are not shown in any window or recorded in the settings sheets.
% They were chosen by testing against hand-reviewed deployments (pilot
% whale and four loggerhead turtles, about 10,000 reviewed beats): together
% they cut the corrections needed (missed + false beats) by 58% compared
% with the old detector. Change them only to test a new version against
% reviewed data, never for a single deployment (use the settings for that).
% (The old detector = detectBeats, the detector of versions up to 4.2.)
%
% Candidate peaks: peaks need only this share of the Stands-out and
%   Steepness ratios (and up to 1 / this times the Max width) to be
%   considered, so small real beats reach the rhythm chain. Their score
%   then decides.
K.looseShare = 0.5;
% Rhythm chain: cost of an interval out of step with the one before it
%   (rhythmWeight x (log(interval / previous interval))^2; e.g. a beat 50%
%   late costs 2 x 0.41^2 = 0.33), and the cost of ending a chain at a gap
%   longer than 60 / Min heart rate and starting a new one.
K.rhythmWeight = 2;
K.breakCost    = 2;
% Shape: a peak's shape is the slope of the filtered ECG within this many
%   ms on either side of its tip.
K.shapeHalfMs = 80;
% Score of each candidate peak (see detectShapeRhythm):
%   shapeWeight x (shape match - Shape cut-off)       shape: the main term
% - heightWeight x (doublings / halvings beyond 2x the local beat height)
% + standOutWeight x (how much it stands out: the starting score)
K.shapeWeight    = 6;
K.heightWeight   = 0.5;
K.standOutWeight = 0.5;
% Templates: the typical beat shape and height at each point come from
%   the seed beats within +- this many seconds (worked out every 30 s).
K.templateWinS = 60;
% Heart-rate anchor: cost of an interval far from the local heart-rate
%   estimate (rateWeight x (log(interval / estimate))^2). The estimate
%   uses a window of 6 typical beat intervals of this deployment, kept
%   between rateMinWinS and rateMaxWinS seconds.
K.rateWeight  = 2;
K.rateMinWinS = 30;
K.rateMaxWinS = 60;
% Heart-rate estimate: a half or a third of the most common interval wins
%   if its histogram peak is at least this share of the tallest, so a
%   rhythm with every other beat missing still gives the real rate.
K.rateHalfShare = 0.35;
% Confidence: competitors for the same beat are peaks within +- this share
%   of the beat interval of the chosen beat ...
K.confSlot = 0.35;
% ... and sitting off-rhythm between the neighbouring beats counts this
%   much against a peak when they are compared.
K.confWeight = 2;
% Refining: beats with at least this confidence after the first shape pass
%   are the seeds of the final templates.
K.refineConf = 2;
end


function [beats, cand, nOversized] = detectShapeRhythm(t, x, fs, settings)
% SHAPE AND RHYTHM DETECTOR (default from version 5.0). Finds R waves on the
% filtered ECG x (times t, rate fs) by how they LOOK (their shape, learned
% from this deployment) and how they REPEAT (a steady rhythm), not only by
% how much they stand out. Used for every automatic detection (the
% detection tuning window, and the parts added by Adjust tag on/off).
% Settings used: minHR, maxHR, strictness, shapeCutoff, and the peak
% measurements (minStandOut, minSteepness, maxWidthMs, noiseWindowS,
% maxRelSize, nNeighbors). The fixed values are in shapeRhythmConstants (K).
%
% 1) CANDIDATES: every peak, measured by detectBeats (the detector of
%    versions up to 4.2: stands-out, steepness, width). Peaks reaching half
%    the Stands-out and Steepness ratios (and up to twice the Max width)
%    are candidates.
%    Each gets a starting score: log(stands-out / Stands-out ratio) +
%    0.5 x log(steepness / Steepness ratio) (0 = exactly at the settings,
%    positive = above them).
% 2) PASS 1 - RHYTHM CHAIN on the starting scores (rhythmChain): picks the
%    set of candidates with the best total score, where each beat interval
%    costs more the more it differs from the interval before it. Intervals
%    must be between 60 / Max HR and 60 / Min HR seconds; a longer gap ends
%    the chain (at a cost) and a new one starts after it. Chosen beats that
%    are also above the settings (score > 0) are the SEED beats.
% 3) SHAPE of every candidate (slopeShapes): the slope of the ECG within
%    80 ms on either side of the tip, with its average removed and scaled
%    to the same size, so only the shape counts, not the height.
% 4) PASS 2 - SHAPE PASS (shapeRhythmPass) with the seed beats:
%    - Templates every 30 s: the typical beat SHAPE (average of the seeds'
%      shapes within +-60 s) and HEIGHT (their median prominence).
%    - Shape match of each candidate = correlation of its shape with the
%      local template: 1 = the same shape, 0 = unrelated.
%    - New score = 6 x (shape match - Shape cut-off), minus a penalty for
%      a height more than 2x above or below the local beat height, plus
%      half the starting score. So peaks matching better than the cut-off
%      gain, peaks matching worse lose (more the further below).
%    - Heart-rate anchor: the local beat interval (localBeatInterval), from
%      how often beat-shaped peaks repeat; intervals far from it cost more,
%      so the chain does not settle on half the real heart rate.
%    - The rhythm chain again, with the new scores and the anchor.
%    - CONFIDENCE of each chosen beat (beatConfidence): how much better it
%      fits (score, and timing between its neighbours) than the best other
%      peak in the same beat slot. Large = clearly the beat; small = another
%      peak was almost as good (e.g. a dense cluster of noise).
% 5) PASS 3 - REFINE: the beats of pass 2 with confidence >= 2 are cleaner
%    seed beats than pass 1's; the shape pass runs again with templates
%    from them. (Tested: this mainly helps noisy recordings.)
% 6) STRICTNESS: beats with a confidence below Strictness are dropped
%    (0 = keep all).
% 7) OVERSIZED: as in versions up to 4.2, a beat more than maxRelSize times
%    the median prominence of its nNeighbors neighbouring beats on each
%    side is removed (e.g. surfacing artefacts).
% If there are too few beats to learn a shape from (under 3 seeds, e.g. a
% very short stretch), the pass-1 beats are used as they are (then 7).
% Returns the detected beats (a table with Time, Height, ... in time order),
% every peak with its measurements (cand, with IsBeat and Oversized columns)
% and how many beats were removed as oversized (the same outputs as
% detectBeats).
% (Python note: the chain is a loop over candidates in time order (dynamic
% programming); shapes, templates and matches are array operations.)
K = shapeRhythmConstants();
if any(isnan(x))
    x = fillmissing(x, 'linear');          % detection cannot run over gaps
end

% --- 1) Candidates and their starting scores
[~, cand] = detectBeats(t, x, fs, settings);   % every peak, with its measurements
cand.IsBeat    = false(height(cand), 1);   % (replaced: set below for this detector)
cand.Oversized = false(height(cand), 1);
isCand = cand.StandOut  >= K.looseShare * settings.minStandOut & ...
    cand.Steepness >= K.looseShare * settings.minSteepness & ...
    cand.WidthMs   <= settings.maxWidthMs / K.looseShare;
rows = find(isCand);                       % rows of cand that are candidates
c    = cand(rows, :);
tc   = c.Time;                             % candidate times (s), in order
nOversized = 0;
beats = cand(false(height(cand), 1), :);   % no beats yet (empty, same columns)
if numel(tc) < 2, return; end
sc0 = log(c.StandOut / settings.minStandOut) + 0.5 * log(c.Steepness / settings.minSteepness);
minGap = 60 / settings.maxHR;              % shortest beat interval allowed (s)
maxGap = 60 / settings.minHR;              % longer = the chain ends there (s)

% --- 2) Pass 1: rhythm chain on the starting scores
chosen1 = rhythmChain(tc, sc0, minGap, maxGap, K.rhythmWeight, K.breakCost, [], 0);
seeds1  = chosen1 & sc0 > 0;               % seed beats: chosen AND above the settings
if nnz(seeds1) < 3, seeds1 = chosen1; end  % very few above the settings: all of pass 1

if nnz(seeds1) < 3
    chosen = chosen1;                      % too few to learn a shape from
else
    % --- 3) Shape of every candidate
    D = slopeShapes(x, fs, c.Index, K.shapeHalfMs);

    % --- 4) Pass 2: shape pass with the pass-1 seeds
    [chosen, conf] = shapeRhythmPass(tc, D, c.Prominence, sc0, seeds1, seeds1, ...
        t(1), t(end), minGap, maxGap, settings, K);

    % --- 5) Pass 3: refine, with the confident beats of pass 2 as seeds
    seeds2 = chosen & conf >= K.refineConf;
    if nnz(seeds2) >= 3
        [chosen, conf] = shapeRhythmPass(tc, D, c.Prominence, sc0, seeds2, seeds1, ...
            t(1), t(end), minGap, maxGap, settings, K);
    end

    % --- 6) Strictness: drop beats that barely beat a competitor in their slot
    chosen = chosen & ~(conf < settings.strictness);
end

% --- 7) Oversized: compare each beat's prominence with the median
%     prominence of its neighbouring beats (as in detectBeats)
beatIdx = find(chosen);                    % chosen candidates, in time order
prom    = c.Prominence(beatIdx);
nB      = numel(beatIdx);
k       = settings.nNeighbors;             % neighbours on each side
neighbourMed = NaN(nB, 1);
for b = 1:nB
    nb = [max(1, b - k) : b - 1, b + 1 : min(nB, b + k)];   % neighbours, not itself
    if ~isempty(nb)
        neighbourMed(b) = median(prom(nb));
    end
end
tooBig = prom > settings.maxRelSize * neighbourMed;   % true = oversized
nOversized = sum(tooBig);
cand.Oversized(rows(beatIdx(tooBig))) = true;
cand.IsBeat(rows(beatIdx(~tooBig)))   = true;
beats = cand(cand.IsBeat, :);              % the automatically detected beats
end


function [chosen, conf] = shapeRhythmPass(tc, D, prom, sc0, seeds, seeds1, t0, t1, ...
    minGap, maxGap, settings, K)
% One shape pass of the shape and rhythm detector (steps 4-5 in
% detectShapeRhythm), for candidates at times tc with shapes D (one row
% each), prominences prom and starting scores sc0:
%   templates (shape and height) from the candidates marked in seeds ->
%   shape match and new score of every candidate -> heart-rate anchor ->
%   rhythm chain -> confidence of each chosen beat.
% seeds1 (the pass-1 seed beats) set the heart-rate estimate's window.
% t0, t1: start and end of the recording (s). Returns which candidates were
% chosen (true / false) and their confidence (NaN if not chosen).

% --- Templates, and each candidate's shape match r (-1 to 1)
[T, Hm, gi] = beatTemplates(tc, D, prom, seeds, t0, t1, K.templateWinS);
r = sum(D .* T(gi, :), 2);                 % correlation with the local template

% --- New score: shape (main term) - height penalty + a little stands-out
hRatio    = abs(log2(prom ./ Hm(gi)));     % doublings / halvings from the local height
heightPen = K.heightWeight * max(0, hRatio - 1);   % none within 2x either way
sc = K.shapeWeight * (r - settings.shapeCutoff) - heightPen + K.standOutWeight * sc0;

% --- Heart-rate anchor. Window: 6 typical beat intervals of THIS deployment
%     (median interval between consecutive pass-1 seed beats), kept between
%     K.rateMinWinS and K.rateMaxWinS. Only beat-shaped peaks count (shape
%     match above the cut-off, weighted by how far above).
d = diff(tc(seeds1));
d = d(d <= maxGap);
if isempty(d)
    typRR = 60 / sqrt(settings.minHR * settings.maxHR);   % halfway, on a ratio scale
else
    typRR = median(d);
end
winS = min(max(6 * typRR, K.rateMinWinS), K.rateMaxWinS);
w = max(r - settings.shapeCutoff, 0);
[rrGrid, gridT] = localBeatInterval(tc, w, t0, t1, minGap, maxGap, winS, K.rateHalfShare);
if numel(gridT) > 1
    rrExp = interp1(gridT, rrGrid, tc, 'nearest', 'extrap');   % expected interval at each candidate
else
    rrExp = repmat(rrGrid(1), size(tc));   % recording shorter than 5 s
end

% --- Rhythm chain with the new scores and the anchor, then confidence
chosen = rhythmChain(tc, sc, minGap, maxGap, K.rhythmWeight, K.breakCost, rrExp, K.rateWeight);
conf   = beatConfidence(tc, sc, chosen, rrExp, maxGap, K);
end


function D = slopeShapes(x, fs, idx, halfMs)
% SHAPE of each candidate peak (sample numbers idx): the slope (rate of
% change) of the filtered ECG x within halfMs ms on either side of the
% peak, with its average removed and scaled to length 1. Rows = candidates.
% Two shapes can then be compared by their dot product (= correlation):
% 1 = the same shape, 0 = unrelated, -1 = opposite; height does not count.
dx = [0; diff(x)] * fs;                    % rate of change, units per second
h  = max(1, round(halfMs / 1000 * fs));    % samples on each side
W  = min(max(idx(:) + (-h:h), 1), numel(dx));   % sample numbers, one row per peak
D  = dx(W);
D  = D - mean(D, 2);                       % remove the average
D  = D ./ max(sqrt(sum(D .^ 2, 2)), eps);  % scale to length 1
end


function [T, Hm, gi] = beatTemplates(tc, D, prom, use, t0, t1, winS)
% Local beat templates every 30 s (from t0 to t1), from the candidates
% marked in use (the seed beats):
%   T  - typical SHAPE: average of their shapes (rows of D) within +-winS
%        seconds, scaled to length 1
%   Hm - typical HEIGHT: median prominence of the same beats
%   Where fewer than 5 seed beats are near, all seed beats are used.
%   gi - which template (row of T and Hm) each candidate uses: the nearest
%        in time
gT = (t0:30:t1 + 30)';                     % template times (s)
T  = zeros(numel(gT), size(D, 2));
Hm = NaN(numel(gT), 1);
allShape = mean(D(use, :), 1);             % fallback: all seed beats
allH     = median(prom(use));
for g = 1:numel(gT)
    near = use & abs(tc - gT(g)) <= winS;
    if nnz(near) >= 5
        T(g, :) = mean(D(near, :), 1);
        Hm(g)   = median(prom(near));
    else
        T(g, :) = allShape;
        Hm(g)   = allH;
    end
end
T  = T ./ max(sqrt(sum(T .^ 2, 2)), eps);  % scale each template to length 1
gi = min(max(round((tc - gT(1)) / 30) + 1, 1), numel(gT));
end


function chosen = rhythmChain(tc, sc, minGap, maxGap, rhythmWeight, breakCost, rrExp, rateWeight)
% RHYTHM CHAIN: chooses the set of candidates (times tc in s, in order,
% with scores sc) with the best total, where
%   total = sum of the chosen candidates' scores
%         - rhythmWeight x (log(interval / previous interval))^2 for each
%           beat interval (a steady rhythm costs nothing)
%         - rateWeight x (log(interval / rrExp))^2 for each interval, if a
%           heart-rate estimate rrExp is given (expected interval at each
%           candidate, s; NaN = none there; [] and 0 = no anchor)
%         - breakCost each time the chain ends and a new one starts.
% Intervals must be at least minGap; a gap longer than maxGap ends the
% chain (the next beat starts a new one).
% Dynamic programming: going through the candidates in time order, each
% remembers the best chain ending on it and the candidate before it; the
% best chain overall is then traced back from its last beat. (Each
% candidate keeps only its single best way in, so "the interval before" is
% that of its best chain: a standard, fast approximation.)
% Returns true / false for each candidate.
% (Python note: a direct translation of the loops; n is at most tens of
% thousands, and only candidates within maxGap are compared.)
n = numel(tc);
useRate = ~isempty(rrExp) && rateWeight > 0;
best = -Inf(n, 1);     % best total of a chain ending on each candidate
prev = zeros(n, 1);    % the candidate before it (0 = chain starts here;
                       % negative = starts here after a break from -prev)
rrIn = NaN(n, 1);      % the interval leading into it in that chain (s)
runVal = 0;  runIdx = 0;   % best chain ending more than maxGap before now
done = 0;  lo = 1;
for j = 1:n
    % Chains ending more than maxGap ago can only continue after a break
    while done < n && tc(done + 1) < tc(j) - maxGap
        done = done + 1;
        if best(done) > runVal, runVal = best(done); runIdx = done; end
    end
    % Option A: start a chain here (after a break, or at the very start)
    if runIdx > 0
        v = runVal - breakCost + sc(j);  pj = -runIdx;
    else
        v = sc(j);  pj = 0;
    end
    r = NaN;
    % Option B: continue a chain from a candidate between minGap and maxGap ago
    while lo < j && tc(lo) < tc(j) - maxGap, lo = lo + 1; end
    ii = (lo:j - 1)';
    ii = ii(tc(j) - tc(ii) >= minGap);
    if ~isempty(ii)
        rr   = tc(j) - tc(ii);
        cost = rhythmWeight * log(rr ./ rrIn(ii)) .^ 2;
        cost(isnan(cost)) = 0;             % the previous beat started its chain: nothing to compare
        if useRate && ~isnan(rrExp(j))     % far from the local heart rate: extra cost
            cost = cost + rateWeight * log(rr / rrExp(j)) .^ 2;
        end
        [m, a] = max(best(ii) - cost + sc(j));
        if m > v, v = m; pj = ii(a); r = rr(a); end
    end
    best(j) = v;  prev(j) = pj;  rrIn(j) = r;
end
chosen = false(n, 1);
if n == 0, return; end
[~, k] = max(best);                        % the best chain ends here
while k > 0
    chosen(k) = true;
    p = prev(k);
    if p < 0, k = -p; else, k = p; end     % across a break, or to the beat before
end
end


function [rr, gT] = localBeatInterval(tc, w, t0, t1, minGap, maxGap, winS, halfShare)
% LOCAL HEART-RATE ESTIMATE: the typical beat interval (s) every 5 s from
% t0 to t1 (times gT), from how the beat-shaped peaks repeat.
%   In a window of winS seconds, every pair of peaks adds its weight
%   (w x w; w = how far its shape match is above the cut-off) to a
%   histogram of the time between them (20-ms bins, minGap to maxGap).
%   Peaks that repeat every RR seconds pile up at RR (and at 2 RR, 3 RR...).
%   The tallest bin is taken, but if a THIRD or HALF of it is also at least
%   halfShare as tall, the shorter interval wins: a rhythm with every other
%   beat missing still shows its real interval there. This is what stops
%   a half-rate answer.
%   NaN where fewer than 4 beat-shaped peaks are in the window.
gT = (t0:5:t1)';
rr = NaN(size(gT));
binW   = 0.02;                             % histogram bin (s)
lagMax = min(maxGap, winS / 2);
nb     = ceil(lagMax / binW);
keep = w > 0;  tc = tc(keep);  w = w(keep);
lo = 1;  hi = 0;  n = numel(tc);
for g = 1:numel(gT)
    a = gT(g) - winS / 2;  b = gT(g) + winS / 2;
    while lo <= n && tc(lo) < a, lo = lo + 1; end
    while hi < n && tc(hi + 1) <= b, hi = hi + 1; end
    if hi - lo + 1 < 4, continue; end
    ts = tc(lo:hi);  ws = w(lo:hi);
    L  = ts' - ts;                         % all pairwise lags (later - earlier)
    Wp = ws * ws';                         % weight of each pair
    ok = L >= minGap & L <= lagMax;
    if ~any(ok(:)), continue; end
    A = accumarray(min(ceil(L(ok) / binW), nb), Wp(ok), [nb 1]);
    A = movmean(A, 5);                     % smooth over +-40 ms
    [aMax, iMax] = max(A);
    if aMax <= 0, continue; end
    bestBin = iMax;
    for dv = [3 2]                         % prefer a third, then a half, if strong
        i2 = round(iMax / dv);
        if i2 * binW >= minGap
            rng = max(1, i2 - 2):min(nb, i2 + 2);
            if max(A(rng)) >= halfShare * aMax
                [~, kk] = max(A(rng));  bestBin = rng(kk);  break
            end
        end
    end
    rr(g) = (bestBin - 0.5) * binW;        % centre of the chosen bin
end
end


function conf = beatConfidence(tc, sc, chosen, rrExp, maxGap, K)
% CONFIDENCE of every chosen beat (NaN for candidates not chosen):
%   For chosen beat j, with chosen beats p before and q after it (if within
%   maxGap), the expected interval rrRef is half the time from p to q (or
%   the heart-rate estimate, or the interval to the one neighbour).
%   Its SLOT = candidates within +-K.confSlot x rrRef of it, between p and
%   q. Only these compete for the same beat; a single odd peak elsewhere
%   (e.g. a possible arrhythmia) does not lower the confidence.
%   FIT of a peak = its score - K.confWeight x (how far off-rhythm it sits
%   between p and q: (log(time from p / rrRef))^2 + (log(time to q /
%   rrRef))^2).
%   Confidence = fit of j - best fit of a competitor in its slot; Inf when
%   nothing competes. Small = several peaks fit almost equally well (e.g. a
%   dense cluster of noise): nobody could defend which one is the beat.
n = numel(tc);
conf = NaN(n, 1);
idx = find(chosen);
for m = 1:numel(idx)
    j = idx(m);
    p = [];  q = [];
    if m > 1 && tc(j) - tc(idx(m - 1)) <= maxGap, p = idx(m - 1); end
    if m < numel(idx) && tc(idx(m + 1)) - tc(j) <= maxGap, q = idx(m + 1); end
    if ~isempty(p) && ~isempty(q)
        rrRef = (tc(q) - tc(p)) / 2;
    elseif ~isempty(rrExp) && ~isnan(rrExp(j))
        rrRef = rrExp(j);
    elseif ~isempty(p)
        rrRef = tc(j) - tc(p);
    elseif ~isempty(q)
        rrRef = tc(q) - tc(j);
    else
        conf(j) = Inf;  continue           % alone: nothing to compare with
    end
    lo = tc(j) - K.confSlot * rrRef;  hi = tc(j) + K.confSlot * rrRef;
    if ~isempty(p), lo = max(lo, tc(p)); end
    if ~isempty(q), hi = min(hi, tc(q)); end
    kk = find(tc > lo & tc < hi);
    kk = kk(kk ~= j);                      % the competitors
    if isempty(kk), conf(j) = Inf; continue; end
    fitOf = @(ii) sc(ii) - K.confWeight * offRhythm(tc(ii), tc, p, q, rrRef);
    conf(j) = fitOf(j) - max(fitOf(kk));
end
end


function c = offRhythm(tt, tc, p, q, rrRef)
% How far off-rhythm times tt sit between the neighbouring beats p and q
% (rows of tc; [] = no neighbour on that side), for beatConfidence:
% (log(time from p / rrRef))^2 + (log(time to q / rrRef))^2.
c = zeros(size(tt));
if ~isempty(p), c = c + log(max(tt - tc(p), eps) / rrRef) .^ 2; end
if ~isempty(q), c = c + log(max(tc(q) - tt, eps) / rrRef) .^ 2; end
end


function [b, source] = speciesHRBounds(paths, settings)
% NEW deployments: starting values for Min and Max heart rate from the
% other deployments of the same species (this deployment is left out):
% 1) REVIEWED HEART RATES, if there are any: every deployment folder in the
%    project folder whose settings sheet has this species and that has a
%    Heartbeats sheet. Red beats with a heart rate are pooled (Certainty
%    1, not x's, not the two beats around an arrhythmia). Min HR = 0.8 x their 0.5th percentile, Max HR = 1.5 x
%    their 99.5th percentile, rounded to 0.1 bpm. Percentiles rather than
%    the slowest and fastest beat, so one wrong beat cannot set them; the
%    margins are generous because these only rule out the impossible: the
%    rhythm chain does the rest. Per beat (not time-weighted), so the fast
%    end is not pulled down by long slow intervals.
% 2) Otherwise THE WIDEST RANGE RECORDED for the species in
%    HeartRate_Reference_Settings.csv: the lowest Min HR and the highest
%    Max HR used in its other deployments.
% Returns b.minHR and b.maxHR (b = [] if neither is available) and a short
% description of where they came from.
b = [];  source = '';

% --- 1) Reviewed heart rates of the species' other deployments
hr = [];  nDep = 0;
L = dir(paths.root);
L = L([L.isdir] & ~startsWith({L.name}, '.') & ~strcmp({L.name}, settings.deployment));
for j = 1:numel(L)
    proc = fullfile(paths.root, L(j).name, 'Data', 'Processed');
    sf = dir(fullfile(proc, '*_Settings.csv'));
    hf = dir(fullfile(proc, '*_Heartbeats.csv'));
    hf = hf(~contains({hf.name}, '_backup_'));     % not the backups
    if numel(sf) ~= 1 || numel(hf) ~= 1, continue; end
    try                                    % a sheet that cannot be read is skipped
        v = readSettingsSheet(fullfile(proc, sf.name));
        if ~isfield(v, 'species') || ~strcmpi(settingToText(v.species), settings.species)
            continue
        end
        H = readtable(fullfile(proc, hf.name));
        ok = H.Certainty == 1 & H.NoPriorBeat == 0 & isfinite(H.HeartRate) & H.HeartRate > 0;
        if any(strcmp(H.Properties.VariableNames, 'Arrhythmia'))   % not around arrhythmias
            ok = ok & ~arrhythmiaAffected(H.Arrhythmia == 1);
        end
    catch
        continue
    end
    if ~any(ok), continue; end
    hr = [hr; H.HeartRate(ok)];            %#ok<AGROW>
    nDep = nDep + 1;
end
if numel(hr) >= 20                         % enough beats to judge
    hr = sort(hr);
    pct = @(p) hr(max(1, ceil(p / 100 * numel(hr))));   % p-th percentile
    b.minHR = round(10 * 0.8 * pct(0.5)) / 10;
    b.maxHR = round(10 * 1.5 * pct(99.5)) / 10;
    source = sprintf(['heart rates reviewed in %d other %s deployment(s), %d beats ' ...
        '(0.8 x the 0.5th and 1.5 x the 99.5th percentile)'], nDep, settings.species, numel(hr));
    return
end

% --- 2) Widest range recorded for the species in the reference sheet
refFile = fullfile(paths.root, 'HeartRate_Reference_Settings.csv');
if ~isfile(refFile), return; end
ref = readcell(refFile, 'Delimiter', ',', 'DatetimeType', 'text');
ref = cellfun(@settingToText, ref, 'UniformOutput', false);
sc  = find(strcmp(ref(1, :), 'Species'), 1);
dc  = find(strcmp(ref(1, :), 'Deployment'), 1);
lo  = find(strcmp(ref(1, :), 'settings.minHR'), 1);
hi  = find(strcmp(ref(1, :), 'settings.maxHR'), 1);
if isempty(sc) || isempty(dc) || isempty(lo) || isempty(hi) || size(ref, 1) < 2, return; end
rows = find(strcmpi(ref(2:end, sc), settings.species) & ...
    ~strcmp(ref(2:end, dc), settings.deployment)) + 1;   % same species, other deployments
mins = str2double(ref(rows, lo));  mins = mins(isfinite(mins) & mins > 0);
maxs = str2double(ref(rows, hi));  maxs = maxs(isfinite(maxs) & maxs > 0);
if isempty(mins) || isempty(maxs), return; end
b.minHR = min(mins);
b.maxHR = max(maxs);
source = sprintf(['the widest range used in other %s deployments (lowest min HR, ' ...
    'highest max HR; %d deployments)'], settings.species, numel(rows));
end


function vals = readSettingsSheet(file)
% Reads a <deployment>_Settings.csv sheet into a struct of setting values,
% e.g. vals.highPassHz = 1, vals.invertECG = true, vals.depthChannel = [].
% 'Species', 'Deployment' and 'Notes' become species, deployment and notes.
c    = readcell(file, 'Delimiter', ',', 'DatetimeType', 'text');
vals = struct();
if size(c, 1) < 2, return; end            % header only: nothing recorded
for j = 1:size(c, 2)
    name = settingToText(c{1, j});         % column name, e.g. 'settings.lowPassHz'
    txt  = settingToText(c{2, j});         % its recorded value, as text
    if startsWith(name, 'settings.')
        field = extractAfter(name, 'settings.');
    elseif any(strcmp(name, {'Species', 'Deployment', 'Notes'}))
        field = lower(name);
    else
        continue                           % any other column is ignored
    end
    vals.(field) = textToSetting(txt);
end
end

function v = textToSetting(txt)
% Turns text from a settings sheet back into a setting value:
% '' -> [], 'true'/'false' -> true/false, numbers -> numbers, other -> text.
if isempty(txt)
    v = [];
elseif any(strcmpi(txt, {'true', 'false'}))
    v = strcmpi(txt, 'true');
else
    num = str2double(txt);
    if isnan(num), v = txt; else, v = num; end
end
end

function settings = useSheetValues(settings, sheetVals)
% Existing deployments: overwrites settings with the values recorded in the
% deployment's settings sheet. Settings not in the sheet are left as they
% are. New deployments: sheetVals is empty, so nothing changes.
f = fieldnames(sheetVals);
for j = 1:numel(f)
    settings.(f{j}) = sheetVals.(f{j});
end
end

function L = readFileLayout(rawPath)
% Reads only the top of a raw data file and works out its layout: the
% header lines, how the columns are separated, the column names (if any),
% LabChart's sampling interval (if any), and a preview (20 rows at each of
% 20 points through the file) for the setup window. Used by the setup
% window and IMPORT.

% --- 1) Every line before the first line that starts with a number is a
%     header line; that first numeric line is the first row of data
fid = fopen(rawPath, 'r');
if fid < 0, error('Could not open %s.', rawPath); end
nHeader = 0;  header = {};  firstData = '';
while true
    txt = fgetl(fid);
    if ~ischar(txt), break; end                          % end of file
    if ~isempty(regexp(txt, '^\s*[-+]?\.?\d', 'once'))   % starts with a number
        firstData = txt;
        break
    end
    nHeader = nHeader + 1;
    header{end + 1} = txt;                               %#ok<AGROW>
    if nHeader > 1000                                    % e.g. a binary file
        break
    end
end
fclose(fid);
[~, fname, fext] = fileparts(rawPath);
if isempty(firstData)
    error(['No rows of numbers were found near the top of %s. Is it a text ' ...
        'export (e.g. LabChart "Export As Text")?'], [fname fext]);
end

% --- 2) How the columns are separated (judged from the first data row)
if contains(firstData, char(9))
    sepChar = char(9);  fileSep = 'tabs';
elseif contains(firstData, ',')
    sepChar = ',';      fileSep = 'commas';
else
    sepChar = '';       fileSep = 'spaces';              % one or more spaces
end
dataFields = splitFields(firstData, sepChar);
nCols = find(~cellfun('isempty', dataFields), 1, 'last');   % columns of numbers

% --- 3) Column names, if the file has them
names    = {};
interval = NaN;                                % LabChart's Interval line, if present
if ~isempty(header) && any(startsWith(header, 'ChannelTitle='))
    fileType = 'LabChart export';
    for hh = 1:numel(header)
        if startsWith(header{hh}, 'Interval=')
            tok = regexp(header{hh}, 'Interval=\s*([-+\d\.eE]+)', 'tokens', 'once');
            if ~isempty(tok), interval = str2double(tok{1}); end
        elseif startsWith(header{hh}, 'ChannelTitle=')
            parts  = strtrim(strsplit(header{hh}, char(9)));   % split on tabs
            titles = parts(2:end);
            titles = titles(~cellfun('isempty', titles));
            names  = [{'Time'}, titles];       % LabChart leaves the time column unnamed
        end
    end
    nCols = numel(names);                      % time + one column per channel
elseif nHeader > 0
    fileType = 'row of column names';
    names = strrep(splitFields(header{end}, sepChar), '"', '');   % last header line
    if numel(names) ~= nCols
        warning(['The column-name row has %d names but the data rows have %d ' ...
            'columns, so names may not line up with the right columns. ' ...
            'If so, choose columns by their numbers in the preview.'], numel(names), nCols);
    end
else
    fileType = 'numbers only (no column names)';
end

% --- 4) Preview: 20 consecutive rows at each of 20 points through the file
%     (0%, 5%, ... 95% of the way through). The script jumps straight to
%     each point instead of reading everything, so even huge files take a
%     moment. The first row of each block is labeled with its position.
if isempty(sepChar)
    sepArgs = {};
else
    sepArgs = {'Delimiter', sepChar};
end
fmt = [repmat('%f', 1, nCols) '%*[^\n]'];
fid = fopen(rawPath, 'r');
fseek(fid, 0, 'eof');
fileBytes = ftell(fid);                    % size of the file in bytes
frewind(fid);
for hh = 1:nHeader, fgetl(fid); end        % skip the header lines
dataStart = ftell(fid);                    % where the numbers begin
preview     = zeros(0, nCols);
previewRows = {};
for p = 0:5:95
    fseek(fid, dataStart + round(p / 100 * (fileBytes - dataStart)), 'bof');
    if p > 0, fgetl(fid); end              % skip the partial line landed in
    C = textscan(fid, fmt, 20, sepArgs{:}, 'ReturnOnError', true);
    n = min(cellfun(@numel, C));
    if n == 0, continue; end               % e.g. landed in a non-number line
    block = NaN(n, nCols);
    for j = 1:nCols
        block(:, j) = C{j}(1:n);
    end
    preview     = [preview; block];                                  %#ok<AGROW>
    previewRows = [previewRows, {sprintf('%d%%', p)}, repmat({''}, 1, n - 1)];   %#ok<AGROW>
end
fclose(fid);

L.nHeader     = nHeader;
L.sepChar     = sepChar;
L.fileSep     = fileSep;
L.nCols       = nCols;
L.names       = names;
L.interval    = interval;
L.fileType    = fileType;
L.preview     = preview;
L.previewRows = previewRows;               % row labels: '0%', '', '', ..., '5%', ...
end


function cfg = setupWindow(projectDir, referenceFile)
% NEW deployment: a window for choosing the deployment folder, raw data
% file, species, columns, sampling rate (only if there is no time column)
% and notes, with a preview of rows from throughout the file. Returns them
% with the same names as the settings (cfg.deployment, cfg.rawFile, ...),
% or [] if the window is cancelled or closed.

% --- Species already in the reference sheet, for the dropdown
speciesList = {};
if isfile(referenceFile)
    ref = readcell(referenceFile, 'Delimiter', ',', 'DatetimeType', 'text');
    ref = cellfun(@settingToText, ref, 'UniformOutput', false);
    col = find(strcmp(ref(1, :), 'Species'), 1);
    if ~isempty(col) && size(ref, 1) > 1
        sp = ref(2:end, col);
        sp = sp(~cellfun('isempty', sp));
        [~, iu] = unique(lower(sp));       % one entry per species, ignoring capitals
        speciesList = sort(sp(iu))';
    end
end

% --- The window
fig = figure('Name', 'New deployment: setup', 'NumberTitle', 'off', ...
    'MenuBar', 'none', 'ToolBar', 'none', 'Units', 'normalized', ...
    'Position', [0.15 0.08 0.7 0.84]);
bg  = fig.Color;
mk  = @(style, str, pos, varargin) uicontrol(fig, 'Style', style, 'String', str, ...
    'Units', 'normalized', 'Position', pos, 'FontSize', 10, varargin{:});
lbl = @(str, pos) mk('text', str, pos, 'HorizontalAlignment', 'left', 'BackgroundColor', bg);

mk('text', 'Set up a new deployment', [0.03 0.94 0.9 0.04], 'FontSize', 13, ...
    'FontWeight', 'bold', 'HorizontalAlignment', 'left', 'BackgroundColor', bg);

lbl('Deployment folder:', [0.03 0.885 0.16 0.035]);
h.dep = mk('edit', '(click Browse... to choose)', [0.20 0.89 0.56 0.035], ...
    'Enable', 'inactive', 'HorizontalAlignment', 'left');
mk('pushbutton', 'Browse...', [0.78 0.888 0.12 0.04], 'Callback', @(~, ~) setupBrowse(fig));

lbl('Data file:', [0.03 0.835 0.16 0.035]);
h.raw = mk('popupmenu', {' '}, [0.20 0.84 0.56 0.035], 'Callback', @(~, ~) setupRawChanged(fig));

lbl('Species:', [0.03 0.785 0.16 0.035]);
h.speciesPick = mk('popupmenu', [{'(pick an existing species, or type a new one ->)'}, speciesList], ...
    [0.20 0.79 0.33 0.035], 'Callback', @(~, ~) setupSpeciesPicked(fig));
h.speciesEdit = mk('edit', '', [0.55 0.79 0.35 0.035], 'HorizontalAlignment', 'left');

h.info = mk('text', 'Choose the deployment folder to see the columns in its raw data file.', ...
    [0.03 0.735 0.94 0.035], 'HorizontalAlignment', 'left', 'BackgroundColor', bg, ...
    'ForegroundColor', [0.2 0.2 0.6]);

colLabels = {'Time', 'ECG', 'Depth', 'Accel X', 'Accel Y', 'Accel Z'};
colKeys   = {'time', 'ecg', 'depth', 'ax', 'ay', 'az'};
for j = 1:6                                % two rows of three column choices
    r = floor((j - 1) / 3);  c = mod(j - 1, 3);
    y = 0.685 - r * 0.05;
    lbl([colLabels{j} ':'], [0.03 + c * 0.31, y - 0.005, 0.08, 0.035]);
    h.(colKeys{j}) = mk('popupmenu', {'(none)'}, [0.11 + c * 0.31, y, 0.21, 0.035]);
end
h.time.Callback = @(~, ~) setupTimeChanged(fig);

lbl('Sampling rate (Hz):', [0.03 0.58 0.16 0.035]);
h.rate = mk('edit', '', [0.20 0.585 0.10 0.035], 'Enable', 'off');
lbl('only needed if Time = (none); times then start at 0 s', [0.32 0.58 0.6 0.035]);

lbl('Notes (optional):', [0.03 0.53 0.16 0.035]);
h.notes = mk('edit', '', [0.20 0.535 0.70 0.035], 'HorizontalAlignment', 'left');

lbl(['Preview: 20 rows from each of 20 points through the file (0%, 5% ... 95%). ' ...
    'Check that each column holds what you chose above.'], [0.03 0.48 0.94 0.035]);
h.table = uitable(fig, 'Units', 'normalized', 'Position', [0.03 0.09 0.94 0.39], ...
    'RowName', 'numbered', 'FontSize', 9);

mk('pushbutton', 'Cancel', [0.60 0.02 0.15 0.05], 'Callback', @(~, ~) uiresume(fig));
mk('pushbutton', 'Continue', [0.77 0.02 0.20 0.05], 'FontWeight', 'bold', ...
    'BackgroundColor', [0.2 0.45 0.8], 'ForegroundColor', 'w', ...
    'Callback', @(~, ~) setupContinue(fig));

% --- Everything the buttons need, stored inside the window
U.projectDir  = projectDir;
U.speciesList = speciesList;
U.depDir      = '';
U.depName     = '';
U.prefill     = struct();                  % values from the folder's settings sheet, if any
U.usePrefill  = false;                     % true when the chosen file matches that sheet
U.L           = [];                        % layout of the chosen raw file
U.h           = h;
U.result      = [];
fig.UserData  = U;
fig.CloseRequestFcn = @(~, ~) uiresume(fig);   % closing the window = Cancel

uiwait(fig);                               % wait for Continue or Cancel
cfg = [];
if isvalid(fig)
    cfg = fig.UserData.result;             % [] if cancelled
    delete(fig);
end
end


function setupBrowse(fig)
% Browse...: choose the deployment folder, list its raw data files, and
% pre-fill from its settings sheet if it has been processed before.
U = fig.UserData;
% When this function ends by any route (folder chosen, Cancel, or a
% warning about the folder), bring the setup window back to the front, so
% you can carry on filling it in without clicking it first. onCleanup runs
% bringToFront (see editComment) automatically as setupBrowse returns.
% (Python note: a try/finally that raises and focuses the setup window.)
backToSetup = onCleanup(@() bringToFront(fig)); %#ok<NASGU> kept alive until return
d = uigetdir(U.projectDir, 'Choose the deployment folder');
if isequal(d, 0), return; end              % cancelled
[parent, name] = fileparts(d);
if ~strcmpi(fullfile(parent), fullfile(U.projectDir))
    warndlg(sprintf(['The deployment folder must be directly inside the project ' ...
        'folder (the folder this script is saved in):\n%s'], U.projectDir), ...
        'Wrong folder', 'modal');
    return
end
procDir = fullfile(d, 'Data', 'Processed');
rawDir  = fullfile(d, 'Data', 'Raw');
if ~isfolder(rawDir) && ~isfolder(procDir)
    warndlg(sprintf('This folder has no Data\\Raw or Data\\Processed folder:\n%s', d), ...
        'No data folder', 'modal');
    return
end

% --- Data files: Processed first, then Raw. The list shows each file with
%     its folder (e.g. Processed\gm260922-H6.csv, Raw\ECG_DATA.csv).
%     Processed: text files only, leaving out the sheets this script saves
%     there (_Heartbeats, _Settings) and any _Diagnostics sheet.
%     Raw: text files first; this script's saved copy is left out.
fileNames = {};  fileDirs = {};  labels = {};
if isfolder(procDir)
    f  = dir(procDir);
    fn = {f(~[f.isdir]).name};
    keep = endsWith(lower(fn), {'.txt', '.csv'}) & ~startsWith(fn, '.') & ...
        ~endsWith(fn, {'_Heartbeats.csv', '_Settings.csv', '_Diagnostics.csv'});
    fn = sort(fn(keep));
    fileNames = [fileNames, fn];
    fileDirs  = [fileDirs, repmat({procDir}, 1, numel(fn))];
    labels    = [labels, cellfun(@(x) ['Processed\' x], fn, 'UniformOutput', false)];
end
if isfolder(rawDir)
    f  = dir(rawDir);
    fn = {f(~[f.isdir]).name};
    fn = fn(~startsWith(fn, '.') & ~endsWith(fn, '_imported_time_depth_ecg.mat'));
    isText = endsWith(lower(fn), {'.txt', '.csv'});
    fn = [sort(fn(isText)), sort(fn(~isText))];
    fileNames = [fileNames, fn];
    fileDirs  = [fileDirs, repmat({rawDir}, 1, numel(fn))];
    labels    = [labels, cellfun(@(x) ['Raw\' x], fn, 'UniformOutput', false)];
end
if isempty(fileNames)
    warndlg(sprintf('No data files found in Data\\Processed or Data\\Raw:\n%s', d), ...
        'No files', 'modal');
    return
end

% --- Pre-fill from this deployment's settings sheet, if there is one
U.depDir    = d;
U.depName   = name;
U.fileNames = fileNames;                   % file names, in list order
U.fileDirs  = fileDirs;                    % the folder of each file
U.prefill   = struct();
sheet = fullfile(d, 'Data', 'Processed', [name '_Settings.csv']);
if isfile(sheet)
    U.prefill = readSettingsSheet(sheet);
end
U.h.dep.String = name;
k = 1;                                     % first file (Processed first, then Raw)
if isfield(U.prefill, 'rawFile')
    kk = find(strcmp(fileNames, settingToText(U.prefill.rawFile)), 1);   % Processed first, as in PATHS
    if ~isempty(kk), k = kk; end
end
set(U.h.raw, 'String', labels, 'Value', k);
if isfield(U.prefill, 'species') && ~isempty(U.prefill.species)
    U.h.speciesEdit.String = settingToText(U.prefill.species);
end
if isfield(U.prefill, 'notes')
    U.h.notes.String = settingToText(U.prefill.notes);
end
if isfield(U.prefill, 'sampleRateHz')
    U.h.rate.String = settingToText(U.prefill.sampleRateHz);
end
fig.UserData = U;
setupRawChanged(fig);
end


function setupRawChanged(fig)
% A raw data file was chosen: read the top of it, fill in the column lists
% (from the settings sheet if it was recorded with this file, otherwise
% best guesses) and the preview table.
U = fig.UserData;
h = U.h;
files = h.raw.String;
if isempty(U.depDir) || isempty(files), return; end
if ischar(files), files = {files}; end
rawFile   = U.fileNames{h.raw.Value};     % file name only (the list also shows its folder)
colKeys   = {'time', 'ecg', 'depth', 'ax', 'ay', 'az'};
colFields = {'timeChannel', 'ecgChannel', 'depthChannel', 'accelX', 'accelY', 'accelZ'};

try
    L = readFileLayout(fullfile(U.fileDirs{h.raw.Value}, rawFile));
catch err
    U.L = [];
    fig.UserData = U;
    set(h.info, 'String', ['Cannot read this file: ' err.message], 'ForegroundColor', [0.8 0 0]);
    for j = 1:6, set(h.(colKeys{j}), 'String', {'(none)'}, 'Value', 1); end
    set(h.table, 'Data', [], 'ColumnName', {});
    return
end

% --- One label per column: its name if it has one, otherwise its number
labels = cell(1, L.nCols);
for j = 1:L.nCols
    if j <= numel(L.names) && ~isempty(L.names{j})
        labels{j} = sprintf('%d: %s', j, L.names{j});
    else
        labels{j} = sprintf('Column %d', j);
    end
end

% --- Choices: as recorded (same file), or best guesses
U.usePrefill = isfield(U.prefill, 'rawFile') && ...
    strcmp(settingToText(U.prefill.rawFile), rawFile);
guess = setupGuessColumns(L);
for j = 1:6
    if U.usePrefill && isfield(U.prefill, colFields{j})
        idx = setupColumnIndex(U.prefill.(colFields{j}), L);
    else
        idx = guess(j);
    end
    set(h.(colKeys{j}), 'String', [{'(none)'}, labels], 'Value', idx + 1);
end
set(h.table, 'Data', L.preview, 'ColumnName', labels, 'RowName', L.previewRows);

infoTxt = sprintf('%s, columns separated by %s, %d columns', L.fileType, L.fileSep, L.nCols);
if ~isnan(L.interval)
    infoTxt = sprintf('%s  |  sampling rate in the file header: %g Hz', infoTxt, 1 / L.interval);
end
if U.usePrefill
    infoTxt = [infoTxt '  |  pre-filled from this deployment''s settings sheet'];
end
set(h.info, 'String', infoTxt, 'ForegroundColor', [0.2 0.2 0.6]);
U.L = L;
fig.UserData = U;
setupTimeChanged(fig);
end


function setupTimeChanged(fig)
% The sampling rate box is only used when there is no time column.
h = fig.UserData.h;
if h.time.Value == 1                       % (none)
    set(h.rate, 'Enable', 'on');
else
    set(h.rate, 'Enable', 'off');
end
end


function setupSpeciesPicked(fig)
% Picking an existing species copies it into the species box.
h = fig.UserData.h;
if h.speciesPick.Value > 1
    h.speciesEdit.String = h.speciesPick.String{h.speciesPick.Value};
end
end


function setupContinue(fig)
% Continue: checks the choices, then returns them as the settings.
U = fig.UserData;  h = U.h;  L = U.L;
if isempty(U.depDir)
    warndlg('Choose the deployment folder first (Browse...).', 'Setup', 'modal');
    return
end
if isempty(L)
    warndlg('Choose a raw data file that the script can read.', 'Setup', 'modal');
    return
end
% --- Same file name in Processed and Raw: PATHS always uses the one in
%     Processed, so a Raw copy with the same name cannot be chosen
fName = U.fileNames{h.raw.Value};
if strcmp(U.fileDirs{h.raw.Value}, fullfile(U.depDir, 'Data', 'Raw')) && ...
        isfile(fullfile(U.depDir, 'Data', 'Processed', fName))
    warndlg(sprintf(['%s is in both Processed and Raw. The script always uses ' ...
        'the copy in Processed, so choose Processed\\%s from the list, or rename ' ...
        'one of them.'], fName, fName), 'Setup', 'modal');
    return
end
species = strtrim(h.speciesEdit.String);
if isempty(species)
    warndlg('Enter the species (pick an existing one, or type a new one).', 'Setup', 'modal');
    return
end
k = find(strcmpi(U.speciesList, species), 1);
if ~isempty(k), species = U.speciesList{k}; end   % same spelling and capitals as before

sel = [h.time.Value, h.ecg.Value, h.depth.Value, h.ax.Value, h.ay.Value, h.az.Value] - 1;   % 0 = none
if sel(2) == 0
    warndlg('Choose the ECG column.', 'Setup', 'modal');
    return
end
used = sel(sel > 0);
if numel(unique(used)) < numel(used)
    warndlg('The same column is chosen more than once. Each column can only be used once.', ...
        'Setup', 'modal');
    return
end
rate = [];
if sel(1) == 0
    rate = str2double(h.rate.String);
    if isnan(rate) || rate <= 0
        warndlg('Time is (none), so enter the sampling rate in Hz (e.g. 250).', 'Setup', 'modal');
        return
    end
end

% --- Column settings: kept exactly as recorded if unchanged; otherwise
%     the column's name (if the names are clear) or its number
colFields = {'timeChannel', 'ecgChannel', 'depthChannel', 'accelX', 'accelY', 'accelZ'};
useNames  = ~isempty(L.names) && numel(L.names) == L.nCols && ...
    numel(unique(L.names)) == numel(L.names);
cfg.species    = species;
cfg.deployment = U.depName;
cfg.rawFile    = U.fileNames{h.raw.Value};   % file name only; PATHS finds its folder
for j = 1:6
    i = sel(j);
    if U.usePrefill && isfield(U.prefill, colFields{j}) && ...
            setupColumnIndex(U.prefill.(colFields{j}), L) == i
        spec = U.prefill.(colFields{j});   % unchanged: exactly as recorded
    elseif i == 0
        spec = [];
    elseif useNames
        spec = L.names{i};
    else
        spec = i;
    end
    cfg.(colFields{j}) = spec;
end
cfg.sampleRateHz = rate;
cfg.notes        = strtrim(h.notes.String);
cfg.tagOnTime    = [];                     % clicked on the overview, unless recorded
cfg.tagOffTime   = [];
if isfield(U.prefill, 'tagOnTime'),  cfg.tagOnTime  = U.prefill.tagOnTime;  end
if isfield(U.prefill, 'tagOffTime'), cfg.tagOffTime = U.prefill.tagOffTime; end

U.result = cfg;
fig.UserData = U;
uiresume(fig);
end


function idx = setupColumnIndex(spec, L)
% Turns a recorded column setting (a name or a number) into a column number
% in this file; 0 if empty or not found.
idx = 0;
if isempty(spec), return; end
if isnumeric(spec)
    if spec(1) >= 1 && spec(1) <= L.nCols && spec(1) == round(spec(1))
        idx = spec(1);
    end
else
    k = find(strcmp(L.names, char(spec)), 1);
    if ~isempty(k) && k <= L.nCols, idx = k; end
end
end


function g = setupGuessColumns(L)
% Best guesses for [time ecg depth accX accY accZ] (0 = none): from the
% column names if the file has them; otherwise time = the first column if
% it rises evenly, and ECG = the first column that is not time.
g  = zeros(1, 6);
nm = lower(L.names);
match = @(pat) find(~cellfun('isempty', regexp(nm, pat, 'once')));
if ~isempty(nm)
    k = match('time');   if ~isempty(k), g(1) = k(1); end
    k = match('ecg');    if ~isempty(k), g(2) = k(1); end
    k = match('depth');  if ~isempty(k), g(3) = k(1); end
    k = match('acc');                      % up to three acceleration columns
    nA = min(3, numel(k));
    g(4:3 + nA) = k(1:nA);
end
if g(1) == 0 && size(L.preview, 1) > 2     % first column rising evenly = time
    d = diff(L.preview(1:min(20, end), 1));     % first block only (consecutive rows)
    if all(d > 0) && max(d) - min(d) < 0.01 * median(d), g(1) = 1; end
end
if g(2) == 0                               % ECG: first column that is not time
    k = find((1:L.nCols) ~= g(1), 1);
    if ~isempty(k), g(2) = k; end
end
g(g > L.nCols) = 0;
end


function [vals, source] = startingValues(settings, fieldList, paths)
% NEW deployments: starting values for the settings in fieldList, from
%   1) this deployment's own settings sheet, if it was processed before;
%   2) otherwise the most recently recorded deployment of the same species
%      (the one whose settings sheet was saved most recently);
%   3) otherwise the values in the script.
% Returns the values and a short description of where they came from.
vals = struct();
for j = 1:numel(fieldList)
    vals.(fieldList{j}) = settings.(fieldList{j});   % script values, by default
end
source = sprintf('the script (no earlier %s deployment)', settings.species);
sv = struct();

own = fullfile(paths.processed, [settings.deployment '_Settings.csv']);
refFile = fullfile(paths.root, 'HeartRate_Reference_Settings.csv');
if isfile(own)
    sv = readSettingsSheet(own);
    source = 'this deployment''s own settings sheet (processed before)';
elseif isfile(refFile)
    ref = readcell(refFile, 'Delimiter', ',', 'DatetimeType', 'text');
    ref = cellfun(@settingToText, ref, 'UniformOutput', false);
    sc  = find(strcmp(ref(1, :), 'Species'), 1);
    dc  = find(strcmp(ref(1, :), 'Deployment'), 1);
    if ~isempty(sc) && ~isempty(dc) && size(ref, 1) > 1
        rows = find(strcmpi(ref(2:end, sc), settings.species)) + 1;   % same species
        best = [];  bestDate = -Inf;
        for r = rows(:)'
            dep = ref{r, dc};
            d = dir(fullfile(paths.root, dep, 'Data', 'Processed', [dep '_Settings.csv']));
            if isempty(d), dn = -1; else, dn = d.datenum; end    % no sheet found: oldest
            if dn > bestDate, bestDate = dn; best = r; end
        end
        if ~isempty(best)
            for j = 1:size(ref, 2)         % that deployment's row, as settings
                if startsWith(ref{1, j}, 'settings.')
                    sv.(extractAfter(ref{1, j}, 'settings.')) = textToSetting(ref{best, j});
                end
            end
            source = sprintf('%s (most recent %s deployment)', ref{best, dc}, settings.species);
        end
    end
end

% --- Use the recorded values where there are any
for j = 1:numel(fieldList)
    f = fieldList{j};
    if isfield(sv, f) && ~isempty(sv.(f))
        vals.(f) = sv.(f);
    end
end
end


function [vals, ecgFilt, polarityNote] = filterTuningWindow(data, fs, settings, ...
    startSource, accNames, hasDepth, nStrips, rangeTxt)
% The filter tuning window, used for new deployments (FILTERING section)
% and by Change filter... in the review. Acceleration/depth strips, raw
% ECG and filtered ECG, with the filter settings in a panel on the right.
% Changing a value (then Enter) re-filters the whole deployment and redraws
% whatever stretch is on screen. Reset returns to the starting values.
% Apply & continue returns the values chosen (vals), the filtered ECG and
% the polarity note. Closing the window raises an error with the ID
% BEAT:filterClosed: during a run it stops the script; from the review it
% simply means "no change".
t = data.Time;
fig = figure('Name', 'Filter tuning', 'NumberTitle', 'off', ...
    'Units', 'normalized', 'Position', [0.03 0.05 0.94 0.85]);
[stripPos, mainPos] = panelLayout(nStrips, 2, 0.08, 0.93, 0.12, 0.02, 0.72);
[sAx, sLines, sSigs] = addStrips(fig, stripPos, accNames, hasDepth, data);
axR = axes(fig, 'Position', mainPos(1, :));    % raw ECG
axF = axes(fig, 'Position', mainPos(2, :));    % filtered ECG
hR  = plot(axR, NaN, NaN, 'Color', [0.8 0 0]); % raw ECG: red
hF  = plot(axF, NaN, NaN, 'k');                % filtered ECG: black
ylabel(axR, 'Raw ECG');
ylabel(axF, 'Filtered ECG');
xlabel(axF, 'Time (s)');
grid(axR, 'on');  grid(axF, 'on');
allAx = [sAx axR axF];                     % every panel, top to bottom
linkaxes(allAx, 'x');
axR.XTickLabel = {};                       % time labels only on the bottom panel
setTimeOnlyNavigation(fig, allAx);
for s = 1:numel(sAx)                       % always refit y to the visible traces
    keepYFitted(sAx(s), sLines([sLines.Parent] == sAx(s)));
end
keepYFitted(axR, hR);
keepYFitted(axF, hF);
set(axF, 'XLim', [t(1) t(end)]);

% --- Settings panel on the right
pnl = uipanel(fig, 'Units', 'normalized', 'Position', [0.81 0.02 0.18 0.95], ...
    'Title', 'Filter settings', 'FontSize', 10, 'FontWeight', 'bold');
pc  = @(style, str, pos, varargin) uicontrol(pnl, 'Style', style, 'String', str, ...
    'Units', 'normalized', 'Position', pos, 'FontSize', 10, varargin{:});
ptx = @(str, pos, varargin) pc('text', str, pos, 'HorizontalAlignment', 'left', varargin{:});
nyq = fs / 2;
grey = [0.35 0.35 0.35];

ptx(sprintf('Starting values from: %s\nAfter typing a value, press Enter.', startSource), ...
    [0.03 0.925 0.94 0.065], 'FontSize', 8, 'ForegroundColor', [0.2 0.2 0.6]);

dHP = 'Removes slow drift (breathing, movement, depth changes). Raise to flatten the baseline; too high shrinks wide QRS.';
tipR = 'Range used in other deployments of the same species (n = number of deployments)';
blue = [0.2 0.2 0.6];
ptx('High-pass (Hz)', [0.05 0.875 0.50 0.03], 'Tooltip', dHP, 'FontSize', 9, 'FontWeight', 'bold');
ptx(rangeTxt.highPassHz, [0.57 0.875 0.41 0.03], 'FontSize', 8, 'ForegroundColor', blue, 'Tooltip', tipR);
h.hp = pc('edit', '', [0.05 0.839 0.38 0.033], 'Tooltip', dHP);
ptx('typical 0.5-5', [0.46 0.837 0.52 0.03], 'FontSize', 9);
ptx(dHP, [0.05 0.778 0.93 0.056], 'FontSize', 8, 'ForegroundColor', grey);

dLP = 'Removes fast jitter. Lower to smooth more; too low blunts sharp R peaks.';
ptx('Low-pass (Hz)', [0.05 0.745 0.50 0.03], 'Tooltip', dLP, 'FontSize', 9, 'FontWeight', 'bold');
ptx(rangeTxt.lowPassHz, [0.57 0.745 0.41 0.03], 'FontSize', 8, 'ForegroundColor', blue, 'Tooltip', tipR);
h.lp = pc('edit', '', [0.05 0.709 0.38 0.033], 'Tooltip', dLP);
ptx(sprintf('typical 25-50 (< %g)', nyq), [0.46 0.707 0.52 0.03], 'FontSize', 9);
ptx(dLP, [0.05 0.648 0.93 0.056], 'FontSize', 8, 'ForegroundColor', grey);

dOrd = 'How sharply the filter cuts off. Higher is sharper but can add ripples ("ringing") beside big peaks.';
ptx('Order', [0.05 0.615 0.50 0.03], 'Tooltip', dOrd, 'FontSize', 9, 'FontWeight', 'bold');
ptx(rangeTxt.filterOrder, [0.57 0.615 0.41 0.03], 'FontSize', 8, 'ForegroundColor', blue, 'Tooltip', tipR);
h.order = pc('edit', '', [0.05 0.579 0.38 0.033], 'Tooltip', dOrd);
ptx('typical 2-4', [0.46 0.577 0.52 0.03], 'FontSize', 9);
ptx(dOrd, [0.05 0.518 0.93 0.056], 'FontSize', 8, 'ForegroundColor', grey);

dInv = 'Flips the filtered ECG so R waves point up. Tick it if they point down (see the polarity check below).';
h.inv = pc('checkbox', 'Invert (R waves point down)', [0.05 0.47 0.90 0.04], 'Tooltip', dInv);
ptx(dInv, [0.05 0.41 0.93 0.056], 'FontSize', 8, 'ForegroundColor', grey);

h.polarity = ptx('', [0.05 0.28 0.90 0.11], 'FontSize', 9);
pc('pushbutton', 'Reset to starting values', [0.05 0.065 0.90 0.045], ...
    'Callback', @(~, ~) filterTuneRun(fig, fig.UserData.start));
pc('pushbutton', 'Apply & continue', [0.05 0.01 0.90 0.05], 'FontWeight', 'bold', ...
    'BackgroundColor', [0.2 0.45 0.8], 'ForegroundColor', 'w', ...
    'Callback', @(~, ~) filterTuneApply(fig));
set([h.hp h.lp h.order h.inv], 'Callback', @(~, ~) filterTuneUpdate(fig));

% --- Everything the callbacks need, stored inside the window
F.t        = t;
F.fs       = fs;
F.raw      = data.ECG;
F.axF      = axF;
F.axTop    = allAx(1);
F.hLines   = [sLines hR hF];               % strip lines, raw, filtered (last)
F.sigs     = [sSigs, {data.ECG, []}];      % filtered ECG is filled in below
F.start    = struct('highPassHz', settings.highPassHz, 'lowPassHz', settings.lowPassHz, ...
    'filterOrder', settings.filterOrder, 'invertECG', logical(settings.invertECG));
F.vals     = F.start;
F.polarity = '';
F.h        = h;
F.accepted = false;
fig.UserData = F;
fig.CloseRequestFcn = @(~, ~) uiresume(fig);   % closing = stop (see below)
addlistener(axF, 'XLim', 'PostSet', @(~, ~) filterTuneRefresh(fig));

filterTuneRun(fig, F.start);               % first filter and draw
uiwait(fig);                               % wait for Apply & continue
if ~isvalid(fig) || ~fig.UserData.accepted
    if isvalid(fig), delete(fig); end
    error('BEAT:filterClosed', ...
        'The filter tuning window was closed before Apply & continue. Run the script again.');
end
F = fig.UserData;
vals         = F.vals;
ecgFilt      = F.sigs{end};
polarityNote = F.polarity;
delete(fig);
end


function ok = filterTuneRun(fig, v)
% Filters the whole ECG with the values in v and redraws. If the values
% are not valid, shows a message, changes nothing and returns false.
F   = fig.UserData;
nyq = F.fs / 2;
ok  = false;
if ~(v.highPassHz > 0 && v.highPassHz < v.lowPassHz && v.lowPassHz < nyq)   % NaN fails too
    warndlg(sprintf(['Need 0 < high-pass < low-pass < %g Hz (half the ' ...
        'sampling rate).'], nyq), 'Check filter values', 'modal');
    return
end
if ~(v.filterOrder >= 1 && v.filterOrder <= 10 && v.filterOrder == round(v.filterOrder))
    warndlg('Order must be a whole number from 1 to 10 (typical 2-4).', ...
        'Check filter values', 'modal');
    return
end
title(F.axTop, 'Filtering... (a few seconds)', 'Color', [0.8 0.4 0]);
drawnow;
[ecgF, pol] = filterECG(F.raw, F.fs, v.highPassHz, v.lowPassHz, v.filterOrder, v.invertECG);
F.sigs{end} = ecgF;
F.vals      = v;
F.polarity  = pol;
fig.UserData = F;

filterTuneShow(F.h, v);                    % boxes show the values in use
pol = strrep(pol, 'consider settings.invertECG = true', 'consider ticking Invert');
pol = strrep(pol, 'settings.invertECG = false', 'leave Invert unticked');
set(F.h.polarity, 'String', sprintf('Polarity check (before Invert): largest deflections point %s', pol));
desc = sprintf('%g-%g Hz, order %d, inverted: %s', v.highPassHz, v.lowPassHz, ...
    v.filterOrder, mat2str(v.invertECG));
title(F.axTop, ['Filter tuning: ' desc], 'Color', [0 0.45 0]);
filterTuneRefresh(fig);
ok = true;
end


function filterTuneUpdate(fig)
% A value was changed in the panel: re-filter with the new values, or put
% the last good values back if they are not valid.
F = fig.UserData;
v.highPassHz  = str2double(F.h.hp.String);
v.lowPassHz   = str2double(F.h.lp.String);
v.filterOrder = str2double(F.h.order.String);
v.invertECG   = logical(F.h.inv.Value);
if isequal(v, F.vals), return; end         % nothing actually changed
if ~filterTuneRun(fig, v)
    filterTuneShow(F.h, F.vals);
end
end


function filterTuneShow(h, v)
% Shows the values in v in the panel's boxes.
set(h.hp,    'String', sprintf('%g', v.highPassHz));
set(h.lp,    'String', sprintf('%g', v.lowPassHz));
set(h.order, 'String', sprintf('%g', v.filterOrder));
set(h.inv,   'Value', v.invertECG);
end


function filterTuneRefresh(fig)
% Redraws every panel for the stretch on screen, with the current filter.
if ~isvalid(fig), return; end
F = fig.UserData;
if isempty(F.sigs{end}), return; end       % not filtered yet
refreshTraces(F.axF, F.hLines, F.t, F.sigs, F.fs);
end


function filterTuneApply(fig)
% Apply & continue: keep the current values and let the script carry on.
F = fig.UserData;
F.accepted = true;
fig.UserData = F;
uiresume(fig);
end


function [vals, beats, cand, nOversized] = detectionTuningWindow(data, fs, settings, ...
    accNames, hasDepth, nStrips, rangeTxt)
% NEW deployments: the detection tuning window. Acceleration/depth strips
% and the filtered ECG with red circles on the detected beats, with the
% detection settings on the right, in two tabs:
%   Main     - Min and Max heart rate (usually the only values to check),
%              each with its description
%   Advanced - Strictness and Shape cut-off (how beats are chosen), then
%              the peak measurements (stands-out, steepness, width, noise
%              window, oversized peaks). To keep the tab readable, the
%              descriptions are tooltips on each name and box; a line at
%              the top says to hover over the names.
% (Where the starting values came from is printed in the Command Window.)
% Changing a value (then Enter) reruns detection on the whole deployment
% (detectShapeRhythm) and redraws. Reset returns to the starting values.
% Apply & continue returns the values chosen (vals) and their detection
% results. Closing the window stops the script.
t = data.Time;
fig = figure('Name', 'Detection tuning', 'NumberTitle', 'off', ...
    'Units', 'normalized', 'Position', [0.03 0.05 0.94 0.85]);
[stripPos, mainPos] = panelLayout(nStrips, 1, 0.08, 0.93, 0.11, 0.03, 0.72);
[sAx, sLines, sSigs] = addStrips(fig, stripPos, accNames, hasDepth, data);
axE = axes(fig, 'Position', mainPos(1, :));    % filtered ECG
hE  = plot(axE, NaN, NaN, 'k');
hold(axE, 'on');
hB  = plot(axE, NaN, NaN, 'o', 'LineStyle', 'none', 'MarkerSize', 6, ...
    'MarkerFaceColor', [0.85 0 0], 'MarkerEdgeColor', [0.85 0 0]);   % red circles
hold(axE, 'off');
ylabel(axE, 'Filtered ECG');
xlabel(axE, 'Time (s)');
grid(axE, 'on');
allAx = [sAx axE];                         % every panel, top to bottom
linkaxes(allAx, 'x');
setTimeOnlyNavigation(fig, allAx);
for s = 1:numel(sAx)                       % always refit y to the visible traces
    keepYFitted(sAx(s), sLines([sLines.Parent] == sAx(s)));
end
keepYFitted(axE, [hE hB]);                 % fit the trace AND the circles
set(axE, 'XLim', [t(1) t(end)]);

% --- The settings: field, label, typical range, description (shown on the
%     Main tab, and the tooltip everywhere), tab, group heading (Advanced)
spec = { ...
    'minHR',        'Min heart rate (bpm)',  'slowest expected', ...
    ['A gap longer than 60 / min HR seconds ends the rhythm (the detector ' ...
    'starts again after it), and in the review any beat after such a gap ' ...
    'becomes an x. Set a little below the slowest real heart rate expected.'], 'main', '';
    'maxHR',        'Max heart rate (bpm)',  'fastest expected', ...
    ['Beats can never be closer together than 60 / max HR seconds. Set a ' ...
    'little above the fastest real heart rate expected (e.g. at the surface).'], 'main', '';
    'strictness',   'Strictness',            'typical 0-2', ...
    ['How sure the detector must be before it keeps a beat. Each beat''s ' ...
    'confidence = how much better it fits (shape, height, timing) than the ' ...
    'next-best peak in the same beat slot; beats below Strictness are ' ...
    'dropped. 0 = keep all; higher = fewer false beats, more missed.'], 'adv', 'Choosing beats';
    'shapeCutoff',  'Shape cut-off',         'typical 0.75-0.90', ...
    ['How closely a peak must match the typical beat shape of this ' ...
    'deployment (1 = identical, 0 = unrelated); peaks below it are ' ...
    'penalised. Lower (e.g. 0.75) if beat shape varies: more beats found, ' ...
    'but more false. Higher (e.g. 0.90): fewer false, more missed.'], 'adv', '';
    'minStandOut',  'Stands-out ratio',      'typical 3-30', ...
    ['Times taller than the background (typical level between beats). ' ...
    'Peaks need half of this to be considered. Raise: fewer noise bumps; ' ...
    'lower: catches small beats.'], 'adv', 'Peak measurements';
    'minSteepness', 'Steepness ratio',       'typical 3-20', ...
    ['Times steeper its rise/fall must be than the background. Peaks need ' ...
    'half of this to be considered. Raise to reject rounded bumps (T waves, movement).'], 'adv', '';
    'maxWidthMs',   'Max width (ms)',        'typical 50-120', ...
    ['Widest a peak can be (at half its height); peaks up to twice this ' ...
    'are considered. Lower to reject broad bumps; raise for wide QRS.'], 'adv', '';
    'noiseWindowS', 'Noise window (s)',      'typical 3-10', ...
    ['Seconds used to measure the background (typical level between ' ...
    'beats). Shorter adapts faster to noisy patches.'], 'adv', '';
    'maxRelSize',   'Oversized size (x)',    'typical 2-5', ...
    ['A beat this many times bigger than its neighbours is removed ' ...
    '(e.g. surfacing). Lower removes more.'], 'adv', '';
    'nNeighbors',   'Neighbours each side',  'typical 3-10', ...
    'How many beats on each side it is compared with, for the oversized check.', 'adv', ''};

% --- Tabs on the right; buttons below them
tg    = uitabgroup(fig, 'Units', 'normalized', 'Position', [0.81 0.10 0.18 0.88]);
tMain = uitab(tg, 'Title', 'Main');
tAdv  = uitab(tg, 'Title', 'Advanced');
tc  = @(parent, style, str, pos, varargin) uicontrol(parent, 'Style', style, 'String', str, ...
    'Units', 'normalized', 'Position', pos, 'FontSize', 10, varargin{:});
ttx = @(parent, str, pos, varargin) tc(parent, 'text', str, pos, ...
    'HorizontalAlignment', 'left', varargin{:});
blue = [0.2 0.2 0.6];  grey = [0.35 0.35 0.35];
tipR = 'Range used in other deployments of the same species (n = number of deployments)';

% Main tab: what the detector does, then Min and Max heart rate with their
% descriptions (there is room for them here), then how to enter a value
ttx(tMain, ['Shape and rhythm detector: beats are chosen by their shape ' ...
    '(learned from this deployment) and by their rhythm. Check the heart ' ...
    'rate range here; everything else is on Advanced.'], ...
    [0.05 0.85 0.90 0.13], 'FontSize', 9);
mainRows = find(strcmp(spec(:, 5), 'main'));
for m = 1:numel(mainRows)
    k = mainRows(m);
    y = 0.79 - (m - 1) * 0.22;             % name; range; box + typical; description
    ttx(tMain, spec{k, 2}, [0.05 y 0.90 0.03], 'Tooltip', spec{k, 4}, ...
        'FontSize', 9, 'FontWeight', 'bold');
    ttx(tMain, rangeTxt.(spec{k, 1}), [0.05 y - 0.03 0.90 0.028], 'FontSize', 8, ...
        'ForegroundColor', blue, 'Tooltip', tipR);
    h.(spec{k, 1}) = tc(tMain, 'edit', '', [0.05 y - 0.07 0.40 0.036], ...
        'Tooltip', spec{k, 4}, 'Callback', @(~, ~) detectTuneUpdate(fig));
    ttx(tMain, spec{k, 3}, [0.48 y - 0.072 0.50 0.03], 'FontSize', 9);
    ttx(tMain, spec{k, 4}, [0.05 y - 0.20 0.93 0.125], 'FontSize', 8, 'ForegroundColor', grey);
end
ttx(tMain, 'After typing a value, press Enter.', [0.05 0.30 0.90 0.04], ...
    'FontSize', 9, 'ForegroundColor', blue);

% Advanced tab: a hint, then each group (heading) and its rows: name and
% species range on one line, box and typical range on the next. The
% descriptions are tooltips on the name and the box.
ttx(tAdv, ['Hover over a setting''s name to see what it does. ' ...
    'After typing a value, press Enter.'], [0.05 0.925 0.92 0.06], ...
    'FontSize', 9, 'ForegroundColor', blue);
advRows = find(strcmp(spec(:, 5), 'adv'));
y = 0.905;                                 % top of the next item
for m = 1:numel(advRows)
    k = advRows(m);
    if ~isempty(spec{k, 6})                % a group heading first
        y = y - 0.05;
        ttx(tAdv, spec{k, 6}, [0.05 y 0.92 0.035], 'FontSize', 10, 'FontWeight', 'bold');
    end
    y = y - 0.04;
    ttx(tAdv, spec{k, 2}, [0.05 y 0.52 0.03], 'Tooltip', spec{k, 4}, ...
        'FontSize', 9, 'FontWeight', 'bold');
    ttx(tAdv, rangeTxt.(spec{k, 1}), [0.58 y 0.40 0.03], 'FontSize', 8, ...
        'ForegroundColor', blue, 'Tooltip', tipR);
    y = y - 0.04;
    h.(spec{k, 1}) = tc(tAdv, 'edit', '', [0.05 y 0.38 0.036], ...
        'Tooltip', spec{k, 4}, 'FontSize', 9, 'Callback', @(~, ~) detectTuneUpdate(fig));
    ttx(tAdv, spec{k, 3}, [0.46 y - 0.002 0.52 0.03], 'FontSize', 9);
    y = y - 0.015;                         % space before the next row
end

uicontrol(fig, 'Style', 'pushbutton', 'String', 'Reset to starting values', ...
    'Units', 'normalized', 'Position', [0.81 0.055 0.18 0.035], 'FontSize', 10, ...
    'Callback', @(~, ~) detectTuneRun(fig, fig.UserData.start));
uicontrol(fig, 'Style', 'pushbutton', 'String', 'Apply & continue', ...
    'Units', 'normalized', 'Position', [0.81 0.01 0.18 0.04], 'FontSize', 10, ...
    'FontWeight', 'bold', 'BackgroundColor', [0.2 0.45 0.8], 'ForegroundColor', 'w', ...
    'Callback', @(~, ~) detectTuneApply(fig));

% --- Everything the callbacks need, stored inside the window
fields = spec(:, 1)';                      % every value in the window
start = struct();
for k = 1:numel(fields)
    start.(fields{k}) = settings.(fields{k});
end
D.t          = t;
D.fs         = fs;
D.x          = data.ECG_filtered;
D.axE        = axE;
D.axTop      = allAx(1);
D.hLines     = [sLines hE];                % strip lines, then the ECG (last)
D.hB         = hB;
D.sigs       = [sSigs, {data.ECG_filtered}];
D.fields     = fields;
D.start      = start;
D.vals       = start;
D.beats      = [];
D.cand       = [];
D.nOversized = 0;
D.h          = h;
D.accepted   = false;
D.gapPct     = 5;                          % circle gap: % of the trace height on screen
if ispref('BEAT', 'markerGapPct')          % your Marker gap preference, if set
    D.gapPct = getpref('BEAT', 'markerGapPct');
end
fig.UserData = D;
fig.CloseRequestFcn = @(~, ~) uiresume(fig);   % closing = stop (see below)
addlistener(axE, 'XLim', 'PostSet', @(~, ~) detectTuneRefresh(fig));

detectTuneRun(fig, start);                 % first detection and draw
uiwait(fig);                               % wait for Apply & continue
if ~isvalid(fig) || ~fig.UserData.accepted
    if isvalid(fig), delete(fig); end
    error('The detection tuning window was closed before Apply & continue. Run the script again.');
end
D = fig.UserData;
vals       = D.vals;
beats      = D.beats;
cand       = D.cand;
nOversized = D.nOversized;
delete(fig);
end


function ok = detectTuneRun(fig, v)
% Runs detection on the whole deployment with the values in v and redraws.
% If a value is not valid, shows a message, changes nothing, returns false.
D  = fig.UserData;
ok = false;
num = D.fields;                            % every value in the window
vv  = cellfun(@(f) v.(f), num);
mustBePos = ~strcmp(num, 'strictness');    % strictness may be 0
if any(~isfinite(vv)) || any(vv(mustBePos) <= 0) || v.strictness < 0 || ...
        v.shapeCutoff >= 1 || v.nNeighbors ~= round(v.nNeighbors) || v.minHR >= v.maxHR
    warndlg(['Every value must be a number above 0 (Strictness may be 0), ' ...
        'Shape cut-off below 1, "neighbours each side" a whole number, and ' ...
        'Min heart rate below Max heart rate.'], 'Check detection values', 'modal');
    return
end
title(D.axTop, 'Detecting... (a few seconds)', 'Color', [0.8 0.4 0]);
drawnow;
[beats, cand, nOv] = detectShapeRhythm(D.t, D.x, D.fs, v);

% --- Red circles on each peak (the gap above it is added in detectTuneRefresh)
set(D.hB, 'XData', beats.Time, 'YData', beats.Height);

D.vals = v;  D.beats = beats;  D.cand = cand;  D.nOversized = nOv;
fig.UserData = D;
for k = 1:numel(num)                       % boxes show the values in use
    set(D.h.(num{k}), 'String', sprintf('%g', v.(num{k})));
end
hrTxt = 'n/a';
if height(beats) > 1
    hrTxt = sprintf('%.1f bpm', 60 / median(diff(beats.Time)));
end
line2 = sprintf(['Shape and rhythm detector: heart rate %g - %g bpm, strictness %g, ' ...
    'shape cut-off %g (peak measurements on the Advanced tab)'], ...
    v.minHR, v.maxHR, v.strictness, v.shapeCutoff);
title(D.axTop, {sprintf(['Detected beats: %d   |   peaks in the signal: %d   |   ' ...
    'removed as oversized: %d   |   typical heart rate: %s'], ...
    height(beats), height(cand), nOv, hrTxt), line2}, 'Color', [0 0.45 0]);
detectTuneRefresh(fig);
ok = true;
end


function detectTuneUpdate(fig)
% A value was changed in the panel: rerun detection with the new values,
% or put the last good values back if they are not valid.
D = fig.UserData;
v = struct();
for k = 1:numel(D.fields)
    v.(D.fields{k}) = str2double(D.h.(D.fields{k}).String);
end
if isequal(v, D.vals), return; end         % nothing actually changed
if ~detectTuneRun(fig, v)
    for k = 1:numel(D.fields)              % put the last good values back
        set(D.h.(D.fields{k}), 'String', sprintf('%g', D.vals.(D.fields{k})));
    end
end
end


function detectTuneRefresh(fig)
% Redraws every panel for the stretch on screen, including the circles.
% The circles sit above their peaks by D.gapPct % of the height of the
% filtered ECG on screen, so the gap looks the same at any zoom.
if ~isvalid(fig), return; end
D = fig.UserData;
if ~isempty(D.beats)
    xl  = D.axE.XLim;
    i1  = max(1, floor((xl(1) - D.t(1)) * D.fs) + 1);
    i2  = min(numel(D.t), ceil((xl(2) - D.t(1)) * D.fs) + 1);
    seg = D.x(i1:i2);
    rng = max(seg, [], 'omitnan') - min(seg, [], 'omitnan');
    if isempty(rng) || ~isfinite(rng) || rng <= 0, rng = 1; end
    set(D.hB, 'YData', D.beats.Height + D.gapPct / 100 * rng);
end
refreshDetection(D.axE, D.hLines, D.hB, D.t, D.sigs, D.fs);
end


function detectTuneApply(fig)
% Apply & continue: keep the current values and beats; let the script carry on.
D = fig.UserData;
D.accepted = true;
fig.UserData = D;
uiresume(fig);
end


function txt = speciesRanges(settings, fieldList, paths)
% For each setting in fieldList, text such as 'species: 15-20 (n=3)': the
% range of values used for this species in OTHER deployments, read from
% HeartRate_Reference_Settings.csv (n = number of deployments). Shown in
% the tuning panels. 'species: none yet' if there are none.
txt = struct();
for j = 1:numel(fieldList)
    txt.(fieldList{j}) = 'species: none yet';
end
refFile = fullfile(paths.root, 'HeartRate_Reference_Settings.csv');
if ~isfile(refFile), return; end
ref = readcell(refFile, 'Delimiter', ',', 'DatetimeType', 'text');
ref = cellfun(@settingToText, ref, 'UniformOutput', false);
sc  = find(strcmp(ref(1, :), 'Species'), 1);
dc  = find(strcmp(ref(1, :), 'Deployment'), 1);
if isempty(sc) || isempty(dc) || size(ref, 1) < 2, return; end
rows = find(strcmpi(ref(2:end, sc), settings.species) & ...
    ~strcmp(ref(2:end, dc), settings.deployment)) + 1;   % same species, other deployments
if isempty(rows), return; end
for j = 1:numel(fieldList)
    col = find(strcmp(ref(1, :), ['settings.' fieldList{j}]), 1);
    if isempty(col), continue; end
    v = str2double(ref(rows, col));
    v = v(~isnan(v));
    if isempty(v), continue; end
    if min(v) == max(v)
        r = sprintf('%g', v(1));
    else
        r = sprintf('%g-%g', min(v), max(v));
    end
    txt.(fieldList{j}) = sprintf('species: %s (n=%d)', r, numel(v));
end
end


function reviewRefresh(fig)
% Redraws the review window for the stretch on screen: the traces (using
% the filtered ECG stored in the window), then the markers, whose gap above
% the peaks depends on the height of the trace on screen.
if ~isvalid(fig), return; end
R = fig.UserData;
refreshTraces(R.axECG, R.hTraces, R.t, R.sigs, R.fs);
drawReviewMarkers(fig);                    % also refits the ECG panel to include them
end


function reviewChangeFilter(fig)
% Change filter... button: opens the filter tuning window with the filter
% in use. Apply & continue re-filters the deployment and redraws the review
% (beats stay at their times; unsaved edits are kept), then offers to record
% the new filter in the settings sheets. Closing the window changes nothing.
R = fig.UserData;
try
    [v, ecgF] = filterTuningWindow(R.data, R.fs, R.filter, ...
        'the filter in use in this review', R.accNames, R.hasDepth, R.nStrips, R.rangeTxt);
catch err
    if strcmp(err.identifier, 'BEAT:filterClosed')
        fprintf('Filter window closed: filter unchanged.\n');
        return
    end
    rethrow(err);
end
if ~isvalid(fig), return; end
R = fig.UserData;                          % read again, in case anything changed
if isequal(v, R.filter)
    fprintf('Filter unchanged.\n');
    return
end

% --- Use the new filtered ECG in the review
R.filter    = v;
R.ecg       = ecgF;                        % for snapping new markers and marker heights
R.sigs{end} = ecgF;                        % for drawing the trace
fig.UserData = R;
reviewRefresh(fig);
drawReviewMarkers(fig);
desc = sprintf('%g-%g Hz, order %d, inverted: %s', v.highPassHz, v.lowPassHz, ...
    v.filterOrder, mat2str(v.invertECG));
fprintf('Review now uses: %s\n', desc);

% --- Record it?
if R.viewOnly
    fprintf('View only: the settings sheets are not changed.\n');
    return
end
choice = questdlg(sprintf(['The review now uses a different filter:\n%s\n\n' ...
    'Update sheets: record it in this deployment''s settings sheet and the ' ...
    'reference sheet.\nJust for this session: use it now; the recorded ' ...
    'settings stay as they are.'], desc), 'Record new filter?', ...
    'Update sheets', 'Just for this session', 'Update sheets');
if strcmp(choice, 'Update sheets')
    if updateRecordedFilter(R, v)
        fprintf('New filter recorded in the settings sheets.\n');
    end
else
    fprintf('New filter used for this session only; settings sheets unchanged.\n');
end
end


function ok = updateRecordedFilter(R, v)
% Writes the filter values in v into the settings sheets.
ok = updateRecordedSettings(R, {'settings.highPassHz', 'settings.lowPassHz', ...
    'settings.filterOrder', 'settings.invertECG'}, ...
    {v.highPassHz, v.lowPassHz, v.filterOrder, v.invertECG});
end


function ok = updateRecordedSettings(R, names, values)
% Writes the given settings (names such as 'settings.minHR', and their
% values) into this deployment's settings sheet and its row in
% HeartRate_Reference_Settings.csv. Every other value is left exactly as it
% was. Returns false if a sheet could not be written.
ok = true;
newVals = cellfun(@settingToText, values, 'UniformOutput', false);
files = {R.settingsFile, R.referenceFile};
for f = 1:2
    if ~isfile(files{f}), continue; end
    c = readcell(files{f}, 'Delimiter', ',', 'DatetimeType', 'text');   % keep dates as text
    c = cellfun(@settingToText, c, 'UniformOutput', false);
    if f == 1
        rows = 2:size(c, 1);               % this deployment's sheet: its one row
    else
        dc = find(strcmp(c(1, :), 'Deployment'), 1);
        if isempty(dc), continue; end
        rows = find(strcmp(c(2:end, dc), R.deployment)) + 1;   % this deployment's row
    end
    for j = 1:numel(names)
        col = find(strcmp(c(1, :), names{j}), 1);
        if ~isempty(col), c(rows, col) = newVals(j); end
    end
    if ~writeWithRetry(@() writecell(c, files{f}), files{f}, ...
            'The change was not recorded in this sheet.')
        ok = false;
    end
end
end

function [noPrior, nNew] = enforceMinHR(time, noPrior, minHR)
% Any beat whose gap from the previous beat is longer than minHR allows
% (60/minHR s) becomes an x. Only adds x's; never removes them. Returns the
% updated x's and how many were added.
noPrior = logical(noPrior(:));
nNew = 0;
if numel(time) < 2 || isempty(minHR) || minHR <= 0, return; end
longGap = [false; diff(time(:)) > 60 / minHR];   % gap before each beat
nNew = sum(longGap & ~noPrior);
noPrior(longGap) = true;
end


function reviewPanel(fig)
% The panel on the right of the review window, as two tabs:
%   Settings      - Breaks (min heart rate; recorded in the settings
%                   sheets), Preferences (saved for you on this computer)
%                   and Change filter...
%   Extreme beats - highlight the slowest and fastest heart rates for a
%                   visual check (C1; edits are saved as usual)
R = fig.UserData;
tg   = uitabgroup(fig, 'Units', 'normalized', 'Position', [0.86 0.06 0.13 0.92]);
pnl  = uitab(tg, 'Title', 'Settings');     % "pnl": the existing settings layout goes here
tabE = uitab(tg, 'Title', 'Extreme beats');
% Opening the Extreme beats tab switches the highlighting on (fresh
% cut-offs); going back to Settings switches it off. There is no separate
% Highlight button: the tab itself is the switch.
tg.SelectionChangedFcn = @(~, ~) extTabChanged(fig);
R.hTabGroup = tg;
R.hTabExt   = tabE;
pc  = @(style, str, pos, varargin) uicontrol(pnl, 'Style', style, 'String', str, ...
    'Units', 'normalized', 'Position', pos, 'FontSize', 10, varargin{:});
ptx = @(str, pos, varargin) pc('text', str, pos, 'HorizontalAlignment', 'left', varargin{:});
blue = [0.2 0.2 0.6];  grey = [0.35 0.35 0.35];
tipR = 'Range used in other deployments of the same species (n = number of deployments)';

% --- Breaks: min heart rate
ptx('Breaks', [0.05 0.955 0.90 0.035], 'FontWeight', 'bold');
dHR = ['Any beat after a gap longer than 60 / min HR seconds becomes an x, ' ...
    'after every edit (x''s are never removed). Set slightly below the ' ...
    'slowest real heart rate expected.'];
ptx('Min heart rate (bpm)', [0.05 0.92 0.90 0.03], 'FontSize', 9, 'FontWeight', 'bold', 'Tooltip', dHR);
ptx(R.minHRRange, [0.05 0.893 0.90 0.027], 'FontSize', 8, 'ForegroundColor', blue, 'Tooltip', tipR);
h.minHR = pc('edit', sprintf('%g', R.minHR), [0.05 0.855 0.45 0.035], 'Tooltip', dHR, ...
    'Callback', @(~, ~) reviewSetMinHR(fig));
h.gap = ptx(sprintf('= gaps > %.3g s', 60 / R.minHR), [0.53 0.853 0.45 0.033], 'FontSize', 9);
ptx(dHR, [0.05 0.745 0.93 0.105], 'FontSize', 8, 'ForegroundColor', grey);
if R.viewOnly, set(h.minHR, 'Enable', 'off'); end

% --- Preferences: saved for you on this computer
ptx('Preferences', [0.05 0.70 0.90 0.035], 'FontWeight', 'bold');
ptx('Saved for you on this computer.', [0.05 0.672 0.90 0.028], 'FontSize', 8, 'ForegroundColor', blue);
spec = { ...                               % field, label, typical, description, current value
    'snapMs', 'Snap distance (ms)', 'typ. 50-150', ...
    'New markers jump to the highest peak within this distance of the click.', R.snapMs;
    'clickTolerancePx', 'Click tolerance (px)', 'typ. 5-12', ...
    'How close a click must be to a marker to remove it.', R.tolPx;
    'markerGapPct', 'Marker gap (%)', 'typ. 2-10', ...
    'Space above each peak, as % of the plot height on screen.', R.markerPct;
    'reviewWindowS', 'Window length (s)', 'e.g. 10-60', ...
    'Width of the view when a review opens (applies from the next review).', R.windowS};
for k = 1:size(spec, 1)
    y = 0.63 - (k - 1) * 0.115;
    ptx(spec{k, 2}, [0.05 y 0.90 0.03], 'FontSize', 9, 'FontWeight', 'bold', 'Tooltip', spec{k, 4});
    h.(spec{k, 1}) = pc('edit', sprintf('%g', spec{k, 5}), [0.05 y - 0.04 0.45 0.035], ...
        'Tooltip', spec{k, 4}, 'Callback', @(~, ~) reviewSetPref(fig, spec{k, 1}));
    ptx(spec{k, 3}, [0.53 y - 0.042 0.45 0.033], 'FontSize', 9);
    ptx(spec{k, 4}, [0.05 y - 0.11 0.93 0.068], 'FontSize', 8, 'ForegroundColor', grey);
end

% --- Hint, Adjust tag on/off... and Change filter... (the hint is kept to
%     two lines so both buttons fit below the preferences)
ptx('After typing a value, press Enter, then click the plot to use the keys again.', ...
    [0.05 0.118 0.90 0.055], 'FontSize', 8, 'ForegroundColor', blue);
if ~R.viewOnly                             % it changes the sheets: not in view-only
    pc('pushbutton', 'Adjust tag on/off...', [0.05 0.066 0.90 0.046], ...
        'Tooltip', ['Save, then reopen with the overview to change the tag on/off ' ...
        'times; your beats are kept'], ...
        'Callback', @(~, ~) reviewAdjustTag(fig));
end
pc('pushbutton', 'Change filter...', [0.05 0.014 0.90 0.046], ...
    'Tooltip', 'Open the filter tuning window to view the data with a different filter', ...
    'Callback', @(~, ~) reviewChangeFilter(fig));

R.hPanel = h;

% --- Extreme beats tab. Layout (top to bottom): description, Percent,
%     count, Previous/Next with a hint, Time range (From / To, Crop to
%     range, Whole deployment).
pe  = @(style, str, pos, varargin) uicontrol(tabE, 'Style', style, 'String', str, ...
    'Units', 'normalized', 'Position', pos, 'FontSize', 10, varargin{:});
pte = @(str, pos, varargin) pe('text', str, pos, 'HorizontalAlignment', 'left', varargin{:});
dExt = ['Check the slowest and fastest heart rates one at a time: the beat ' ...
    'being checked is a star. x''s and arrhythmias are left out. Edit as usual.'];
dArr = ['Previous / Next go through every arrhythmia instead (in the range, ' ...
    'if cropped). The percent / number are not used.'];
pte('Extreme beats', [0.05 0.955 0.90 0.035], 'FontWeight', 'bold');
pte(dExt, [0.05 0.875 0.93 0.075], 'FontSize', 8, 'ForegroundColor', grey);
hE.arrOnly = pe('checkbox', 'Only arrhythmias', [0.05 0.838 0.90 0.035], ...
    'Value', double(R.ext.arrOnly), 'Tooltip', dArr, 'Callback', @(~, ~) extSetArrOnly(fig));
% How many to flag: a percent of the beats, or a number of beats (menu).
% Either way it is the TOTAL, split evenly between the slow and fast ends,
% and applies to the whole deployment or the cropped range.
dPct = ['The total, split evenly: 5% = 2.5% slowest + 2.5% fastest; ' ...
    '100 = 50 slowest + 50 fastest. Uses the crop, if set.'];
hE.mode = pe('popupmenu', {'Percent of beats (total)', 'Number of beats (total)'}, ...
    [0.05 0.797 0.90 0.035], 'Value', 1 + strcmp(R.ext.mode, 'num'), 'Tooltip', dPct, ...
    'Callback', @(~, ~) extSetMode(fig));
hE.pct = pe('edit', '', [0.05 0.755 0.28 0.035], 'Tooltip', dPct, ...
    'Callback', @(~, ~) extSetPct(fig));   % the percent or the number (see mode)
hE.each = pte('', [0.36 0.753 0.62 0.033], 'FontSize', 9);          % "= 2.5% at each end"
                                           % (box kept narrow so this fits on one line)
pte(dPct, [0.05 0.675 0.93 0.075], 'FontSize', 8, 'ForegroundColor', grey);
hE.count = pte('', [0.05 0.605 0.93 0.068], 'FontSize', 9);         % "= 350 beats" etc.
dNav = ['Previous / Next (or the down / up arrow keys) go to each one in ' ...
    'time order, centred with about 3 beats on each side. All the ' ...
    'normal controls still work.'];
hE.prev = pe('pushbutton', [char(9664) ' Previous'], [0.05 0.56 0.43 0.045], ...
    'Tooltip', 'Previous extreme beat (down arrow)', 'Callback', @(~, ~) extremeStep(fig, -1));
hE.next = pe('pushbutton', ['Next ' char(9654)], [0.52 0.56 0.43 0.045], ...
    'FontWeight', 'bold', 'Tooltip', 'Next extreme beat (up arrow)', ...
    'Callback', @(~, ~) extremeStep(fig, +1));
pte(dNav, [0.05 0.455 0.93 0.095], 'FontSize', 8, 'ForegroundColor', grey);

% Time range: crop the view to one section (e.g. a dive)
% Set start / Set end: the next click on the plot sets that time (like
% choosing tag on / off); the times can also be typed. Empty = the start /
% end of the recording.
dRng = ['Click Set start, then click the plot; the same for Set end. Then ' ...
    'Crop to range: the view and the beats checked stay inside it until ' ...
    'Whole deployment.'];
pte('Time range (s)', [0.05 0.41 0.90 0.03], 'FontSize', 9, 'FontWeight', 'bold', 'Tooltip', dRng);
pte(dRng, [0.05 0.33 0.93 0.075], 'FontSize', 8, 'ForegroundColor', grey);
hE.setFrom = pe('pushbutton', 'Set start', [0.05 0.275 0.43 0.042], ...
    'Tooltip', 'Then click the plot where the range should start (Esc cancels)', ...
    'Callback', @(~, ~) extPickBound(fig, 'from'));
hE.from = pe('edit', '', [0.52 0.278 0.43 0.036], 'Tooltip', 'Start of the range (s); empty = start');
hE.setTo   = pe('pushbutton', 'Set end', [0.05 0.222 0.43 0.042], ...
    'Tooltip', 'Then click the plot where the range should end (Esc cancels)', ...
    'Callback', @(~, ~) extPickBound(fig, 'to'));
hE.to   = pe('edit', '', [0.52 0.225 0.43 0.036], 'Tooltip', 'End of the range (s); empty = end');
pe('pushbutton', 'Crop to range', [0.05 0.16 0.90 0.045], 'FontWeight', 'bold', ...
    'Tooltip', 'Limit the view and the extreme beats to this range', ...
    'Callback', @(~, ~) extCrop(fig));
pe('pushbutton', 'Whole deployment', [0.05 0.105 0.90 0.045], ...
    'Tooltip', 'Remove the crop: the whole deployment again', ...
    'Callback', @(~, ~) extWhole(fig));
R.hExt = hE;
fig.UserData = R;
extremeRecompute(fig);                     % cut-offs and count for the starting percent

% --- First pass: no Extreme beats tab (only Settings). It is added back only
%     if Check extreme beats is chosen at Save & finish session
%     (startExtremeCheck). The stage comes from the progress sheet, as for
%     the % complete line. Removing a tab (Parent = []) keeps it and its
%     controls intact, so it can be added back as it was.
%     (Python note: remove / re-insert the tab in the tab widget.)
if strcmp(progressStatus(fig.UserData).stage, 'First pass')
    tabE.Parent = [];
end
end

function hr = beatHeartRates(R)
% Heart rate of each beat (bpm) = 60 / the RR interval ending at that beat,
% the same as the hover label and the Heartbeats sheet. NaN for x's (no
% prior beat), so they are never counted as extreme.
hr = NaN(size(R.time));
if numel(R.time) < 2, return; end
hr(2:end) = 60 ./ diff(R.time);
hr(R.noPrior) = NaN;
end

function hr = extremeHeartRates(R)
% Heart rates used for the extreme beats: as beatHeartRates, but NaN for
% arrhythmias and the beat after each (arrhythmiaAffected). These are not
% the normal rhythm and are checked separately (Only arrhythmias).
hr = beatHeartRates(R);
hr(arrhythmiaAffected(R.arrh)) = NaN;
end

function [isExt, nSlow, nFast] = extremeFlags(R)
% Which beats are extreme, using the fixed cut-offs in R.ext: heart rate at
% or below lowCut (slow) or at or above highCut (fast), inside the cropped
% range if there is one. NaN heart rates (x's, arrhythmias and the beat
% after each) compare as false, so they are never flagged.
% With "Only arrhythmias" ticked (R.ext.arrOnly), the flagged beats are
% every arrhythmia in the range instead (nSlow = their number, nFast = 0).
inR = beatsInRange(R);                     % cropped range only (all beats if not cropped)
if R.ext.arrOnly
    isExt = R.arrh(:) & inR;
    nSlow = sum(isExt);  nFast = 0;
    return
end
hr     = extremeHeartRates(R);
isSlow = hr <= R.ext.lowCut  & inR;
isFast = hr >= R.ext.highCut & inR;
isExt  = isSlow | isFast;
nSlow  = sum(isSlow);
nFast  = sum(isFast);
end

function extremeRecompute(fig)
% Works out the cut-offs: the (pct/2)% slowest and (pct/2)% fastest of all
% beats with a heart rate, or in 'num' mode the num/2 slowest and num/2
% fastest (in the cropped range, if one is set). At least 1 at each end
% whenever there are beats, so a small range never ends up with none; never
% more than half the beats at each end. Run when the percent / number
% changes, when the Extreme beats tab is opened, when the range changes,
% when Only arrhythmias is ticked or unticked, and at every Previous / Next
% (so edits made since the last step count); in between, the cut-offs stay
% fixed. Then refreshes the count and the markers.
% (Sorting is used rather than prctile, which needs the Statistics Toolbox.)
R  = fig.UserData;
hr = extremeHeartRates(R);                 % no x's, no beats around arrhythmias
v  = sort(hr(~isnan(hr) & beatsInRange(R)));   % only beats in the cropped range
if strcmp(R.ext.mode, 'num')
    nEach = round(R.ext.num / 2);          % num is the total: half at each end
else
    nEach = round(numel(v) * R.ext.pct / 200);   % pct is the total: half at each end
end
if ~isempty(v), nEach = max(nEach, 1); end % at least 1 at each end
nEach = min(nEach, floor(numel(v) / 2));   % at most half the beats at each end
if nEach < 1
    R.ext.lowCut  = -Inf;                  % nothing flagged
    R.ext.highCut = Inf;
else
    R.ext.lowCut  = v(nEach);              % the nEach-th slowest
    R.ext.highCut = v(end - nEach + 1);    % the nEach-th fastest
end
fig.UserData = R;
updateExtremeText(fig);
drawReviewMarkers(fig);
end

function updateExtremeText(fig)
% Refreshes the Extreme beats tab: the percent / number box, "= x at each
% end" and the count of flagged beats with the bpm cut-offs. (Beats exactly
% on a cut-off are included, so the count can be slightly over: RR
% intervals are whole numbers of samples, so several beats can share the
% exact same heart rate as the last one in.)
R = fig.UserData;
if ~isfield(R, 'hExt'), return; end        % tab not built yet
[~, nSlow, nFast] = extremeFlags(R);
inRangeNote = '';
if ~isempty(R.crop), inRangeNote = ' (in the range)'; end
% Only arrhythmias ticked: the percent / number do not apply (greyed out)
if R.ext.arrOnly, en = 'off'; else, en = 'on'; end
set([R.hExt.mode R.hExt.pct], 'Enable', en);
if R.ext.arrOnly
    if nSlow == 0
        set(R.hExt.count, 'String', sprintf('No arrhythmias marked%s.', inRangeNote));
    else
        set(R.hExt.count, 'String', sprintf('= %d arrhythmias%s', nSlow, inRangeNote));
    end
    return
end
if strcmp(R.ext.mode, 'num')
    set(R.hExt.pct,  'String', sprintf('%g', R.ext.num));
    set(R.hExt.each, 'String', sprintf('= %g at each end', R.ext.num / 2));
else
    set(R.hExt.pct,  'String', sprintf('%g', R.ext.pct));
    set(R.hExt.each, 'String', sprintf('= %g%% at each end', R.ext.pct / 2));
end
if nSlow + nFast == 0
    set(R.hExt.count, 'String', 'No beats with a heart rate here.');
else
    set(R.hExt.count, 'String', { ...
        sprintf('= %d beats%s', nSlow + nFast, inRangeNote), ...
        sprintf('%d slow (<= %.1f bpm)', nSlow, R.ext.lowCut), ...
        sprintf('%d fast (>= %.1f bpm)', nFast, R.ext.highCut)});
end
end

function extSetPct(fig)
% The percent / number box changed in the Extreme beats tab: checks it
% (percent: above 0, up to 50; number: a whole number, 2 or more),
% remembers it on this computer, and works out new cut-offs.
R = fig.UserData;
v = str2double(R.hExt.pct.String);
if strcmp(R.ext.mode, 'num')
    if isnan(v) || v < 2 || v ~= round(v)
        warndlg('Number must be a whole number, 2 or more (the total of both ends).', ...
            'Check value', 'modal');
        updateExtremeText(fig);            % put the old value back
        return
    end
    R.ext.num = v;
    setpref('BEAT', 'extremeNum', v);      % remembered for next time
else
    if isnan(v) || v <= 0 || v > 50
        warndlg(['Percent must be a number above 0 and up to 50 (the total of ' ...
            'both ends).'], 'Check value', 'modal');
        updateExtremeText(fig);
        return
    end
    R.ext.pct = v;
    setpref('BEAT', 'extremePct', v);
end
fig.UserData = R;
extremeRecompute(fig);
end

function extSetArrOnly(fig)
% Only arrhythmias tick box: Previous / Next go through every arrhythmia
% (in the cropped range, if set) instead of the extreme beats. Ticking or
% unticking goes straight to the FIRST one of the new kind (first
% arrhythmia, or first extreme beat), so there is no need to click Next
% first. If there are none, the view stays where it is.
R = fig.UserData;
R.ext.arrOnly = logical(R.hExt.arrOnly.Value);
R.ext.cur = [];  R.ext.last = [];
fig.UserData = R;
extremeRecompute(fig);                     % count, cut-offs and markers
extremeGoFirst(fig);
end

function extremeGoFirst(fig)
% Goes to the FIRST beat in the current list (extreme beats, or every
% arrhythmia if Only arrhythmias is ticked; inside the crop if set), shown
% as a star and centred. Used when the Extreme beats tab opens and when Only
% arrhythmias is ticked or unticked. If the list is empty, the view stays
% where it is.
R  = fig.UserData;
tf = R.time(extremeFlags(R));              % the beats in the list, in time order
R.ext.last = [];
if isempty(tf)
    R.ext.cur = [];
    fig.UserData = R;
    drawReviewMarkers(fig);
    return
end
R.ext.cur = tf(1);                         % the first one
fig.UserData = R;
extremeShow(fig);                          % centre and zoom on it (star)
end

function extSetMode(fig)
% The menu above the box: Percent of beats or Number of beats. Shows that
% mode's value in the box, remembers the choice, and works out new cut-offs.
R = fig.UserData;
if R.hExt.mode.Value == 2
    R.ext.mode = 'num';
else
    R.ext.mode = 'pct';
end
fig.UserData = R;
setpref('BEAT', 'extremeMode', R.ext.mode);
extremeRecompute(fig);
end

function extTabChanged(fig)
% Runs when a panel tab is clicked (and from Save & finish session, step
% 4). Extreme beats tab open = highlighting on, with cut-offs worked out
% fresh from the current beats; Settings tab = normal colours, and the
% counter is hidden.
R = fig.UserData;
R.ext.on = (R.hTabGroup.SelectedTab == R.hTabExt);
fig.UserData = R;
if R.ext.on
    extremeRecompute(fig);                 % fresh cut-offs, count and markers
    % Go straight to a beat, so there is no need to click Next first: back
    % to the beat that was being checked if it is still in the list (e.g.
    % after a look at the Settings tab), otherwise extreme beat 1.
    R  = fig.UserData;
    tf = R.time(extremeFlags(R));
    if isempty(R.ext.cur) || ~any(tf == R.ext.cur)
        extremeGoFirst(fig);
    else
        extremeShow(fig);
    end
else
    updateExtremeText(fig);
    drawReviewMarkers(fig);
end
end

function extremeStep(fig, dir)
% Previous (dir = -1) / Next (dir = +1) extreme beat, in time order: from the
% buttons or the down / up arrow keys. Only while the Extreme beats tab is
% open.
% Each step first REFRESHES the list from the beats as they are now
% (extremeRecompute: new cut-offs with the same percent / number), so edits
% made since the last step count: a removed false beat drops out, and a
% corrected interval may no longer be extreme.
% Steps from the current extreme beat (R.ext.cur); if that beat was just
% edited (star hidden), from its time (R.ext.last); before the first step
% (or after cropping), from the edge of the view: Next = the first one from
% the left edge, Previous = the last one before the right edge. At the
% first/last one a message says so and nothing moves.
R = fig.UserData;
if ~R.ext.on
    fprintf('Open the Extreme beats tab (right-hand panel) to step through extreme beats.\n');
    return
end
extremeRecompute(fig);                     % refresh the list from the current beats
R = fig.UserData;
if isempty(R.ext.cur) && ~isempty(R.ext.last)
    R.ext.cur = R.ext.last;                % carry on from the edited beat's time
end
R.ext.last = [];
tf = R.time(extremeFlags(R));              % times of the extreme beats, in order
if R.ext.arrOnly, what = 'arrhythmias'; else, what = 'extreme beats'; end
if isempty(tf)
    fprintf('No %s here.\n', what);
    return
end
if isempty(R.ext.cur)
    xl = R.axECG.XLim;                     % no current beat yet: from the view's edge
    if dir > 0, k = find(tf >= xl(1), 1); else, k = find(tf <= xl(2), 1, 'last'); end
else
    if dir > 0, k = find(tf > R.ext.cur, 1); else, k = find(tf < R.ext.cur, 1, 'last'); end
end
if isempty(k)
    if dir > 0
        fprintf('No more %s after this one (last).\n', what);
    else
        fprintf('No more %s before this one (first).\n', what);
    end
    return
end
R.ext.cur = tf(k);
fig.UserData = R;
extremeShow(fig);
end

function extremeShow(fig)
% Centres the view on the current extreme beat (R.ext.cur), zoomed to suit
% the local heart rate, so a decision can be made without zooming:
%   half-width = 3 x the typical RR interval nearby, where "typical" is the
%   median RR of the beats within 30 s on either side (x's excluded; the
%   median is not pulled off by the extreme beat itself). So about 6 beats'
%   worth of time is shown, whatever the heart rate.
%   The window is widened if needed so the previous beat is in view too
%   (its interval is what makes this beat extreme), and kept between
%   +-0.5 s and +-30 s.
% Near the start/end of the recording (or crop) the view is shifted to
% stay inside, so the beat may then be off-centre.
R  = fig.UserData;
t0 = R.ext.cur;
k  = find(R.time == t0, 1);
if isempty(k), return; end
rr    = 60 ./ beatHeartRates(R);           % RR interval ending at each beat (NaN for x's)
near  = abs(R.time - t0) <= 30 & ~isnan(rr);
if any(near)
    typRR = median(rr(near));              % typical RR in the surrounding minute
else
    typRR = 2;                             % nothing usable nearby: assume 2 s
end
ownRR = rr(k);
if isnan(ownRR), ownRR = 0; end
half = max([3 * typRR, 1.15 * ownRR, 0.5]);   % 3 typical RRs; previous beat in view
half = min(half, 30);                      % never more than +-30 s
newLim = clampToView(R, t0 + [-half, half]);
R.axECG.XLim = newLim;                     % redraws traces (reviewRefresh listener)
drawReviewMarkers(fig);                    % counter, even if XLim unchanged
end

function txt = extremeCounterText(R)
% Counter for the bold line above the plot, while the Extreme beats tab is
% open: "Extreme beat 5 of 76" when the current beat is an extreme beat;
% otherwise the total and how to step through them. '' when the tab is
% closed.
txt = '';
if ~isfield(R, 'ext') || ~R.ext.on, return; end
tf = R.time(extremeFlags(R));
if R.ext.arrOnly                           % Only arrhythmias ticked
    one = 'Arrhythmia';  many = 'Arrhythmias';
else
    one = 'Extreme beat';  many = 'Extreme beats';
end
if isempty(tf)
    txt = [many ': none here'];
    return
end
k = [];
if ~isempty(R.ext.cur), k = find(tf == R.ext.cur, 1); end
if isempty(k)
    txt = sprintf('%s: %d  (Next or \\uparrow to step through)', many, numel(tf));
else
    txt = sprintf('%s %d of %d', one, k, numel(tf));
end
if ~isempty(getappdata(R.axECG, 'yClip'))
    txt = [txt '  (y-axis zoomed to the beats)'];
end
end

function clip = extremeYClip(R)
% While the Extreme beats tab is open: if something in view is far larger
% than the beats (e.g. a movement artefact several times the R-wave height),
% returns a y range zoomed to the beats so they can be judged without
% zooming; otherwise [] (normal auto-fit).
%   pk  = the highest marked beat (any kind) in view
%   Zoom only if the trace in view reaches beyond 4 x pk (up or down); the
%   range is then +-2 x pk, kept within the trace's own range, so the
%   R-waves fill about half the height and the noise around them shows.
% The artefact is cut off at the plot's edge while zoomed; the bold line
% above the plot says "(y-axis zoomed to the beats)". Back on the Settings
% tab, or with nothing that large in view, the normal auto-fit returns.
clip = [];
if ~isfield(R, 'ext') || ~R.ext.on, return; end
xl = R.axECG.XLim;
i1 = max(1, floor((xl(1) - R.t(1)) * R.fs) + 1);
i2 = min(numel(R.t), ceil((xl(2) - R.t(1)) * R.fs) + 1);
seg = R.ecg(i1:i2);
inView = R.time >= xl(1) & R.time <= xl(2);
if ~any(inView) || isempty(seg), return; end
idx = round((R.time(inView) - R.t(1)) * R.fs) + 1;
idx = min(max(idx, 1), numel(R.t));
pk  = max(R.ecg(idx));                     % highest marked beat in view
if ~(pk > 0), return; end
lo = min(seg, [], 'omitnan');
hi = max(seg, [], 'omitnan');
if max(abs([lo hi])) <= 4 * pk, return; end   % nothing much larger: normal fit
clip = [max(lo, -2 * pk), min(hi, 2 * pk)];
end

function [lo, hi] = viewBounds(R)
% Time limits (s) the review view must stay inside: the cropped range
% (Extreme beats tab) if one is set, otherwise the whole recording.
if isfield(R, 'crop') && ~isempty(R.crop)
    lo = R.crop(1);  hi = R.crop(2);
else
    lo = R.t(1);     hi = R.t(end);
end
end

function newLim = clampToView(R, newLim)
% Keeps a time window [start end] inside viewBounds: shifted inside with
% the same width if it fits, otherwise the whole allowed range. Used by
% every way of moving the view (drag, arrows, zoom, auto-scroll, extreme
% beats), so a crop holds everywhere.
[lo, hi] = viewBounds(R);
span = diff(newLim);
if span >= hi - lo
    newLim = [lo, hi];
    return
end
if newLim(1) < lo, newLim = [lo, lo + span]; end
if newLim(2) > hi, newLim = [hi - span, hi]; end
end

function in = beatsInRange(R)
% True for beats inside the cropped range (all beats if not cropped).
[lo, hi] = viewBounds(R);
in = R.time >= lo & R.time <= hi;
end

function extCrop(fig)
% Crop to range button: checks From / To (empty = start / end of the
% recording), limits the view to that range (same zoom, starting at From),
% and works out the extreme beats from the beats in the range only.
% Previous / Next start again from the left edge of the view.
extPickBound(fig, '');                     % stop waiting for a Set start / end click
R = fig.UserData;
a = str2double(R.hExt.from.String);
b = str2double(R.hExt.to.String);
if isnan(a), a = R.t(1);   end             % empty From: start of the recording
if isnan(b), b = R.t(end); end             % empty To: end of the recording
if a < R.t(1) || b > R.t(end) || b - a < 1
    warndlg(sprintf(['The range must be inside the recording (%.0f to %.0f s), ' ...
        'with To at least 1 s after From.'], R.t(1), R.t(end)), 'Check range', 'modal');
    return
end
R.crop    = [a b];
R.ext.cur = [];  R.ext.last = [];          % start stepping again from the view's edge
fig.UserData = R;
set(R.hExt.from, 'String', sprintf('%g', a));
set(R.hExt.to,   'String', sprintf('%g', b));
span = min(diff(R.axECG.XLim), b - a);     % keep the zoom if it fits
R.axECG.XLim = [a, a + span];
extremeRecompute(fig);                     % cut-offs from the range; redraws
fprintf('Cropped to %g - %g s. Click Whole deployment to undo.\n', a, b);
end

function extWhole(fig)
% Whole deployment button: removes the crop. The view stays where it is;
% the extreme beats are worked out from the whole deployment again.
R = fig.UserData;
if isempty(R.crop), return; end
R.crop = [];
fig.UserData = R;
set(R.hExt.from, 'String', '');
set(R.hExt.to,   'String', '');
extremeRecompute(fig);
fprintf('Crop removed: whole deployment.\n');
end

function extPickBound(fig, which)
% Set start / Set end buttons: the next click on the ECG plot sets the
% start ('from') or end ('to') of the range (extSetBound), like choosing tag
% on / off. Dragging and zooming still work while waiting, so the right
% spot can be found first. The button shows "Click the plot..." and the
% pointer is a crosshair until then. which = '' cancels (Esc).
R = fig.UserData;
R.pickMode = which;
fig.UserData = R;
set(R.hExt.setFrom, 'String', 'Set start', 'FontWeight', 'normal');
set(R.hExt.setTo,   'String', 'Set end',   'FontWeight', 'normal');
switch which
    case 'from'
        set(R.hExt.setFrom, 'String', 'Click the plot...', 'FontWeight', 'bold');
    case 'to'
        set(R.hExt.setTo,   'String', 'Click the plot...', 'FontWeight', 'bold');
end
if isempty(which)
    fig.Pointer = 'arrow';
else
    fig.Pointer = 'crosshair';
    fprintf('Click the plot where the range should %s (Esc cancels).\n', ...
        strrep(strrep(which, 'from', 'start'), 'to', 'end'));
end
end

function extSetBound(fig)
% The click after Set start / Set end: puts the time under the pointer in
% the From or To box (then Crop to range applies it). Clicks outside the
% visible time range are ignored.
R  = fig.UserData;
cp = R.axECG.CurrentPoint;
x  = cp(1, 1);                             % time under the pointer
if x < R.axECG.XLim(1) || x > R.axECG.XLim(2), return; end
if strcmp(R.pickMode, 'from')
    set(R.hExt.from, 'String', sprintf('%.1f', x));
else
    set(R.hExt.to,   'String', sprintf('%.1f', x));
end
extPickBound(fig, '');                     % back to normal clicks
end

function reviewSetMinHR(fig)
% Min heart rate changed in the panel: beats after gaps longer than the new
% threshold become x's (none are removed; Z undoes it), and the new value
% is recorded in the settings sheets.
R = fig.UserData;
v = str2double(R.hPanel.minHR.String);
if isnan(v) || v <= 0
    warndlg('Min heart rate must be a number above 0 (bpm).', 'Check value', 'modal');
    set(R.hPanel.minHR, 'String', sprintf('%g', R.minHR));
    return
end
if v == R.minHR, return; end
[np, nNew] = enforceMinHR(R.time, R.noPrior, v);
if nNew > 0                                % one undo step for the new x's
    R.undo{end + 1} = {R.time, R.cert, R.noPrior, R.comment, R.arrh};
    if numel(R.undo) > 200, R.undo(1) = []; end
    R.noPrior = np;
end
R.minHR = v;
set(R.hPanel.gap, 'String', sprintf('= gaps > %.3g s', 60 / v));
fig.UserData = R;
if nNew > 0, afterEdit(fig); end
fprintf('Min heart rate now %g bpm (gaps over %.3g s are x''s): %d new x''s.\n', v, 60 / v, nNew);
if updateRecordedSettings(R, {'settings.minHR'}, {v})
    fprintf('Recorded in the settings sheets.\n');
end
end


function reviewSetPref(fig, field)
% A preference changed in the panel: use it now (snap distance, click
% tolerance, marker gap) or from the next review (window length), and
% save it for this user with MATLAB's preferences (setpref).
R  = fig.UserData;
hE = R.hPanel.(field);
cur = struct('snapMs', R.snapMs, 'clickTolerancePx', R.tolPx, 'reviewWindowS', R.windowS, ...
    'markerGapPct', R.markerPct);
v  = str2double(hE.String);
if isnan(v) || v <= 0
    warndlg('Please enter a number above 0.', 'Check value', 'modal');
    set(hE, 'String', sprintf('%g', cur.(field)));
    return
end
switch field
    case 'snapMs'
        R.snapMs = v;
        R.snapN  = round(v / 1000 * R.fs); % snap distance in samples
    case 'clickTolerancePx'
        R.tolPx = v;
    case 'reviewWindowS'
        R.windowS = v;
    case 'markerGapPct'
        R.markerPct = v;
end
fig.UserData = R;
if strcmp(field, 'markerGapPct'), drawReviewMarkers(fig); end   % move the markers now
setpref('BEAT', field, v);
fprintf('Preference saved: %s = %g\n', field, v);
end


function off = markerOffset(R)
% The gap between each peak and its marker: R.markerPct % of the height of
% the filtered ECG currently on screen (its highest minus lowest value), so
% it looks the same at any zoom. If the y-axis is zoomed to the beats
% (yClip, Extreme beats tab), that zoomed height is used instead.
xl = R.axECG.XLim;
i1 = max(1, floor((xl(1) - R.t(1)) * R.fs) + 1);
i2 = min(numel(R.t), ceil((xl(2) - R.t(1)) * R.fs) + 1);
seg = R.ecg(i1:i2);
rng = max(seg, [], 'omitnan') - min(seg, [], 'omitnan');
clip = getappdata(R.axECG, 'yClip');       % y zoomed to the beats (Extreme beats tab)
if ~isempty(clip), rng = diff(clip); end   % then the gap follows the zoomed height
if isempty(rng) || ~isfinite(rng) || rng <= 0, rng = 1; end
off = R.markerPct / 100 * rng;
end

function reviewAdjustTag(fig)
% Adjust tag on/off... button (Settings tab; not in view-only): saves, then
% closes the review and runs the script again on this deployment, showing
% the overview window to change the tag on/off times (see the OVERVIEW and
% REVIEW sections). The note for the next run is left on the MATLAB root
% object (groot), because the script starts with "clear".
% (Python note: in an app this is simply: save, show the tag window, then
% reload the deployment with the new times.)
R = fig.UserData;
if R.viewOnly, return; end
choice = questdlg(sprintf(['Adjust the tag on/off times?\n\nYour work is saved, ' ...
    'then the review closes and the overview of the whole recording opens with ' ...
    'the current times. After Continue, the review reopens on this deployment.\n\n' ...
    'Every beat inside the new times is kept exactly as it is (colours, x''s, ' ...
    'comments). Added parts get automatic detections. If any beats would fall ' ...
    'outside, you are told how many first, and a backup is saved.']), ...
    'Adjust tag on/off', 'Continue', 'Cancel', 'Continue');
if ~strcmp(choice, 'Continue'), return; end
if ~saveReview(fig), return; end           % save failed: stay in the review
depDir = fileparts(fileparts(fileparts(R.settingsFile)));   % <dep>\Data\Processed -> <dep>
setappdata(groot, 'BEATreopen', struct('reason', 'adjustTag', 'depDir', depDir));
delete(fig);                               % ends the review; the script re-runs itself
end

function [tagOn, tagOff, changed, added] = confirmTagAdjust(tagOn, tagOff, ...
    oldOn, oldOff, beatsSheet, depName)
% After the overview window in Adjust tag on/off: works out what changes.
%   - No change: nothing happens.
%   - Beats outside the new times: a popup gives the count and asks to go
%     ahead or keep the current times.
%   - Going ahead: a dated backup of the Heartbeats sheet is saved next to
%     it (<deployment>_Heartbeats_backup_<date>_<time>.csv) before anything
%     else changes.
% added = the parts of the new tag-on period that were outside the old one,
% one row per part [from to] (s): they get automatic detections.
changed = false;
added   = zeros(0, 2);
if tagOn == oldOn && tagOff == oldOff
    fprintf('Tag on/off unchanged (%.3f - %.3f s).\n', tagOn, tagOff);
    return
end
saved = readtable(beatsSheet);
nOut  = sum(saved.Time < tagOn | saved.Time > tagOff);
if nOut > 0
    choice = questdlg(sprintf(['The new tag on/off times (%.1f - %.1f s) leave %d ' ...
        'saved beat(s) outside the tag-on period. They will be removed (a backup of ' ...
        'the Heartbeats sheet is saved first).'], tagOn, tagOff, nOut), ...
        'Beats outside the new times', 'Remove them and continue', ...
        'Keep current times', 'Keep current times');
    if ~strcmp(choice, 'Remove them and continue')
        tagOn = oldOn;  tagOff = oldOff;
        fprintf('Kept the current tag on/off times (%.3f - %.3f s).\n', tagOn, tagOff);
        return
    end
end
stamp  = char(datetime('now', 'Format', 'yyyy-MM-dd_HHmm'));
backup = fullfile(fileparts(beatsSheet), sprintf('%s_Heartbeats_backup_%s.csv', depName, stamp));
copyfile(beatsSheet, backup);
fprintf('Backup of the beats saved: %s\n', backup);
if tagOn  < oldOn,  added(end + 1, :) = [tagOn, oldOn];   end
if tagOff > oldOff, added(end + 1, :) = [oldOff, tagOff]; end
changed = true;
fprintf('Tag on/off changed from %.3f - %.3f s to %.3f - %.3f s (%d beat(s) outside removed).\n', ...
    oldOn, oldOff, tagOn, tagOff, nOut);
end

function newT = detectAddedParts(t, x, fs, settings, added, oldTimes)
% Automatic detection (detectShapeRhythm, with this deployment's recorded
% detection settings) on ONLY the parts added by Adjust tag on/off. Each
% part is run with a margin of 120 s on either side (so the templates,
% rhythm and noise window have beats and data on either side), and only
% beats inside the part are kept. A new beat within 0.2 s of an
% existing one is dropped as a duplicate. Existing beats are never changed.
newT = zeros(0, 1);
m = max(120, 2 * settings.noiseWindowS);   % margin (s)
for a = 1:size(added, 1)
    in = t >= added(a, 1) - m & t <= added(a, 2) + m;
    if nnz(in) < 2 * fs, continue; end     % too short to judge
    b  = detectShapeRhythm(t(in), x(in), fs, settings);
    bt = b.Time(:);
    newT = [newT; bt(bt >= added(a, 1) & bt <= added(a, 2))];   %#ok<AGROW>
end
oldTimes = unique(oldTimes(:));            % sorted, no repeats (needed by interp1)
if numel(oldTimes) > 1 && ~isempty(newT)   % nearest existing beat to each new one
    near = interp1(oldTimes, oldTimes, newT, 'nearest', 'extrap');
    newT = newT(abs(newT - near) > 0.2);
elseif numel(oldTimes) == 1
    newT = newT(abs(newT - oldTimes) > 0.2);
end
newT = sort(newT);
end

function keepTags(overviewFig)
% Keep current times button (Adjust tag on/off only): closes the overview
% without changing anything.
S = overviewFig.UserData;
S.accepted = false;
overviewFig.UserData = S;
uiresume(overviewFig);
end

function reviewCheckpointPopup(fig)
% When a saved review opens: if the progress sheet shows a first pass or a
% review of this deployment that is not complete, a popup says who reached
% where, and offers to go there (60 s on each side of the checkpoint).
% Complete stages are ignored; with nothing incomplete (or no row in the
% progress sheet yet) there is no popup. Just after Adjust tag on/off, it
% also offers "Go to added section" (R.added).
R = fig.UserData;
hasAdded = isfield(R, 'added') && ~isempty(R.added);
prog = {};  hdr = {};  r = [];
if isfile(R.progressFile)
    prog = readcell(R.progressFile, 'Delimiter', ',', 'DatetimeType', 'text');
    prog = cellfun(@settingToText, prog, 'UniformOutput', false);
    hdr  = prog(1, :);
    dCol = find(strcmp(hdr, 'Deployment'), 1);
    if ~isempty(dCol) && size(prog, 1) > 1
        r = find(strcmp(prog(2:end, dCol), R.deployment), 1) + 1;   % this deployment's row
    end
end
if isempty(r) && ~hasAdded, return; end    % nothing to offer

% --- Each stage: label, then its columns (name, date, checkpoint, complete)
stages = {'First pass', 'ProcessedBy', 'ProcessedDate', 'CheckpointTime', 'FirstPassComplete';
    'Review', 'ReviewedBy', 'ReviewDate', 'ReviewCheckpointTime', 'ReviewComplete'};
lines = {};  buttons = {};  times = [];
for s = 1:size(stages, 1) * ~isempty(r)    % (no progress row: skip the stages)
    v = repmat({''}, 1, 4);
    for j = 1:4
        c = find(strcmp(hdr, stages{s, j + 1}), 1);
        if ~isempty(c), v{j} = prog{r, c}; end
    end
    cp = str2double(v{3});
    if strcmpi(v{4}, 'Yes') || isnan(cp), continue; end   % complete, or no checkpoint
    note = '';                                           % checkpoint outside the tag-on period?
    if cp < R.t(1)
        note = sprintf(' This is before tag on (%.0f s), so Go shows the start', R.t(1));
    elseif cp > R.t(end)
        note = sprintf(' This is after tag off (%.0f s), so Go shows the end', R.t(end));
    end
    cpRaw = cp;                                          % as recorded, for the message
    cp = min(max(cp, R.t(1)), R.t(end));                 % inside the tag-on period
    who = v{1};
    if isempty(who), who = 'Someone'; end
    when = '';
    if ~isempty(v{2}), when = [' on ' v{2}]; end
    lines{end + 1}   = sprintf('%s (not complete): %s%s reached %.0f s.%s', ...
        stages{s, 1}, who, when, cpRaw, note);             %#ok<AGROW>
    buttons{end + 1} = sprintf('Go to %s checkpoint', lower(stages{s, 1}));   %#ok<AGROW>
    times(end + 1)   = cp;                                 %#ok<AGROW>
end
% --- Just reopened after Adjust tag on/off: offer the added section too.
%     A popup holds at most 3 buttons, so with two unfinished checkpoints
%     only the later stage's (review) is offered as a button; both are
%     still listed in the message.
if isfield(R, 'added') && ~isempty(R.added)
    addTxt = sprintf('%.0f - %.0f s', R.added(1, 1), R.added(1, 2));
    if size(R.added, 1) > 1
        addTxt = sprintf('%s and %.0f - %.0f s', addTxt, R.added(2, 1), R.added(2, 2));
    end
    lines{end + 1} = sprintf(['Tag on/off just adjusted: added %s (automatic ' ...
        'detections, not yet checked).'], addTxt);
    if numel(buttons) > 1
        buttons(1) = [];  times(1) = [];   % keep the review checkpoint
    end
    buttons{end + 1} = 'Go to added section';
    times(end + 1)   = R.added(1, 1);      % the start of the first added part
end
if isempty(times), return; end

% --- Ask, then go there
msg = sprintf(['Where this deployment was left off:\n\n%s\n\n' ...
    'Go there, or start at the beginning?'], strjoin(lines, '\n'));
defaultBtn = buttons{1};
if hasAdded, defaultBtn = 'Go to added section'; end
if numel(times) == 1
    choice = questdlg(msg, 'Where you left off', buttons{1}, 'Start at beginning', defaultBtn);
else
    choice = questdlg(msg, 'Where you left off', buttons{1}, buttons{2}, ...
        'Start at beginning', defaultBtn);
end
k = find(strcmp(buttons, choice), 1);
if isempty(k), return; end                 % Start at beginning, or closed
lo = R.t(1);  hi = R.t(end);
if strcmp(buttons{k}, 'Go to added section')
    newLim = times(k) + [-0.2 0.8] * R.windowS;   % one window, starting just before it
else
    newLim = times(k) + [-60 60];          % 60 s on each side of the checkpoint
end
if newLim(1) < lo, newLim = [lo, min(hi, lo + 120)]; end   % stay inside the recording
if newLim(2) > hi, newLim = [max(lo, hi - 120), hi]; end
R.axECG.XLim = newLim;
fprintf('%s: moved to %.0f s.\n', buttons{k}, times(k));
end


function reviewHover(fig)
% Hover label: called by reviewMouseMove whenever the pointer moves with no
% button pressed. If the pointer is over a marker (within the click
% tolerance, as for removing), a label beside it shows that beat's
% instantaneous heart rate and RR interval (time since the previous beat),
% or "no prior beat" for an x, "arrhythmia" for an arrhythmia, plus its
% comment if it has one. Otherwise
% the label is hidden. Only one label exists; it is moved, not recreated.
R  = fig.UserData;
ax = R.axECG;
cp = ax.CurrentPoint;
xc = cp(1, 1);  yc = cp(1, 2);                          % pointer position in data units
inside = xc >= ax.XLim(1) && xc <= ax.XLim(2) && yc >= ax.YLim(1) && yc <= ax.YLim(2);

% --- Nearest marker, if close enough
k = [];
if inside && ~isempty(R.time)
    pos = getpixelposition(ax);
    tol = R.tolPx * diff(ax.XLim) / pos(3);             % click tolerance in seconds
    [dist, kk] = min(abs(R.time - xc));
    if dist <= tol, k = kk; end
end
if isempty(k)                                           % not over a marker: hide
    if strcmp(R.hHover.Visible, 'on'), set(R.hHover, 'Visible', 'off'); end
    return
end

% --- Text: heart rate and RR interval (none for an x), then any comment
if R.noPrior(k) || k == 1
    lines = {'no prior beat'};
else
    rr    = R.time(k) - R.time(k - 1);                  % RR interval (s)
    lines = {sprintf('%.1f bpm (RR %.2f s)', 60 / rr, rr)};
end
if R.arrh(k)
    lines{end + 1} = 'arrhythmia';
end
if ~isempty(R.comment{k})
    lines{end + 1} = ['Comment: ' R.comment{k}];
end

% --- Position: beside the marker (same height), a few pixels to the right,
%     or to the left when the marker is in the right 30% of the plot
idx = round((R.time(k) - R.t(1)) * R.fs) + 1;
idx = min(max(idx, 1), numel(R.t));
y   = R.ecg(idx) + markerOffset(R);                     % marker height
pos = getpixelposition(ax);
dx  = 10 * diff(ax.XLim) / pos(3);                      % 10 pixels, in seconds
if R.time(k) > ax.XLim(1) + 0.7 * diff(ax.XLim)
    xLabel = R.time(k) - dx;  ha = 'right';
else
    xLabel = R.time(k) + dx;  ha = 'left';
end
set(R.hHover, 'Position', [xLabel, y, 0], 'String', lines, ...
    'HorizontalAlignment', ha, 'Visible', 'on');
end
