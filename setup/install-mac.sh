#!/bin/bash
set -euo pipefail

SETUP_URL="${MMS_SETUP_URL:-https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/setup.json}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

say() {
    printf '\n==> %s\n' "$*"
}

HELP="Report this in the MMS Discord: https://discord.com/channels/1289881721067671664/1289882325319942164 (you need access to this channel to see it)."

fail() {
    printf '\n\033[31mSetup failed: %s\033[0m\n' "$*" >&2
    printf '%s\n' "$HELP" >&2
    exit 1
}

download() {
    local total
    total="$(curl -fsSLI "$1" | tr -d '\r' | awk 'tolower($1) == "content-length:" { size = $2 } END { print size + 0 }')"
    curl -fsSL "$1" -o "$2" &
    local job=$!
    local filled=0
    while kill -0 "$job" 2>/dev/null; do
        if [ "$total" -gt 0 ] && [ -f "$2" ]; then
            filled=$(( $(stat -f %z "$2") * 20 / total ))
            [ "$filled" -le 20 ] || filled=20
            printf '\r[%-20s] %3d%%' "$(printf '%*s' "$filled" '' | tr ' ' '#')" $(( filled * 5 ))
        fi
        sleep 0.2
    done
    wait "$job" || fail "could not download $1"
    printf '\r[####################] 100%%\n'
}

# Config #
    CFG="$WORK/setup.json"
    if ! curl -fsSL "$SETUP_URL" -o "$CFG"; then
        [ -f "$SCRIPT_DIR/setup.json" ] || fail "could not download $SETUP_URL"
        cp "$SCRIPT_DIR/setup.json" "$CFG"
    fi

    cfg() {
        plutil -extract "$1" raw -o - "$CFG"
    }

    HELP="$(cfg help 2>/dev/null || printf '%s' "$HELP")"
    FOLDER_NAME="$(cfg folderName)"
    INSTANCE_ID="$(cfg instance.id)"
    INSTANCE_NAME="$(cfg instance.name)"
    SERVER="$(cfg server)"
    ROOT="${MMS_INSTALL_DIR:-$HOME/Desktop/$FOLDER_NAME}"
    LAUNCHER="$ROOT/launcher"
    STATE="$LAUNCHER/state"
    mkdir -p "$STATE"

    EDITION="${MMS_EDITION:-}"
    PRISM_MODE="${MMS_PRISM:-}"
    for ARG in "$@"; do
        case "$ARG" in
            portable|existing)
                PRISM_MODE="$ARG"
                ;;
            *)
                EDITION="$ARG"
                ;;
        esac
    done
    if [ -z "$EDITION" ] && [ -f "$STATE/edition" ]; then
        EDITION="$(cat "$STATE/edition")"
    fi
    if [ -z "$EDITION" ]; then
        ANSWER=""
        printf '\nIs your computer older or slower? (y/n) '
        { read -r ANSWER < /dev/tty; } 2>/dev/null || true
        case "$ANSWER" in
            [yY]*)
                EDITION=octane
                ;;
        esac
    fi
    EDITION="${EDITION:-$(cfg defaultEdition)}"
    PACK_URL="$(cfg "editions.$EDITION" 2>/dev/null)" || fail "unknown edition '$EDITION'"
    printf '%s' "$EDITION" > "$STATE/edition"

    case "$(uname -m)" in
        arm64)
            ARCH=aarch64
            ;;
        x86_64)
            ARCH=x64
            ;;
        *)
            fail "unsupported CPU $(uname -m)"
            ;;
    esac
# END Config #

