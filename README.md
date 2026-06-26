# Angels Online Rebind

A small Windows tool that unlocks the keyboard in the MMO *Angels Online Global*:
remap the game's locked hotkeys, stop your keystrokes leaking into the chat box,
and move with WASD instead of clicking the ground.

The game hard-codes its skill-bar and menu keys with no in-game rebinding, and it
has no real keyboard movement at all. This tool fixes that by patching the client
directly, and it can put the originals back at any time.

It ships as a single executable with **no prerequisites** - you do not install
Python, .NET, or anything else. Download it and run.

![Angels Online Rebind UI](assets/ui-preview.png)

---

## Features

- **Rebind locked hotkeys.** Every skill-bar slot and menu toggle is listed with
  the key it currently uses. Click **Rebind**, press the key you want, then
  **Apply changes**. Conflicts are detected and explained before anything is
  written.
- **Chat fix (Stop typed keys leaking into chat box).** By default the chat box
  silently captures every keystroke, so your hotkeys and held W/A/S/D get typed
  into chat instead of acting in-game. The fix routes typing to chat only while
  your mouse is hovering over the chat box; the rest of the time your keys act
  in-game. Fully reversible.
- **WASD movement.** Adds keyboard movement to a game that never had it. Hold
  W/A/S/D to walk.
- **Safe by design.** Every write is preceded by a timestamped backup, restorable
  in one click, with an automatic restore if the post-write check fails.

---

## Download and run

1. Open the [Releases](../../releases) page and download the latest
   `AngelsOnlineRebind.exe`.
2. **Close Angels Online** if it is running. The client file is locked while the
   game is open, and rebinds take effect on the next launch.
3. Run `AngelsOnlineRebind.exe`. No installation, no prerequisites.

The tool looks for the client at:

```text
C:\UserJoy\Angels Online Global\angel.dat
```

If yours is somewhere else, use **Browse angel.dat** to point at it.

---

## Is it safe? (Windows SmartScreen)

`AngelsOnlineRebind.exe` is new software from an independent developer and is not
yet code-signed with a paid certificate, so Windows SmartScreen may show a blue
**"Windows protected your PC"** notice the first time you run it. That notice
means Windows has not seen this exact file many times yet. It is not a virus
warning, and the tool is not malware.

To run it:

1. Click **More info**.
2. Click **Run anyway**.

Prefer to check before you trust it? You have every option:

- The complete source code is in this repository - nothing is hidden, and you can
  build the exe yourself (see Build from source below).
- Scan the download at [VirusTotal](https://www.virustotal.com/) - upload the file
  or paste the hash below.
- Verify the file you downloaded matches the official build. The SHA-256 of
  `AngelsOnlineRebind.exe` for v1.0.0 is:

  ```text
  7F5F789D2577B0270AFB666415AD8E26CAECB98CFAD508C7DB19AA56A043AC92
  ```

  Check it on your machine with:

  ```powershell
  Get-FileHash .\AngelsOnlineRebind.exe -Algorithm SHA256
  ```

The SmartScreen notice fades as more people download and run the tool, and it
disappears once the program is code-signed.

---

## How to use

### Hotkeys

1. Open the **Hotkeys** tab.
2. Make sure **Stop typed keys leaking into chat box** is ticked (see below) -
   this is what makes your new keys actually work.
3. Click **Rebind** on any action, press the new key, then **Apply changes**.
4. Close the tool and launch the game. Your new keys are live.

A preview pop-up always explains exactly what **Apply** will do (back up, write,
re-verify) before anything is written.

### Chat fix and how to chat

Turn on **Stop typed keys leaking into chat box** so your rebinds and WASD
movement work. With the fix on, the chat box accepts typing only while your mouse
is hovering over it. So to chat:

1. Hover the mouse over the chat box.
2. Type your message.
3. Move the mouse away - your keys act in-game again.

### WASD movement

Open the **WASD Movement** tab and use the toggle to turn keyboard movement on,
then hold W/A/S/D to walk.

> **Heads up - movement may feel choppy or buggy.** Angels Online has no real
> keyboard movement: this works by rapidly faking point-and-click mouse input
> toward the direction you hold, so it is less smooth than native walking and can
> stutter near obstacles, on terrain edges, or when the camera turns. A smoother
> version is in progress (see Roadmap).

---

## How it works (what was done to make it work)

Angels Online stores its input configuration as fixed machine code and data inside
`angel.dat`, the main 32-bit client. There is no settings file and no rebinding
UI, so the only way to change the keys is to edit the client itself. The tool does
this surgically:

- **Build fingerprinting.** Before touching anything, the client is identified by
  its exact size and a content hash. Only the known build is patched; an
  unrecognised file disables patching rather than guessing and corrupting it.
- **Hotkey patching.** Each in-game action reads a single DirectInput key code
  (DIK). The tool locates those bytes and rewrites them to the key you choose,
  then re-reads the file to confirm the change landed.
- **Chat capture fix.** The chat box grabs the keyboard whenever the game has
  focus. A small patch changes that logic so the chat box only takes keystrokes
  while the mouse is hovering over it, leaving the keyboard free for hotkeys and
  movement the rest of the time.
- **WASD movement.** Because the engine has no keyboard movement code to patch,
  movement is synthesized: holding a direction key drives rapid point-and-click
  mouse input toward that direction, which the game interprets as a walk command.
- **Backups and verification.** Every write makes a timestamped `.bak` first.
  After writing, the client is re-verified; if the result looks wrong, the backup
  is restored automatically.

---

## Safety

- **Backup before every write,** restore in one click, plus an automatic restore
  if the post-write check fails.
- **Build-locked:** only the known client build is patched, identified by size and
  content. Re-running on an already-patched client is recognised and safe.
- The tool **never** touches the client during analysis - only when you press
  **Apply**.

---

## Roadmap and known limitations

- **A better WASD version is in progress.** The current movement is a first pass
  and can feel choppy (see the warning above). A smoother implementation is being
  worked on.
- **Easier chat is in progress.** Work is underway on **Enter** / **Backspace**
  handling to make typing in chat behave more naturally.
- **Missing or wrong hotkeys?** If any hotkey does not work, works incorrectly, or
  is missing entirely, please report it (see Contact) so it can be added or fixed.

---

## Contact

Found a bug, or a missing / incorrect hotkey? Reach out on Discord: **no.sorry**

You can also click the **Discord: no.sorry** button in the bottom-left of the app
to copy the username to your clipboard.

---

## Build from source (developers)

```powershell
.\build_exe.ps1
```

The executable is produced at `dist\AngelsOnlineRebind.exe` (`--onefile
--windowed`). The runtime uses only the Python standard library (Tkinter,
ctypes); no third-party packages are bundled.

### Running the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

The backend (DIK table, binding map, file engine, conflict detection, paths) is
covered by unit tests against synthetic fixtures. An optional real-binary test
runs only if a real `angel.dat` is present and is skipped otherwise.

---

<p align="center">
  <img src="https://visitor-badge.laobi.icu/badge?page_id=nosorry.angels-online-rebind" alt="Page views" />
</p>
