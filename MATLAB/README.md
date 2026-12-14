# BEAT for MATLAB (version 5.0)

This folder holds the MATLAB version of BEAT: `BEAT.m`, its step-by-step
protocol (`BEAT_Protocol.pdf`) and its `CHANGELOG.md`.

**Version 5.0 is the final MATLAB version.** BEAT continues as a stand-alone app
(version 6 onward, in the [`Python`](../Python) folder), which needs no MATLAB
licence and gives the same results. MATLAB 5.0 stays here for anyone who prefers
it: it reads and writes the same files as the app, so deployments can move
between the two.

## Requirements

MATLAB with the Signal Processing Toolbox (tested in R2026a, Update 5).

## Usage

Put `BEAT.m` and `BEAT_Protocol.pdf` in your project folder (the folder that
holds all your ECG tag deployments, laid out as in the main
[README](../README.md)), then click Run in MATLAB. **The protocol takes you
through the script step by step.** The data file of each deployment may be in
its `Raw` or `Processed` folder, as `.txt` or `.csv`, named as you like.

Note: the protocol was written for version 4.2; what changed in 5.0 is in
`CHANGELOG.md`.