# Prism Choice #
    EXISTING_APP=""
    for CANDIDATE in "/Applications/Prism Launcher.app" "$HOME/Applications/Prism Launcher.app"; do
        if [ -d "$CANDIDATE" ]; then
            EXISTING_APP="$CANDIDATE"
            break
        fi
    done
    if [ -z "$EXISTING_APP" ]; then
        EXISTING_APP="$(mdfind "kMDItemCFBundleIdentifier == 'org.prismlauncher.PrismLauncher'" 2>/dev/null | grep -v "^$LAUNCHER/" | head -n 1 || true)"
    fi
    EXISTING_DATA="$HOME/Library/Application Support/PrismLauncher"

    if [ -z "$PRISM_MODE" ] && [ -f "$STATE/mode" ]; then
        PRISM_MODE="$(cat "$STATE/mode")"
    fi
    if [ -z "$PRISM_MODE" ] && [ -n "$EXISTING_APP" ]; then
        printf '\nPrism Launcher is already installed on this Mac:\n  %s\n' "$EXISTING_APP"
        printf 'Answer y to keep your Microsoft sign-in: you will not have to log in again.\n'
        printf 'Answer n to get a separate portable Prism Launcher in the %s folder instead.\n' "$FOLDER_NAME"
        printf 'That copy has no accounts yet, so you will sign in to Microsoft again.\n'
        printf 'Add the %s instance to your existing Prism Launcher? (y/n) ' "$INSTANCE_NAME"
        ANSWER=""
        { read -r ANSWER < /dev/tty; } 2>/dev/null || true
        case "$ANSWER" in
            [nN]*)
                PRISM_MODE=portable
                ;;
            *)
                PRISM_MODE=existing
                ;;
        esac
    fi
    if [ "$PRISM_MODE" = existing ] && [ -z "$EXISTING_APP" ]; then
        PRISM_MODE=portable
    fi
    PRISM_MODE="${PRISM_MODE:-portable}"
    printf '%s' "$PRISM_MODE" > "$STATE/mode"

    if [ "$PRISM_MODE" = existing ]; then
        DATA="$EXISTING_DATA"
    else
        DATA="$LAUNCHER/data"
    fi
    INSTANCE_DIR="$DATA/instances/$INSTANCE_ID"
    GAME_DIR="$INSTANCE_DIR/minecraft"
    mkdir -p "$GAME_DIR"
# END Prism Choice #

# Shortcuts #
    make_app() {
        APP="$ROOT/$1.app"
        rm -rf "$APP"
        mkdir -p "$APP/Contents/MacOS"
        cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>run</string>
    <key>CFBundleIdentifier</key>
    <string>info.mudbourn.mmslive.$2</string>
    <key>CFBundleName</key>
    <string>$1</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
</dict>
</plist>
EOF
        cat > "$APP/Contents/MacOS/run" <<EOF
#!/bin/bash
open -n -a "$PRISM_APP" --args --dir "$DATA" $3
EOF
        chmod +x "$APP/Contents/MacOS/run"
        # The icon is cosmetic: a failed download leaves the default app icon.
        ICON_URL="$(cfg "icons.$2.mac" 2>/dev/null || true)"
        if [ -n "$ICON_URL" ]; then
            mkdir -p "$APP/Contents/Resources"
            curl -fsSL "$ICON_URL" -o "$APP/Contents/Resources/AppIcon.icns" || true
        fi
        xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
    }

    make_shortcuts() {
        i=0
        while LINK_NAME="$(cfg "links.$i.name" 2>/dev/null)"; do
            LINK_TARGET="$GAME_DIR/$(cfg "links.$i.path")"
            mkdir -p "$LINK_TARGET"
            if [ -L "$ROOT/$LINK_NAME" ] || [ ! -e "$ROOT/$LINK_NAME" ]; then
                ln -sfn "$LINK_TARGET" "$ROOT/$LINK_NAME"
            fi
            i=$((i + 1))
        done

        rm -f "$ROOT/Play $INSTANCE_NAME.command" "$ROOT/Open Launcher.command"
        make_app "Play $INSTANCE_NAME" play "--launch \"$INSTANCE_ID\" --server \"$SERVER\""
        make_app "Open Launcher" open "--show \"$INSTANCE_ID\""
        touch "$ROOT/Play $INSTANCE_NAME.app" "$ROOT/Open Launcher.app"
    }

    # An existing Prism needs no download, so the folder is usable even if a later step stops.
    if [ "$PRISM_MODE" = existing ]; then
        PRISM_APP="$EXISTING_APP"
        make_shortcuts
    fi
