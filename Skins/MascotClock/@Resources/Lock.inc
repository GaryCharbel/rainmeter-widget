; Shared lock behaviour for every MascotClock skin.
; Included at the end of each skin's [Rainmeter] section: the Context* keys add right-click menu
; entries, and [mLock] applies Settings.inc -> Locked (1 = can't be dragged) on every load.
ContextTitle=Lock widgets
ContextAction=[!WriteKeyValue Variables Locked 1 "#@#Settings.inc"][!Refresh "MascotClock"][!Refresh "MascotClock\NowPlaying"][!Refresh "MascotClock\Visualizer"]
ContextTitle2=Unlock widgets (to move them)
ContextAction2=[!WriteKeyValue Variables Locked 0 "#@#Settings.inc"][!Refresh "MascotClock"][!Refresh "MascotClock\NowPlaying"][!Refresh "MascotClock\Visualizer"]

[mLock]
Measure=Calc
Formula=#Locked#
IfCondition=mLock=1
IfTrueAction=[!Draggable 0]
IfFalseAction=[!Draggable 1]
