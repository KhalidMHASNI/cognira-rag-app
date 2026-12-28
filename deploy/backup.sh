#!/bin/sh
# Every day: the database and the uploaded files. The search index is rebuilt with "reindex".
# shortcut: every backup holds all files, switch to restic when they outgrow the disk
set -eu
umask 077
export PGHOST=postgres PGUSER=cognira PGDATABASE=cognira

backup() {
	stamp=$(date +%Y-%m-%d_%H%M)
	# .part first, so an interrupted backup is never mistaken for a good one
	pg_dump -Fc -f "/backups/$stamp.dump.part" &&
		tar -czf "/backups/$stamp.uploads.tar.gz.part" -C /uploads . &&
		mv "/backups/$stamp.uploads.tar.gz.part" "/backups/$stamp.uploads.tar.gz" &&
		mv "/backups/$stamp.dump.part" "/backups/$stamp.dump" || return 1
	echo "Backup $stamp saved"
	# only after a success, so old backups survive when new ones fail
	find /backups -type f \( -name '*.dump*' -o -name '*.uploads.tar.gz*' \) \
		-mtime "+$((BACKUP_KEEP_DAYS - 1))" -delete
}

if [ "${1:-}" = now ]; then
	backup
	exit
fi
while true; do
	if backup; then sleep 86400; else
		echo "BACKUP FAILED, next try in one hour" >&2
		sleep 3600
	fi
done
