param(
    [string]$Edition = $env:MMS_EDITION,
    [string]$PrismMode = $env:MMS_PRISM
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$SetupUrl = if ($env:MMS_SETUP_URL) { $env:MMS_SETUP_URL } else { 'https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/setup.json' }
$Help = 'Report this in the MMS Discord: https://discord.com/channels/1289881721067671664/1289882325319942164 (you need access to this channel to see it).'
$Work = Join-Path $env:TEMP ("mms-setup-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Work | Out-Null

function Say($Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Get-File($Url, $Path) {
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Path
}

function Read-State($Name) {
    $Path = Join-Path $State $Name
    if (Test-Path $Path) {
        return (Get-Content -Raw $Path).Trim()
    }
    return ''
}

function Write-State($Name, $Value) {
    Set-Content -NoNewline -Path (Join-Path $State $Name) -Value $Value
}

try {
    # Config #
        try {
            $Cfg = Invoke-RestMethod -UseBasicParsing -Uri $SetupUrl
        } catch {
            $Local = if ($PSScriptRoot) { Join-Path $PSScriptRoot 'setup.json' } else { '' }
            if (-not $Local -or -not (Test-Path $Local)) {
                throw "could not download $SetupUrl"
            }
            $Cfg = Get-Content -Raw $Local | ConvertFrom-Json
        }

        if ($Cfg.help) {
            $Help = $Cfg.help
        }

        $Desktop = [Environment]::GetFolderPath('Desktop')
        $OnOneDrive = ($env:OneDrive -and $Desktop.StartsWith($env:OneDrive)) -or $Desktop -like '*\OneDrive*'
        $Root = if ($env:MMS_INSTALL_DIR) {
            $env:MMS_INSTALL_DIR
        } elseif ($OnOneDrive) {
            Join-Path $env:LOCALAPPDATA $Cfg.folderName
        } else {
            Join-Path $Desktop $Cfg.folderName
        }
        $Launcher = Join-Path $Root 'launcher'
        $State = Join-Path $Launcher 'state'
        New-Item -ItemType Directory -Force -Path $State | Out-Null

        if ($Edition -in @('portable', 'existing')) {
            $PrismMode = $Edition
            $Edition = $env:MMS_EDITION
        }
        if (-not $Edition) {
            $Edition = Read-State 'edition'
        }
        if (-not $Edition) {
            try {
                $Answer = Read-Host "`nIs your computer older or slower? (y/n)"
            } catch {
                $Answer = ''
            }
            if ($Answer -match '^[yY]') {
                $Edition = 'octane'
            }
        }
        if (-not $Edition) {
            $Edition = $Cfg.defaultEdition
        }
        $PackUrl = $Cfg.editions.$Edition
        if (-not $PackUrl) {
            throw "unknown edition '$Edition'"
        }
        Write-State 'edition' $Edition

        $CpuArch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
        $IsArm = $CpuArch -eq 'ARM64'
    # END Config #

    # Prism Choice #
        $ExistingExe = @(
            (Join-Path $env:LOCALAPPDATA 'Programs\PrismLauncher\prismlauncher.exe'),
            (Join-Path $env:ProgramFiles 'PrismLauncher\prismlauncher.exe'),
            (Join-Path $HOME 'scoop\apps\prismlauncher\current\prismlauncher.exe')
        ) | Where-Object { Test-Path $_ } | Select-Object -First 1
        $ExistingData = $null
        if ($ExistingExe) {
            $ExeDir = Split-Path $ExistingExe
            $ExistingData = if (Test-Path (Join-Path $ExeDir 'portable.txt')) { $ExeDir } else { Join-Path $env:APPDATA 'PrismLauncher' }
        }

        if (-not $PrismMode) {
            $PrismMode = Read-State 'mode'
        }
        if (-not $PrismMode -and $ExistingExe) {
            Write-Host ""
            Write-Host "Prism Launcher is already installed: $ExistingExe"
            Write-Host "Answer y to keep your Microsoft sign-in: you will not have to log in again."
            Write-Host "Answer n to get a separate portable Prism Launcher in the $($Cfg.folderName) folder instead."
            Write-Host "That copy has no accounts yet, so you will sign in to Microsoft again."
            try {
                $Answer = Read-Host 'Add MMS Live to your existing Prism Launcher? (y/n)'
            } catch {
                $Answer = ''
            }
            $PrismMode = if ($Answer -match '^[nN]') { 'portable' } else { 'existing' }
        }
        if ($PrismMode -eq 'existing' -and -not $ExistingExe) {
            $PrismMode = 'portable'
        }
        if ($PrismMode -ne 'existing') {
            $PrismMode = 'portable'
        }
        Write-State 'mode' $PrismMode

        $Data = if ($PrismMode -eq 'existing') { $ExistingData } else { Join-Path $Launcher 'data' }
        $InstanceDir = Join-Path $Data "instances\$($Cfg.instance.id)"
        $GameDir = Join-Path $InstanceDir 'minecraft'
        New-Item -ItemType Directory -Force -Path $GameDir | Out-Null
    # END Prism Choice #

    # Shortcuts #
        $Play = Join-Path $Root "Play $($Cfg.instance.name).cmd"
        function Set-Shortcuts {
            foreach ($Link in $Cfg.links) {
                $Target = Join-Path $GameDir $Link.path
                $LinkPath = Join-Path $Root $Link.name
                New-Item -ItemType Directory -Force -Path $Target | Out-Null
                $Item = Get-Item -Force -ErrorAction SilentlyContinue $LinkPath
                if ($Item -and $Item.LinkType) {
                    $Item.Delete()
                    $Item = $null
                }
                if (-not $Item) {
                    New-Item -ItemType Junction -Path $LinkPath -Target $Target | Out-Null
                }
            }

            if ($PrismMode -eq 'existing') {
                $PrismArg = $PrismPath
                $DataArg = $Data
            } else {
                $PrismArg = '%~dp0' + $PrismPath.Substring($Root.Length).TrimStart('\')
                $DataArg = '%~dp0launcher\data'
            }
            # -Force because a rerun overwrites hidden files.
            Set-Content -Force -Path $Play -Value @(
                '@echo off',
                "start `"`" `"$PrismArg`" --dir `"$DataArg`" --launch `"$($Cfg.instance.id)`" --server `"$($Cfg.server)`""
            )
            Set-Content -Force -Path (Join-Path $Root 'Open Launcher.cmd') -Value @(
                '@echo off',
                "start `"`" `"$PrismArg`" --dir `"$DataArg`" --show `"$($Cfg.instance.id)`""
            )
            # .cmd files can't carry an icon, so each gets a .lnk with one and is hidden.
            # The icon is cosmetic: a failed download leaves the default icon.
            $IconDir = Join-Path $Root 'launcher\icons'
            New-Item -ItemType Directory -Force -Path $IconDir | Out-Null
            $Shell = New-Object -ComObject WScript.Shell
            foreach ($Entry in @(@{ Cmd = $Play; Key = 'play' }, @{ Cmd = (Join-Path $Root 'Open Launcher.cmd'); Key = 'open' })) {
                $Lnk = $Shell.CreateShortcut(($Entry.Cmd -replace '\.cmd$', '.lnk'))
                $Lnk.TargetPath = $Entry.Cmd
                $Lnk.WorkingDirectory = $Root
                $Lnk.WindowStyle = 7
                $IconUrl = $Cfg.icons.($Entry.Key).windows
                if ($IconUrl) {
                    $IconPath = Join-Path $IconDir "$($Entry.Key).ico"
                    try {
                        Get-File $IconUrl $IconPath
                        $Lnk.IconLocation = "$IconPath,0"
                    } catch {}
                }
                $Lnk.Save()
                $CmdFile = Get-Item -Force $Entry.Cmd
                $CmdFile.Attributes = $CmdFile.Attributes -bor [IO.FileAttributes]::Hidden
            }

            if ($Root -ne (Join-Path $Desktop $Cfg.folderName)) {
                $Shortcut = $Shell.CreateShortcut((Join-Path $Desktop "$($Cfg.folderName).lnk"))
                $Shortcut.TargetPath = $Root
                $Shortcut.Save()
            }
        }

        # An existing Prism needs no download, so the folder is usable even if a later step stops.
        if ($PrismMode -eq 'existing') {
            $PrismPath = $ExistingExe
            Set-Shortcuts
        }
    # END Shortcuts #

    # Java #
        Say "Checking Java $($Cfg.java.feature) (Temurin)"
        $JavaArch = if ($IsArm) { 'aarch64' } else { 'x64' }
        $JavaApi = "https://api.adoptium.net/v3/assets/latest/$($Cfg.java.feature)/hotspot?os=windows&architecture=$JavaArch&image_type=$($Cfg.java.imageType)&vendor=$($Cfg.java.vendor)"
        $JavaAsset = @(Invoke-RestMethod -UseBasicParsing -Uri $JavaApi)[0]
        $JavaHome = Join-Path $Launcher 'java'
        if ((Read-State 'java') -ne $JavaAsset.release_name -or -not (Test-Path $JavaHome)) {
            Say "Installing Java $($JavaAsset.release_name)"
            $Zip = Join-Path $Work 'java.zip'
            Get-File $JavaAsset.binary.package.link $Zip
            if (Test-Path $JavaHome) {
                Remove-Item -Recurse -Force $JavaHome
            }
            Expand-Archive -Path $Zip -DestinationPath $JavaHome
            Write-State 'java' $JavaAsset.release_name
        }
        $JavaBin = Get-ChildItem -Path $JavaHome -Recurse -Filter 'javaw.exe' | Where-Object { $_.Directory.Name -eq 'bin' } | Select-Object -First 1
        if (-not $JavaBin) {
            throw 'Java was not found after install'
        }
        $JavaPath = $JavaBin.FullName.Replace('\', '/')
    # END Java #

    # Prism #
        if ($PrismMode -eq 'existing') {
            Say "Using your Prism Launcher at $ExistingExe"
        } else {
            Say 'Checking Prism Launcher'
            $Release = Invoke-RestMethod -UseBasicParsing -Uri "https://api.github.com/repos/$($Cfg.prism.repo)/releases/latest"
            $Pattern = if ($IsArm) { $Cfg.prism.assetWindowsArm64 } else { $Cfg.prism.assetWindowsX64 }
            $PrismAsset = $Release.assets | Where-Object { $_.name -match $Pattern } | Select-Object -First 1
            if (-not $PrismAsset) {
                throw "no Prism download matches $Pattern"
            }
            $PrismHome = Join-Path $Launcher 'prism'
            if ((Read-State 'prism') -ne $Release.tag_name -or -not (Test-Path $PrismHome)) {
                Say "Installing Prism Launcher $($Release.tag_name)"
                $Zip = Join-Path $Work 'prism.zip'
                Get-File $PrismAsset.browser_download_url $Zip
                if (Test-Path $PrismHome) {
                    Remove-Item -Recurse -Force $PrismHome
                }
                Expand-Archive -Path $Zip -DestinationPath $PrismHome
                Write-State 'prism' $Release.tag_name
            }
            $PrismExe = Get-ChildItem -Path $PrismHome -Recurse -Filter 'prismlauncher.exe' | Select-Object -First 1
            if (-not $PrismExe) {
                throw 'Prism Launcher was not found after install'
            }

            $GlobalCfg = Join-Path $Data 'prismlauncher.cfg'
            if (-not (Test-Path $GlobalCfg)) {
                Set-Content -Path $GlobalCfg -Value @(
                    '[General]',
                    'Language=en_US',
                    'IgnoreJavaWizard=true',
                    'AutomaticJavaDownload=false',
                    'AutomaticJavaSwitch=false',
                    "JavaPath=$JavaPath"
                )
            }
            $PrismPath = $PrismExe.FullName
        }
    # END Prism #

    # Instance #
        Say "Setting up the $($Cfg.instance.name) instance ($Edition)"
        $Pack = [ordered]@{
            components = @(
                [ordered]@{
                    important = $true
                    uid = 'net.minecraft'
                    version = $Cfg.instance.minecraft
                },
                [ordered]@{
                    dependencyOnly = $true
                    uid = 'net.fabricmc.intermediary'
                    version = $Cfg.instance.intermediary
                },
                [ordered]@{
                    uid = 'net.fabricmc.fabric-loader'
                    version = $Cfg.instance.fabricLoader
                }
            )
            formatVersion = 1
        }
        Set-Content -Path (Join-Path $InstanceDir 'mmc-pack.json') -Value ($Pack | ConvertTo-Json -Depth 5)

        $Managed = [ordered]@{
            InstanceType = 'OneSix'
            name = $Cfg.instance.name
            AutomaticJava = 'false'
            OverrideJavaLocation = 'true'
            JavaPath = $JavaPath
            OverrideMemory = 'true'
            MinMemAlloc = $Cfg.memory.minMb
            MaxMemAlloc = $Cfg.memory.maxMb
            OverrideJavaArgs = 'true'
            JvmArgs = '"' + $Cfg.jvmArgs + '"'
            OverrideCommands = 'true'
            PreLaunchCommand = '\"$INST_JAVA\" -jar packwiz-installer-bootstrap.jar --bootstrap-no-update ' + $PackUrl
        }
        $InstanceCfg = Join-Path $InstanceDir 'instance.cfg'
        $Existing = if (Test-Path $InstanceCfg) { Get-Content $InstanceCfg } else { @('[General]') }
        $Out = New-Object System.Collections.Generic.List[string]
        foreach ($Line in $Existing) {
            $Key = ($Line -split '=', 2)[0]
            if ($Line -match '=' -and $Managed.Contains($Key)) {
                continue
            }
            $Out.Add($Line)
            if ($Line -eq '[General]') {
                foreach ($Entry in $Managed.GetEnumerator()) {
                    $Out.Add("$($Entry.Key)=$($Entry.Value)")
                }
            }
        }
        Set-Content -Path $InstanceCfg -Value $Out

        Get-File $Cfg.packwizBootstrapUrl (Join-Path $GameDir 'packwiz-installer-bootstrap.jar')
        # --bootstrap-no-update skips the GitHub check each launch, so the installer jar must be on disk.
        $InstallerUrl = if ($Cfg.packwizInstallerUrl) { $Cfg.packwizInstallerUrl } else { 'https://github.com/packwiz/packwiz-installer/releases/latest/download/packwiz-installer.jar' }
        Get-File $InstallerUrl (Join-Path $GameDir 'packwiz-installer.jar')
    # END Instance #

    if ($PrismMode -eq 'portable') {
        Set-Shortcuts
    }

    Say "Done. Shortcuts are in: $Root"
    Say "The game instance is in: $InstanceDir"
    Say "Launching $($Cfg.instance.name). Sign in with your Microsoft account if Prism asks."
    Start-Process -FilePath $Play -WorkingDirectory $Root
    Write-Host ""
    Write-Host 'Done! You can close this window.' -ForegroundColor Green
} catch {
    Write-Host ""
    Write-Host "Setup failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host $Help
} finally {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Work
}
