# BEAT changelog

## Version 5.0 (from 4.2)

Version 5.0 is a large update. The biggest change is a **new automatic R-wave detector**, which needs far fewer corrections than the old one. Reviewing is also faster, with new controls, a way to **mark arrhythmias**, and a final **extreme beats check**. The files BEAT writes have a few new columns, and heart rate statistics are now **time-weighted**.

**Contents**
1. [Automatic R-wave detection](#1-automatic-r-wave-detection)
2. [Detection tuning window](#2-detection-tuning-window)
3. [Review window](#3-review-window)
4. [Arrhythmias](#4-arrhythmias)
5. [Extreme beats check](#5-extreme-beats-check)
6. [New deployment and setup](#6-new-deployment-and-setup)
7. [Output files](#7-output-files)
8. [Upgrading from 4.2](#8-upgrading-from-42)
9. [For developers](#9-for-developers)

---

### 1. Automatic R-wave detection

**A new detector, the *shape and rhythm detector*, replaces the old one.**

The old detector kept every peak that stood out enough from the background. Noise that stood out was marked as beats, and real beats in noisy stretches were missed. The new detector also uses what makes a beat a beat: it **looks like the other beats**, and it **comes at a steady rhythm**.

How it works, in short:
1. Every peak that stands out a little is a candidate.
2. It picks the series of candidates that best keeps a steady rhythm, within the minimum and maximum heart rate.
3. It learns this deployment's **beat shape** from the clearest of those beats. The shape is learned locally, so it follows slow changes.
4. It picks again, now mainly by how well each peak matches that shape. A local heart-rate estimate keeps it from settling on half the real heart rate.
5. It repeats step 4 with the shape learned from its most confident beats. Then it drops the beats it is unsure of (**Strictness**) and oversized peaks, such as surfacing artefacts.

**Results.** It was tested against about 10,000 hand-reviewed beats from one pilot whale and four loggerhead turtles:

| | Old detector | New detector |
|---|---|---|
| Corrections needed (missed + false beats) | 10,566 | **4,455 (58% fewer)** |
| Precision (detections that were real beats) | 49% | **75%** |

The new detector was better on every deployment tested. Each run takes a few seconds.

**Also:**
- **Red beats only.** The detector places only red (certain) beats, never green ones.
- **Where it runs.** It is used for new deployments, and for parts added with *Adjust tag on/off*. Existing reviews are never changed.
- **No old detector option.** The old detector is no longer available; earlier versions of BEAT are in the release history.

### 2. Detection tuning window

The settings are now in **two tabs**:

| Tab | Settings |
|---|---|
| **Main** | Min heart rate, Max heart rate (usually the only values to check) |
| **Advanced** | *Choosing beats*: Strictness, Shape cut-off. *Peak measurements*: stands-out, steepness, width, noise window, oversized peaks. Hover over a name to see what it does. |

**Two new settings:**
- **Strictness** (default 1): drops beats the detector is unsure of. 0 keeps all beats; higher means fewer false beats but more missed ones.
- **Shape cut-off** (default 0.85): how closely a peak must match the typical beat shape (1 = identical). Lower it if beat shape varies; raise it for fewer false beats but more missed ones.

**Min heart rate is now set here too.** It ends the detector's rhythm at long gaps, and still sets the review's x's (beats with no known beat before them). It can still be changed in the review panel.

**Smarter starting values for Min and Max heart rate.** They come from the heart rates **already reviewed** in other deployments of the same species, with a generous margin. If none can be found, BEAT uses the widest range used for that species. Where every starting value came from is printed in the Command Window.

### 3. Review window

- **Hover label.** Rest the pointer on a marker to see its heart rate and RR interval (e.g. "72.4 bpm (RR 0.83 s)"), "no prior beat" for an x, "arrhythmia", and any comment.
- **Change a marker without removing it:**

  | Action | Result |
  |---|---|
  | Shift + click on a marker | red (certain) ↔ green (possible) |
  | Ctrl + click (or right-click) on a marker | circle ↔ x |
  | A + click on a marker | arrhythmia on / off (see section 4) |

  Changed beats keep their comments, and **Z** undoes each change.
- **Ctrl + S** (Cmd + S on a Mac) saves (the same as *Save & keep working*).
- **Auto-scroll while selecting.** Shift + drag past the edge of the plot to keep scrolling, faster the further past the edge you go. Spans longer than the window can now be selected and deleted.
- **% complete.** A line above the plot shows the stage and how far through it you are, e.g. "First pass complete | Review: 35%".
- **Adjust tag on/off...** (Settings tab). Change the tag on/off times without losing any work:
  - Every beat inside the new times is kept exactly as it was.
  - Added parts get automatic detections.
  - A dated backup of the beats is saved first.
- **Comment box.** After it closes, the keyboard shortcuts work straight away, without clicking the plot.
- **Panel tabs.** The panel on the right has two tabs: *Settings* and *Extreme beats*.

### 4. Arrhythmias

- **Marking.** Hold **A** and click to mark a beat as an arrhythmia: an **orange circle**, or an orange x if there is no known beat before it.
  - A + click on empty space adds one.
  - A + click on a marker turns arrhythmia on or off.
  - Z undoes it.
- **Always certain.** Arrhythmias are always certain beats, and the automatic detection never marks one.
- **Heart rate.** An arrhythmic beat keeps its RR interval and heart rate in the Heartbeats file, so nothing is lost. The **two RR intervals around it** (the early beat, and the pause after it) are **left out of** three places:
  - the heart rate mean, median, SD, min and max
  - the starting values for Min and Max heart rate
  - the extreme beats check

  One early beat would otherwise set the maximum and minimum heart rate.

### 5. Extreme beats check

A final check of the slowest and fastest heart rates, one beat at a time, on the **Extreme beats** tab.

- **Stepping.** Use **Previous / Next**, or the **down / up arrow keys**, to move through them in time order. Each beat is centred and zoomed to about 3 beats on each side, and a counter shows e.g. "Extreme beat 5 of 76".
- **Star.** The beat being checked is drawn as a **star** in its own colour (red, green or orange). Every other beat looks as usual.
- **Opening the tab** goes straight to the first extreme beat.
- **How many.** Choose a **percent** or a **number** of beats in total, split evenly between the slowest and the fastest.
- **What's left out.** x's, arrhythmias and the beat after each arrhythmia are not included.
- **Editing.** Edit as usual. Editing the beat being checked hides the star until the next step. Each Previous / Next first **refreshes the list from your edits**, then carries on from where you were.
- **Only arrhythmias** (tick box). Steps through every arrhythmia instead ("Arrhythmia 3 of 12").
- **Time range.** *Set start / Set end* (click the plot, or type the times), then *Crop to range*. This limits the view and the check to one section, e.g. a dive.
- **Large artefacts.** If an artefact in view would squash the beats, the y-axis zooms to the beats.
- **Save & finish session** now offers this check before recording your progress (once per session).

### 6. New deployment and setup

- **One window at a time.** Only one window is open at a time; the overview window now closes after *Continue*.
- **Browse.** After *Browse...*, the setup window comes back to the front.

### 7. Output files

| File | What's new |
|---|---|
| `<deployment>_Heartbeats.csv` | New column **Arrhythmia** (1 = arrhythmia, 0 = not), after NoPriorBeat |
| `<deployment>_Settings.csv` and `HeartRate_Reference_Settings.csv` | New columns **settings.strictness** and **settings.shapeCutoff** |
| `HeartRate_Deployment_Information.csv` | New columns **NumArrhythmias**, **MinHeartRate_bpm**, **MaxHeartRate_bpm**. Heart rate mean, median and SD are now **time-weighted** (below). |
| `HeartRate_Progress.csv` | New columns **PercentageComplete** and **ReviewPercentageComplete** |

**Fix: time-weighted heart rate.** Each beat's heart rate is now weighted by the length of its RR interval, because the heart spent that long at that rate. The mean is then exactly 60 / mean RR interval.

Earlier versions averaged per beat, which over-weights fast heart rates, because fast stretches contain more beats. For example, one minute at 60 bpm followed by one minute at 20 bpm is **40 bpm** over time, but 50 bpm per beat.

**Files open in Excel.** If a file BEAT needs to write is open in Excel, a popup now names it and offers *Retry* or *Skip*.

### 8. Upgrading from 4.2

Existing deployments open as before. **Your reviewed beats are never changed.**

- **Heartbeats files** without the Arrhythmia column load with no arrhythmias, and get the column at the next save.
- **Settings sheets** without the new columns use the default values, and the columns are added quietly the next time the deployment is opened.
- **Deployment information** values (time-weighted heart rate, NumArrhythmias) are updated the next time each deployment is saved.

### 9. For developers

The script's header comments list every new and rewritten function, and the new review-window state fields, under *CODE (for the Python version)*. In brief:

- **Detection:**
  - The detector: `detectShapeRhythm`, `shapeRhythmPass`, `slopeShapes`, `beatTemplates`, `rhythmChain`, `localBeatInterval`, `beatConfidence`, `offRhythm`.
  - Fixed values: `shapeRhythmConstants` (deliberately not settings: they were tuned against reviewed data).
  - Starting values: `speciesHRBounds`.
  - `detectBeats` (the old detector) is now only used to find and measure every peak.
- **Arrhythmias:** `reviewKeyRelease`, `arrhythmiaAffected`, `extremeHeartRates`.
- **Extreme beats:** `extremeFlags`, `extremeRecompute`, `extremeStep`, `extremeShow`, `extremeGoFirst`, `extSetArrOnly`, the crop functions, and others.
- **Sheets:** `timeWeightedHR`, `writeWithRetry`.
