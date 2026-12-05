# MMS Live backups with restic

Every 2 hours (at :15) a restic snapshot of the server folder goes to RustFS. Each snapshot
stores only the chunks that changed since the last one, but any snapshot restores
as a full server folder.

Mods, libraries, logs and caches are left out (see `excludes.txt`); packwiz puts them back.

## Setup on the AMP LXC

1. In RustFS, create the bucket `mmsbackups-restic` and an access key for it.
2. Copy this folder to the LXC, then run `sudo ./install.sh`. It writes
   `/etc/mms-backup.env` and stops.
3. Fill in the S3 keys and `RESTIC_PASSWORD` in `/etc/mms-backup.env`. Keep a copy of the
   password outside the server: without it no backup can be read.
4. Run `sudo ./install.sh` again. It installs restic, turns on RCON (localhost only),
   initialises the repository and starts the timer.
5. Restart the server from AMP so RCON comes up, then take the first snapshot:
   `systemctl start mms-backup && journalctl -u mms-backup -f`
6. In AMP, set its own scheduled backups to weekly, or turn them off.

If AMP rewrites `server.properties` and RCON goes off, backups still run but without
pausing saves. Check with `mms-rcon list`.

## Restore

```
sudo mms-restore list
sudo mms-restore <snapshot-id>   # or: latest
```

This stops the instance, snapshots the current state under the tag `pre-restore`,
replaces the server folder with the chosen snapshot and starts the instance again.
To get back one file only, use `restic restore <id> --target /tmp/x --include <path>`.
