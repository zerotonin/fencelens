# Getting started

fencelens shows what the animals in a virtual fence did: where they were,
which fence was active, when their collars cued them and when they broke
out, together with the weather and geomagnetic activity. This page opens
by itself the first time you start fencelens; you find it again through
the help's start page (*Help → Help contents*).

## Try the demo {#demo}

**[Open the demo project](fencelens:open-demo)** (also *Help → Open demo
project*). It is a made-up site with ten animals over two weeks, so
nothing in it is real and you can try everything without your own data:

- The herd grazes in *Paddock A*, which is widened on day 6, and moves to
  *Paddock B* on day 10. Paddock B has a pond as
  [exclusion zone](help://glossary#exclusion-zone).
- The collars give [sound cues](help://glossary#sound-cue) at the fence
  and sometimes a [pulse](help://glossary#pulse). Four animals break out;
  each breakout is an [escape episode](help://glossary#escape-episode).
- Days 7 to 9 are hot (the [THI](help://glossary#thi) rises above 80), and
  on day 12 a geomagnetic storm drives [Hp30](help://glossary#hp30) up to
  6.67.
- One night every collar falls silent for two and a half hours, and one collar
  drops out for half a day: the timeline shades these gaps grey.

![The demo on 12 June: D09 has broken out of Paddock B](images/overview.png)

Press **Space** to play, or click the timeline to jump. The demo is built
in your data folder the first time (a few seconds) and opened from there
afterwards.

## Your own data {#own-data}

1. *Import data…* in the empty window, or *File → Import data…*, starts
   the [import wizard](import.md): choose a project file, name the site,
   give its time zone, add the export files of the collars and choose
   weather and space weather.
2. fencelens checks the files, says what it found and derives the
   measures.
3. The [dashboard](dashboard.md) opens on the new site.

Nothing is sent to the internet unless you choose an online weather
source in the wizard; the wizard says what it sends. To add weather to a
site later, start the wizard again and choose *A site already in this
project*.

## Finding help {#help}

- Hold the mouse over a control for a short tooltip.
- **Shift+F1**, then click a control, explains it and links into this help.
- **F1** opens this panel; the search field at the top finds every
  section that contains your words.
- The [glossary](help://glossary) explains the terms fencelens uses.
