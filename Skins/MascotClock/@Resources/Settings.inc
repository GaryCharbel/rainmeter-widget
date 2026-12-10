; Shared settings for the MascotClock suite.
[Variables]
; Python used by the now-playing bridge. "pythonw.exe" works when Python is on PATH;
; otherwise put the full path, e.g. C:\Users\you\AppData\Local\Programs\Python\Python312\pythonw.exe
PythonW=pythonw.exe

; 1 = on next load the clock positions itself and loads NowPlaying + Visualizer (set back to 0 automatically)
FirstRun=1

; 1 = the widgets can't be dragged (no accidental moves). Right-click a widget to unlock them.
Locked=1

; 1 = 24-hour clock (21:41:07), 0 = 12-hour (9:41:07 PM). Also in the right-click menu.
Clock24=1

; widgets to show (the settings panel switches these on and off)
ShowNowPlaying=1
ShowVisualizer=1

; 1 = colour the visualizer with the album art of what's playing, 0 = always violet
CoverTint=1
