# How to install MMS Live

You copy one line, paste it into a window, and press Enter. The setup does
the rest: it installs everything the game needs, adds an `MMS Live` folder to
your Desktop and starts the game on our server. You do not need to install
anything first.

**It takes about 5 minutes. Don't close the window until it says "Done!".**

## Windows

1. Press the **Windows key**, type **PowerShell** and press **Enter**. A blue
   or black window opens.

   ![PowerShell window](images/windows-1-powershell-open.png)

2. Copy this line:

   ```powershell
   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-windows.ps1)))
   ```

3. **Right-click** inside the PowerShell window to paste it, then press
   **Enter**. Ctrl+V might not work there, but right-click does.

   ![Line pasted into PowerShell](images/windows-2-pasted.png)

4. It asks **"Is your computer older or slower? (y/n)"**. Type `y` and press
   Enter if your PC struggles with games. Otherwise type `n`.

   ![The older or slower question](images/windows-3-question.png)

5. Wait until you see **"Done! You can close this window."**

   ![Finished setup in PowerShell](images/windows-4-done.png)

## Mac

1. Press **Cmd+Space**, type **Terminal** and press **Enter**. A white or
   black window opens.

   ![Terminal window](images/mac-1-terminal-open.png)

2. Copy this line:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-mac.sh | bash
   ```

3. Click inside Terminal, press **Cmd+V** to paste, then press **Enter**.

   ![Line pasted into Terminal](images/mac-2-pasted.png)

4. It asks **"Is your computer older or slower? (y/n)"**. Type `y` and press
   Enter if your Mac struggles with games. Otherwise type `n`.

5. Wait until you see **"Done! You can close this window."**

   ![Finished setup in Terminal](images/mac-3-done.png)

## The first time the game opens

Prism Launcher opens and asks you to sign in with your Microsoft account (the
one you bought Minecraft with). You only do this once. The first start
downloads the modpack, which takes a few minutes. Then the game joins the
server by itself.

![Microsoft sign-in in Prism Launcher](images/prism-sign-in.png)

## Playing after that

Open the **MMS Live** folder on your Desktop and double-click
**Play MMS Live**. It updates the modpack and joins the server every time.

![The MMS Live folder](images/mms-live-folder.png)

- **Open Launcher** opens Prism Launcher without starting the game.
- **Game Folder** opens the whole game folder (config, saves, shaders).
- **Screenshots**, **Logs**, **Config**, **Crash Reports**, **Resource Packs** and
  **Mods** open those game folders.

On a Mac, the first start may ask whether Prism Launcher can access your
Desktop folder. Click **Allow**, or the game cannot start. If you clicked
**Don't Allow**, turn Prism Launcher on in
System Settings > Privacy & Security > Files and Folders.

If Prism Launcher is already on your computer, the setup says so before it
installs anything. Type `y` to add MMS Live to your Prism as a new
instance. You stay signed in, so you won't log in to Microsoft again. Type
`n` to give MMS Live its own copy of Prism in the `MMS Live` folder, which
asks you to sign in once. To change your answer later, run the setup again with
`portable` or `existing` at the end, the same way as `octane` below.

On Windows with OneDrive, the folder is stored outside OneDrive so it does
not sync gigabytes of game files. The Desktop gets a shortcut to it instead.

## Something went wrong

If the setup shows a red error, report it in the
[MMS Discord](https://discord.com/channels/1289881721067671664/1289882325319942164).
You need access to that channel to post there.
Running the setup again often fixes it. It keeps your worlds, settings
and sign-in. Run it again too if you move the `MMS Live` folder.

To switch between the normal and lighter (Octane) versions later, run the
setup again with `octane` or `standard` at the end:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-windows.ps1))) octane
```

```bash
curl -fsSL https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/install-mac.sh | bash -s octane
```
