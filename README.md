<div align="center">

# Mascot Clock

A pixel-type Rainmeter clock for my desktop: 24-hour time with red seconds, the date, what's playing on Spotify, and an audio visualizer, all stacked under the mascot wallpaper.

<img src="docs/img/live.gif" width="100%" alt="Mascot Clock running: pixel clock, Spotify now playing and a live visualizer">

</div>

## What it shows

| Part | Details |
| --- | --- |
| Clock | 24-hour `HH:MM` in the Silkscreen pixel font, with the seconds in the mascot's eye red |
| Date | Full weekday and date, spaced out in the same pixel lettering |
| Now playing | The current Spotify track, artist and album art, read through a small Python bridge |
| Visualizer | Bars driven by Rainmeter's AudioLevel plugin, reacting to whatever is playing |

On first load the clock centres itself and stacks the now-playing card and the visualizer underneath it.

<div align="center">
<img src="docs/img/closeup.png" width="100%" alt="Close-up of the clock, date, Spotify card and visualizer">
</div>

<details>
<summary><b>The full vertical monitor</b></summary>
<br>
<div align="center">
<img src="docs/img/vertical-monitor-small.png" width="420" alt="The widget on a vertical monitor under the crowned mascot wallpaper">
</div>
</details>

## Built with

Rainmeter skins (INI), the AudioLevel, WebParser and RunCommand plugins, Python for the Spotify bridge, and the [Silkscreen](https://fonts.google.com/specimen/Silkscreen) font (SIL Open Font License).
