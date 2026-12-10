; Facts about this package edition. tools/build_rmskin.py writes it for each package, and the
; installer replaces it on every install (unlike Settings.inc, whose values are kept), so
; switching between the full, Lite and Standalone packages always gets the right values.
; Don't edit: change settings in Settings.inc or the settings panel instead.
[Variables]
Edition=full
; 1 = this package has the now-playing card
HasNowPlaying=1
; interpreter for the now-playing bridge: the user's own Python (Settings.inc -> PythonW)
PythonRun=#PythonW#
