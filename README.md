# ET Player

A simple video player for Windows that plays **HEVC / H.265** videos from phones, drones and cameras
without Microsoft's paid "HEVC Video Extensions". It plays almost every other format too.

- **Uses the graphics card.** On a GTX 1070, 4K 50 fps HEVC 10-bit plays at about 0.4 % CPU.
- **Simple screen.** The video fills the window, and the controls show when you move the mouse.
  Right-click (or `⋯`) for everything else.
- **Opening videos.** Use *Open video*, drag a video in, or double-click videos once ET Player is your video player.
- **Next and previous.** Page Up / Page Down go to the next or previous video in the same folder.
- **Remembers settings.** It keeps the volume, window size and language, and where you stopped in videos
  longer than 2 minutes.
- **Extras:** frame-by-frame stepping, speed 0.25× to 2×, audio track and subtitle choice, video info,
  and saving the frame on screen as a PNG. *Open saved pictures folder* in the menu takes you to those pictures.
- **Five languages:** English, Uyghur, Turkish, Arabic and Dutch.
- **Thumbnails.** Every video type (MP4, MOV, AVI, MPG, MKV, WMV and more) shows a frame as its thumbnail in
  File Explorer, HEVC included.
- **Hover preview.** Rest the mouse on a video in File Explorer and it plays 8 seconds of it, like on YouTube.
- **Updates.** A *Check for updates* button installs new versions from GitHub.

