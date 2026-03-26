# MHelper (Macros Helper)

Advanced trial desktop app on Python (`PySide6`) with dark animated UI:
- 9 modules with global binds and ON/OFF tiles
- Mouse / Keyboard clickers
- BunnyHop, SnapTap, Strafe loop
- RapidFire, Crouch spam, Anti-AFK, Sequence macro
- Overlay over screen with live module/bind state
- Profile save/load (`profiles/*.json`)

## Files

- `main.py` - entry point
- `mhelper/automation.py` - automation engine
- `mhelper/ui.py` - main GUI
- `mhelper/overlay.py` - floating overlay
- `build_exe.ps1` - exe build (`onedir`)
- `run_dev.ps1` - run Python version

## Run (Python)

```powershell
./run_dev.ps1
```

## Build EXE

```powershell
./build_exe.ps1
```

Output folder for distribution:

`dist/MHelper`

Executable:

`dist/MHelper/MHelper.exe`

## About box

- Developer: `@sanikey`
- Version: `1.0.0`
- GitHub: https://github.com/sanikey

## Note

Some games/anti-cheats may block simulated input or overlays. Use only where allowed.
