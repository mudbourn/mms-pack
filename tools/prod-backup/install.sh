#!/bin/bash
# Set up restic backups for MMS Live on the AMP LXC. Run as root from this folder:
#   sudo ./install.sh
# Safe to run again: it updates the scripts and keeps /etc/mms-backup.env.
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 1; }

# restic from GitHub: Ubuntu 22.04's apt copy (0.12) has no compression.
if ! command -v restic >/dev/null || ! restic version | grep -qE 'restic 0\.(1[4-9]|[2-9][0-9])'; then
    echo "==> Installing restic"
    apt-get install -y bzip2 rsync curl python3 >/dev/null
    URL="$(curl -fsSL https://api.github.com/repos/restic/restic/releases/latest \
        | grep -oE 'https://[^"]*_linux_amd64\.bz2' | head -n 1)"
    curl -fsSL "$URL" | bunzip2 > /usr/local/bin/restic
    chmod 755 /usr/local/bin/restic
fi
restic version

echo "==> Installing scripts"
install -m 755 mms-backup mms-restore mms-rcon /usr/local/bin/
install -d /usr/local/share/mms-backup
install -m 644 excludes.txt /usr/local/share/mms-backup/

ENV=/etc/mms-backup.env
if [ ! -f "$ENV" ]; then
    install -m 600 mms-backup.env.example "$ENV"
    sed -i "s|^RCON_PASSWORD=.*|RCON_PASSWORD=$(head -c 24 /dev/urandom | base64 | tr -d '/+=')|" "$ENV"
    echo "==> Wrote $ENV: fill in the S3 keys and RESTIC_PASSWORD, then run this again"
    exit 0
fi
chmod 600 "$ENV"
set -a; . "$ENV"; set +a
for v in AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY RESTIC_PASSWORD RCON_PASSWORD; do
    [ -n "${!v}" ] || { echo "!! $v is empty in $ENV" >&2; exit 1; }
done

echo "==> RCON on localhost:$RCON_PORT"
PROPS="$MC_DIR/server.properties"
set_prop() {
    if grep -q "^$1=" "$PROPS"; then
        sed -i "s|^$1=.*|$1=$2|" "$PROPS"
    else
        echo "$1=$2" >> "$PROPS"
    fi
}
set_prop enable-rcon true
set_prop rcon.port "$RCON_PORT"
set_prop rcon.password "$RCON_PASSWORD"
set_prop broadcast-rcon-to-ops false
chown amp:amp "$PROPS"
if command -v ufw >/dev/null && ufw status | grep -q active; then
    ufw deny "$RCON_PORT" >/dev/null
fi

echo "==> Repository"
restic cat config >/dev/null 2>&1 || restic init

echo "==> Timer"
cat > /etc/systemd/system/mms-backup.service <<'EOF'
[Unit]
Description=MMS Live restic backup
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/mms-backup
Nice=10
IOSchedulingClass=idle
EOF
cat > /etc/systemd/system/mms-backup.timer <<'EOF'
[Unit]
Description=MMS Live restic backup every 2 hours

[Timer]
OnCalendar=0/2:15
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now mms-backup.timer
systemctl list-timers mms-backup.timer --no-pager

echo
echo "Done. RCON takes effect at the next server restart."
echo "First backup by hand: systemctl start mms-backup && journalctl -u mms-backup -f"