# END Shortcuts #

# Java #
    say "Checking Java $(cfg java.feature) (Temurin)"
    JAVA_API="https://api.adoptium.net/v3/assets/latest/$(cfg java.feature)/hotspot?os=mac&architecture=$ARCH&image_type=$(cfg java.imageType)&vendor=$(cfg java.vendor)"
    curl -fsSL "$JAVA_API" -o "$WORK/java.json" || fail "could not reach Adoptium"
    JAVA_RELEASE="$(plutil -extract 0.release_name raw -o - "$WORK/java.json")"
    JAVA_LINK="$(plutil -extract 0.binary.package.link raw -o - "$WORK/java.json")"
    if [ "$(cat "$STATE/java" 2>/dev/null)" != "$JAVA_RELEASE" ] || [ ! -d "$LAUNCHER/java" ]; then
        say "Installing Java $JAVA_RELEASE"
        download "$JAVA_LINK" "$WORK/java.tar.gz"
        rm -rf "$LAUNCHER/java"
        mkdir -p "$LAUNCHER/java"
        tar -xzf "$WORK/java.tar.gz" -C "$LAUNCHER/java"
        printf '%s' "$JAVA_RELEASE" > "$STATE/java"
    fi
    JAVA_BIN="$(find "$LAUNCHER/java" -path '*/Contents/Home/bin/java' -type f | head -n 1)"
    [ -x "$JAVA_BIN" ] || fail "Java was not found after install"
# END Java #

# Prism #
    if [ "$PRISM_MODE" = existing ]; then
        say "Using your Prism Launcher at $EXISTING_APP"
    else
        say "Checking Prism Launcher"
        PRISM_REPO="$(cfg prism.repo)"
        curl -fsSL "https://api.github.com/repos/$PRISM_REPO/releases/latest" -o "$WORK/prism.json" || fail "could not reach GitHub"
        PRISM_TAG="$(plutil -extract tag_name raw -o - "$WORK/prism.json")"
        PRISM_PATTERN="$(cfg prism.assetMac)"
        PRISM_LINK=""
        i=0
        while NAME="$(plutil -extract "assets.$i.name" raw -o - "$WORK/prism.json" 2>/dev/null)"; do
            if printf '%s' "$NAME" | grep -Eq "$PRISM_PATTERN"; then
                PRISM_LINK="$(plutil -extract "assets.$i.browser_download_url" raw -o - "$WORK/prism.json")"
                break
            fi
            i=$((i + 1))
        done
        [ -n "$PRISM_LINK" ] || fail "no Prism download matches $PRISM_PATTERN"
        if [ "$(cat "$STATE/prism" 2>/dev/null)" != "$PRISM_TAG" ] || [ ! -d "$LAUNCHER/prism" ]; then
            say "Installing Prism Launcher $PRISM_TAG"
            download "$PRISM_LINK" "$WORK/prism.zip"
            rm -rf "$LAUNCHER/prism"
            mkdir -p "$LAUNCHER/prism"
            ditto -x -k "$WORK/prism.zip" "$LAUNCHER/prism"
            xattr -dr com.apple.quarantine "$LAUNCHER/prism" 2>/dev/null || true
            printf '%s' "$PRISM_TAG" > "$STATE/prism"
        fi
        PRISM_APP="$(find "$LAUNCHER/prism" -maxdepth 2 -name '*.app' -type d | head -n 1)"
        [ -d "$PRISM_APP" ] || fail "Prism Launcher was not found after install"

        if [ ! -f "$DATA/prismlauncher.cfg" ]; then
            cat > "$DATA/prismlauncher.cfg" <<EOF
