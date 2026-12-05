# MMS Live: one-step setup

This installs everything you need to play on MMS Live: Java 25, Prism Launcher
and the MMS Live modpack. It puts it all in one folder on your Desktop called
`MMS Live` and starts the game connected to `mc.mudbourn.info`. You do not
need anything installed first.

## Windows

Open PowerShell (press the Windows key, type PowerShell) and paste:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-windows.ps1)))
```

## macOS

Open Terminal (press Cmd+Space, type Terminal) and paste:

```bash
curl -fsSL https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-mac.sh | bash
```

## First launch

Prism Launcher opens and asks you to sign in with your Microsoft account. Sign
in once. The first launch downloads the whole modpack, which takes a few
minutes. After that, the game joins the server by itself.

## Playing after setup

Open the `MMS Live` folder on your Desktop:

- `Play MMS Live` starts the game and joins the server. Every launch updates
  the modpack for you.
- `Open Launcher` opens Prism Launcher without starting the game.
- `Screenshots`, `Logs`, `Crash Reports`, `Resource Packs` and `Mods` open
  those game folders.

## Low-end PCs (Octane)

Octane drops shaders, animation packs and ambient extras for lighter visuals.
It joins the same server. Run setup again with `octane`:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-windows.ps1))) octane
```

```bash
curl -fsSL https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-mac.sh | bash -s octane
```

Run it with `standard` to switch back.

## Something broke

Run setup again. It keeps your worlds, settings and sign-in, updates Java and
Prism Launcher, and repairs the instance. Run it again too if you move the
`MMS Live` folder.
