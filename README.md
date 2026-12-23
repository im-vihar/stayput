<p align="center"><img src="wordmark.png" width="420" alt="stayput"></p>


<p align="center"><img src="screenshot.png" alt="stayput"></p>

<p align="center">focus timer that actually blocks your distracting apps. pick a time, pick what to block, stay put.</p>

## features

- apple-style time picker, scroll drag or flick it, plus stopwatch mode
- block presets: search everything installed (fuzzy, with icons), apply as many as you want at once
- blocked apps get killed while the timer runs, with a full-screen "nice try" takeover
- stats tab: sessions, focus minutes, streak, last 7 days graph
- discord rich presence, minimises to tray, keyboard shortcuts (space, 1-4)
- strict mode, encouragement messages, sound when done
- light / dark / system theme
- presets + settings saved to `%APPDATA%\stayput\presets.jsonc`
- animations everywhere, because they matter

## run

```
pip install -r requirements.txt
python main.py
```

windows only for now (app blocking uses taskkill). python 3.13.

made by [vihar modugula](https://vihar.cc)
