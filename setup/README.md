# MMS Live setup script

Everything about the one-command setup: what it installs, where it puts
things, the options it takes, and what to do when it fails. The install
commands themselves are in the [main README](../README.md#quick-setup-one-command).

## What it does

1. Asks **"Is your computer older or slower? (y/n)"**. `y` picks the lighter
   Octane version, `n` the standard one. It remembers your answer, so it only
   asks once.
2. If Prism Launcher is already on your computer, asks whether to add MMS Live
   to it (see [Existing Prism Launcher](#existing-prism-launcher)).
3. Installs Java 25 (Eclipse Temurin) into the `MMS Live` folder. It does not
   touch any Java already on your computer.
4. Installs the latest Prism Launcher into the same folder, unless you chose
   your existing one.
5. Creates the `MMS Live` instance with 6 GB of memory, tuned Java settings and
   the server already added.
6. Adds packwiz, which downloads the modpack and keeps it updated every time
   the game starts.
7. Adds the Desktop shortcuts and starts the game.

Running it again only downloads what changed. It keeps your worlds, settings
and sign-in.

## Where things go

Everything lives in one `MMS Live` folder on your Desktop.

On Windows with OneDrive, the folder goes in `%LOCALAPPDATA%\MMS Live`
instead, so OneDrive does not sync gigabytes of game files. The Desktop gets a
shortcut to it.

If you move the folder, run the setup again so the shortcuts point to the new
place.

## The MMS Live folder

- **Play MMS Live** updates the modpack and joins the server.
- **Open Launcher** opens Prism Launcher without starting the game.
- **Game Folder** opens the whole game folder (config, saves, shaders).
- **Screenshots**, **Logs**, **Config**, **Crash Reports**, **Resource Packs**
  and **Mods** open those game folders.

## The first start

Prism Launcher asks you to sign in with the Microsoft account you bought
Minecraft with. You only do this once. The first start downloads the modpack,
which takes a few minutes, then the game joins the server by itself.

On a Mac, the first start may ask whether Prism Launcher can access your
Desktop folder. Click **Allow**, or the game cannot start. If you clicked
**Don't Allow**, turn Prism Launcher on in
System Settings > Privacy & Security > Files and Folders.

## Existing Prism Launcher

If Prism Launcher is already on your computer, the setup says so before it
installs anything.

- `y` adds MMS Live to your Prism as a new instance. You stay signed in.
- `n` gives MMS Live its own copy of Prism in the `MMS Live` folder, which asks
  you to sign in once.

## Options

Add an option to the end of the setup command to skip a question or change an
earlier answer:

| Option | What it does |
| --- | --- |
| `octane` | Switch to the lighter version |
| `standard` | Switch to the normal version |
| `existing` | Use your existing Prism Launcher |
| `portable` | Use a separate Prism Launcher in the `MMS Live` folder |

Windows:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-windows.ps1))) octane
```

Mac:

```bash
curl -fsSL https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-mac.sh | bash -s octane
```

## Something went wrong

If the setup shows a red error, report it in the
[MMS Discord](https://discord.com/channels/1289881721067671664/1289882325319942164).
You need access to that channel to post there.

Running the setup again often fixes it.

## Files here

- [`install-windows.ps1`](install-windows.ps1) and
  [`install-mac.sh`](install-mac.sh): the setup scripts. Read them before you
  run them if you like.
- [`setup.json`](setup.json): the settings both scripts read, such as the
  server address, memory, Java version and pack links. The scripts download it
  on every run, so a change here reaches players the next time they run the
  setup.
- [`icons/`](icons): the shortcut icons.
