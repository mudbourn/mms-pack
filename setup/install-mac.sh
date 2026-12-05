#!/bin/bash
set -euo pipefail

SETUP_URL="${MMS_SETUP_URL:-https://raw.githubusercontent.com/mudbourn/mms-pack/main/setup/setup.json}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

say() {
    printf '\n==> %s\n' "$*"
}

fail() {
    printf '\nSetup failed: %s\n' "$*" >&2
    exit 1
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

    FOLDER_NAME="$(cfg folderName)"
    INSTANCE_ID="$(cfg instance.id)"
    INSTANCE_NAME="$(cfg instance.name)"
    SERVER="$(cfg server)"
    ROOT="${MMS_INSTALL_DIR:-$HOME/Desktop/$FOLDER_NAME}"
    LAUNCHER="$ROOT/launcher"
    DATA="$LAUNCHER/data"
    INSTANCE_DIR="$DATA/instances/$INSTANCE_ID"
    GAME_DIR="$INSTANCE_DIR/minecraft"
    STATE="$LAUNCHER/state"
    mkdir -p "$STATE" "$GAME_DIR"

    EDITION="${1:-${MMS_EDITION:-}}"
    if [ -z "$EDITION" ] && [ -f "$STATE/edition" ]; then
        EDITION="$(cat "$STATE/edition")"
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

# Java #
    say "Checking Java $(cfg java.feature) (Temurin)"
    JAVA_API="https://api.adoptium.net/v3/assets/latest/$(cfg java.feature)/hotspot?os=mac&architecture=$ARCH&image_type=$(cfg java.imageType)&vendor=$(cfg java.vendor)"
    curl -fsSL "$JAVA_API" -o "$WORK/java.json" || fail "could not reach Adoptium"
    JAVA_RELEASE="$(plutil -extract 0.release_name raw -o - "$WORK/java.json")"
    JAVA_LINK="$(plutil -extract 0.binary.package.link raw -o - "$WORK/java.json")"
    if [ "$(cat "$STATE/java" 2>/dev/null)" != "$JAVA_RELEASE" ] || [ ! -d "$LAUNCHER/java" ]; then
        say "Installing Java $JAVA_RELEASE"
        curl -fL --progress-bar "$JAVA_LINK" -o "$WORK/java.tar.gz"
        rm -rf "$LAUNCHER/java"
        mkdir -p "$LAUNCHER/java"
        tar -xzf "$WORK/java.tar.gz" -C "$LAUNCHER/java"
        printf '%s' "$JAVA_RELEASE" > "$STATE/java"
    fi
    JAVA_BIN="$(find "$LAUNCHER/java" -path '*/Contents/Home/bin/java' -type f | head -n 1)"
    [ -x "$JAVA_BIN" ] || fail "Java was not found after install"
# END Java #

# Prism #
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
        curl -fL --progress-bar "$PRISM_LINK" -o "$WORK/prism.zip"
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
PreLaunchCommand=\\"\$INST_JAVA\\" -jar packwiz-installer-bootstrap.jar $PACK_URL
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
# END Instance #

# Shortcuts #
    i=0
    while LINK_NAME="$(cfg "links.$i.name" 2>/dev/null)"; do
        LINK_TARGET="$GAME_DIR/$(cfg "links.$i.path")"
        mkdir -p "$LINK_TARGET"
        if [ -L "$ROOT/$LINK_NAME" ] || [ ! -e "$ROOT/$LINK_NAME" ]; then
            ln -sfn "$LINK_TARGET" "$ROOT/$LINK_NAME"
        fi
        i=$((i + 1))
    done

    PRISM_REL="${PRISM_APP#"$ROOT/"}"
    cat > "$ROOT/Play $INSTANCE_NAME.command" <<EOF
#!/bin/bash
ROOT="\$(cd "\$(dirname "\$0")" && pwd)"
open -n -a "\$ROOT/$PRISM_REL" --args --dir "\$ROOT/launcher/data" --launch "$INSTANCE_ID" --server "$SERVER"
EOF
    cat > "$ROOT/Open Launcher.command" <<EOF
#!/bin/bash
ROOT="\$(cd "\$(dirname "\$0")" && pwd)"
open -n -a "\$ROOT/$PRISM_REL" --args --dir "\$ROOT/launcher/data" --show "$INSTANCE_ID"
EOF
    chmod +x "$ROOT/Play $INSTANCE_NAME.command" "$ROOT/Open Launcher.command"
# END Shortcuts #

say "Done. Everything lives in: $ROOT"
say "Launching $INSTANCE_NAME. Sign in with your Microsoft account if Prism asks."
"$ROOT/Play $INSTANCE_NAME.command"
