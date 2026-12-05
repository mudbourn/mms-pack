param(
    [string]$Edition = $env:MMS_EDITION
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
        $Data = Join-Path $Launcher 'data'
        $InstanceDir = Join-Path $Data "instances\$($Cfg.instance.id)"
        $GameDir = Join-Path $InstanceDir 'minecraft'
        $State = Join-Path $Launcher 'state'
        New-Item -ItemType Directory -Force -Path $State, $GameDir | Out-Null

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
            PreLaunchCommand = '\"$INST_JAVA\" -jar packwiz-installer-bootstrap.jar ' + $PackUrl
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
    # END Instance #

    # Shortcuts #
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

        $PrismRel = $PrismExe.FullName.Substring($Root.Length).TrimStart('\')
        $Play = Join-Path $Root "Play $($Cfg.instance.name).cmd"
        Set-Content -Path $Play -Value @(
            '@echo off',
            "start `"`" `"%~dp0$PrismRel`" --dir `"%~dp0launcher\data`" --launch `"$($Cfg.instance.id)`" --server `"$($Cfg.server)`""
        )
        Set-Content -Path (Join-Path $Root 'Open Launcher.cmd') -Value @(
            '@echo off',
            "start `"`" `"%~dp0$PrismRel`" --dir `"%~dp0launcher\data`" --show `"$($Cfg.instance.id)`""
        )
        if ($Root -ne (Join-Path $Desktop $Cfg.folderName)) {
            $Shell = New-Object -ComObject WScript.Shell
            $Shortcut = $Shell.CreateShortcut((Join-Path $Desktop "$($Cfg.folderName).lnk"))
            $Shortcut.TargetPath = $Root
            $Shortcut.Save()
        }
    # END Shortcuts #

    Say "Done. Everything lives in: $Root"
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
