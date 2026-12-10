; Shared measures behind every MascotClock skin's right-click menu and lock.
; The [Rainmeter] keys (Group + ContextTitle/Action) can't come from an include, so they live in
; each skin directly (tools/menu_keys.py). These measures apply Settings.inc -> Locked and set
; the menu titles, which Rainmeter reads when the menu opens.

[mMenuLock]
Measure=Calc
Formula=#Locked#
IfCondition=mMenuLock=1
IfTrueAction=[!Draggable 0][!SetVariable MenuLockTitle "Unlock widgets (to move them)"][!SetVariable MenuLockNext 0]
IfFalseAction=[!Draggable 1][!SetVariable MenuLockTitle "Lock widgets in place"][!SetVariable MenuLockNext 1]

[mMenuClock]
Measure=Calc
Formula=#Clock24#
IfCondition=mMenuClock=1
IfTrueAction=[!SetVariable MenuClockTitle "Switch clock to 12-hour"][!SetVariable MenuClockNext 0]
IfFalseAction=[!SetVariable MenuClockTitle "Switch clock to 24-hour"][!SetVariable MenuClockNext 1]
