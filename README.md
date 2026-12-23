# stayput

focus timer that actually blocks your distracting apps. pick a time, pick what to block, stay put.

## features

- apple-style time picker (scroll, drag, flick it)
- block presets: pick apps from everything installed, apply as many as you want at once
- blocked apps get killed while the timer runs, with a full-screen "nice try" takeover
- strict mode, encouragement messages, focus-on-block
- light / dark / system theme
- session stats, presets + settings saved to `%APPDATA%\stayput\presets.jsonc`
- animations everywhere, because they matter

## run

```
pip install pywebview
python main.py
```

windows only for now (app blocking uses taskkill). python 3.13.