The icon is the sky blue of the Kök Bayraq, the flag of East Turkistan (#0099FF), with a white play symbol.

## Install

You need Windows 10 or 11, [Python 3.12](https://www.python.org/downloads/) and
[Git](https://git-scm.com/download/win).

1. Get ET Player with Git, so the update button can update it later:

   ```
   git clone https://github.com/TahirjanAnwar/t-player.git ET-Player
   ```

   A ZIP download from GitHub works too, but then ET Player can't update itself.
2. Double-click **`setup.cmd`** in the `ET-Player` folder. It does five things:
   - installs Qt for Python and FFmpeg into `.venv` (about 450 MB; nothing to install yourself)
   - builds `T-Player.exe` and the thumbnail add-on
   - puts ET Player on the desktop and in the Start menu
   - switches on video thumbnails and the hover preview in File Explorer (whichever app opens your videos)
   - asks whether videos should open in ET Player with a double-click

## Updates

ET Player looks for a new version on GitHub a few seconds after it starts. When there is one, the start screen
shows a blue **Update available** button, and a blue dot appears on `⋯`. You can also check yourself with
**Check for updates**: at the bottom of the start screen, or in the `⋯` / right-click menu.

**Install update** gets the new version with `git pull`, installs new packages if the update needs them, and
rebuilds `T-Player.exe` or the thumbnail add-on if they changed. Then ET Player restarts with the same video.

When an update needs it, the restarted ET Player also redoes the File Explorer set-up once, just as `setup.cmd`
does: thumbnails (with the FFmpeg that came with the update), the hover preview, and the desktop and Start menu
shortcuts with the current name and logo. Nobody has to run anything by hand. It never turns back on what
`--unregister` removed.

If an antivirus removes a freshly rebuilt `T-Player.exe` (it isn't signed), ET Player puts the previous one back,
so the shortcuts keep working.

## Make ET Player your video player

Windows doesn't let an app make itself the default, so you choose it once:

1. Run `.venv\Scripts\python.exe tplayer.py --register`. `setup.cmd` does this for you.
   It only adds ET Player to *your* user's app lists.
2. In **Settings › Apps › Default apps › Video player**, choose **ET Player**.

Another way: right-click a video › *Open with* › *Choose another app* › ET Player › *Always use this app*.
To undo the registration: `.venv\Scripts\python.exe tplayer.py --unregister`.

## Thumbnails in File Explorer

Without Microsoft's HEVC codec, Windows can't show a picture for HEVC videos, so they just show the app's icon.
`--register` (which `setup.cmd` runs, and ET Player itself after an update that needs it) also switches on
ET Player's own thumbnails. How it works:

- **What you see.** Every video type shows a frame from about 1 second in as its thumbnail, whichever app opens it.
- **How it works.** `TPlayerThumbnails.dll` asks FFmpeg for that frame. FFmpeg comes with ET Player: `setup.cmd`
  and updates install the `imageio-ffmpeg` package, a full `ffmpeg.exe` (Apple ProRes, HEVC, AV1 and more).
  If that download fails (offline, a proxy, an antivirus), ET Player tries again in the background once a day,
  and the update button tries again too.
- **Safety.** It only reads the videos. It runs inside File Explorer: newer Windows 11 builds won't start an
  add-on installed for one user in their separate thumbnail process. The decoding itself happens in FFmpeg's own
  process, which is stopped after 20 seconds, and any error just leaves that video without a picture.
- **Speed.** A 4K HEVC clip takes about half a second the first time, then Windows keeps the thumbnail.
- **Repairs itself.** Windows can remember an old "no picture" result and then keep showing the app's icon.
  While the hover preview runs, ET Player fills in any video thumbnails missing from the folders open in
  File Explorer, one by one in the background. F5 in a folder also helps.
- **Not inside ZIP files.** Videos that are still inside a ZIP never get a thumbnail or a preview: Windows doesn't
  allow it there. Extract the ZIP first.
- **Failures.** A file that still fails is listed with the reason in `thumbnails.log` next to the app.
- **TypeScript files.** `.ts` files that are TypeScript code rather than video are left alone.
- **Turning it off.** `--unregister` removes it together with the rest.

## Hover preview in File Explorer

Rest the mouse on a video in a File Explorer window for half a second, and a small window plays 8 seconds of it
without sound. On longer videos it starts about 20 % in, which skips black or shaky starts.

- **Where it shows.** With extra large icons it sits right on the thumbnail. In other views it appears beside
  the video, at 400 × 225.
- **Clicks still work.** The preview lets clicks through, so double-clicking still opens the video.
- **Leaving it.** Move the mouse away or click, and it closes.
- **Running it.** It runs in the background, starts with Windows and has an ET Player icon in the taskbar tray.
  Right-click that icon to turn it off, or use *Preview videos on hover* in ET Player's menu. Opening ET Player
  starts it again if it is switched on.

## Keyboard

| Key | Does |
|---|---|
| Space, or click the video | Play / pause |
| ← → | Back / forward 5 seconds (Ctrl: 1 minute) |
| ↑ ↓, or the mouse wheel | Volume |
| M | Mute |
| F, Enter, or double-click | Full screen (Esc leaves it) |
| `,` `.` | Previous / next frame |
| `[` `]` Backspace | Slower / faster / normal speed |
| Page Up / Page Down | Previous / next video in the folder |
| 0 … 9 | Jump to 0 % … 90 % |
| Home | Back to the start |
| S | Save the frame as a picture (Pictures\ET Player) |
| I | Video info |
| Ctrl+O | Open video |

## Good to know

- **Who decodes what.** HEVC and H.264 in 4:2:0 are decoded by the graphics card. That covers phones,
  drones and most camera settings.
- **4:2:2 10-bit footage** comes from modes like Sony XAVC HS 4:2:2 and some Canon and Panasonic settings.
  A GTX 1070 can't decode it, so the processor does. In 4K this plays at about 21 frames per second,
  which looks a little choppy. *Video info* (I) shows whether the GPU or the CPU is in use.
- **Pinning.** ET Player shows on the taskbar under its own name, so you can pin it.
- **Problems.** If something goes wrong, look in `t-player.log` next to the app.

## Files

| File | What it is |
|---|---|
| `tplayer.py` | The app: files and folders, settings, languages, Windows integration |
| `qml/Main.qml` | The window and its controls |
| `hover.py`, `qml/HoverPreview.qml` | The hover preview for File Explorer (`T-Player.exe --hover`) |
| `locales/*.json` | The texts in each language |
| `launcher/TPlayerLauncher.cs` | Source of `T-Player.exe`, built by `setup.cmd` with Windows' own C# compiler |
| `launcher/TPlayerThumbnails.cs` | Source of `TPlayerThumbnails.dll`, the File Explorer thumbnails |
| `assets/` | The icon. `tools/make_icon.py` draws it (needs Pillow) |
| `tools/check_playback.py` | A test run with real videos: GPU or CPU, frame rate, frame stepping, screenshots |
| `tools/thumbtest.cs` | A test for the thumbnails: directly, or through Windows once registered |

The video engine is Qt Multimedia with its built-in FFmpeg (LGPL), from
[Qt for Python](https://doc.qt.io/qtforpython-6/) (PySide6).

## License

ET Player's own code is under the [MIT License](LICENSE). You may use, change and share it, as long as you keep
the copyright notice. Qt for Python and its FFmpeg, which `setup.cmd` installs, keep their own licenses (LGPL);
so does the `ffmpeg.exe` from imageio-ffmpeg that makes the thumbnails (GPL).