[General]
Language=en_US
IgnoreJavaWizard=true
AutomaticJavaDownload=false
AutomaticJavaSwitch=false
JavaPath=$JAVA_BIN
EOF
        fi
    fi
# END Prism #

# Instance #
    say "Setting up the $INSTANCE_NAME instance ($EDITION)"
    cat > "$INSTANCE_DIR/mmc-pack.json" <<EOF
{
    "components": [
        {
            "important": true,
            "uid": "net.minecraft",
            "version": "$(cfg instance.minecraft)"
        },
        {
            "dependencyOnly": true,
            "uid": "net.fabricmc.intermediary",
            "version": "$(cfg instance.intermediary)"
        },
        {
            "uid": "net.fabricmc.fabric-loader",
            "version": "$(cfg instance.fabricLoader)"
        }
    ],
    "formatVersion": 1
}
EOF

    MANAGED="$WORK/managed.cfg"
    cat > "$MANAGED" <<EOF
InstanceType=OneSix
name=$INSTANCE_NAME
AutomaticJava=false
OverrideJavaLocation=true
JavaPath=$JAVA_BIN
OverrideMemory=true
MinMemAlloc=$(cfg memory.minMb)
MaxMemAlloc=$(cfg memory.maxMb)
OverrideJavaArgs=true
JvmArgs="$(cfg jvmArgs)"
OverrideCommands=true
PreLaunchCommand=\\"\$INST_JAVA\\" -jar packwiz-installer-bootstrap.jar --bootstrap-no-update $PACK_URL
EOF
    INSTANCE_CFG="$INSTANCE_DIR/instance.cfg"
    [ -f "$INSTANCE_CFG" ] || printf '[General]\n' > "$INSTANCE_CFG"
    awk -v managed="$MANAGED" '
        BEGIN {
            while ((getline line < managed) > 0) {
                keys[substr(line, 1, index(line, "=") - 1)] = 1
                lines[++n] = line
            }
        }
        {
            key = substr($0, 1, index($0, "=") - 1)
            if (key in keys) {
                next
            }
            print
            if ($0 == "[General]") {
                for (i = 1; i <= n; i++) {
                    print lines[i]
                }
            }
        }
    ' "$INSTANCE_CFG" > "$WORK/instance.cfg"
    mv "$WORK/instance.cfg" "$INSTANCE_CFG"

    curl -fsSL "$(cfg packwizBootstrapUrl)" -o "$GAME_DIR/packwiz-installer-bootstrap.jar" || fail "could not download packwiz-installer-bootstrap"
    # --bootstrap-no-update skips the GitHub check each launch, so the installer jar must be on disk.
    INSTALLER_URL="$(cfg packwizInstallerUrl 2>/dev/null)" || INSTALLER_URL=https://github.com/packwiz/packwiz-installer/releases/latest/download/packwiz-installer.jar
    curl -fsSL "$INSTALLER_URL" -o "$GAME_DIR/packwiz-installer.jar" || fail "could not download packwiz-installer"
# END Instance #

if [ "$PRISM_MODE" != existing ]; then
    make_shortcuts
fi

say "Done. Shortcuts are in: $ROOT"
say "The $INSTANCE_NAME instance is in: $INSTANCE_DIR"
say "Launching $INSTANCE_NAME. Sign in with your Microsoft account if Prism asks."
printf '\n\033[1mIf macOS asks whether Prism Launcher may access files or your Desktop folder, click Allow.\033[0m\n'
printf 'Without it the game cannot start. If you clicked Don'"'"'t Allow, turn Prism Launcher on in\n'
printf 'System Settings > Privacy & Security > Files and Folders, then open Play %s again.\n' "$INSTANCE_NAME"
open "$ROOT/Play $INSTANCE_NAME.app"
printf '\nDone! You can close this window.\n'
