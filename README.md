# archive-pruner

Archive directories fill up fast when a cron job dumps an ssh config
snapshot every night. This tool deletes snapshots older than a cutoff while
always keeping the newest N files, so a rollback copy is never more than one
command away.

## What it does

- walks the given directory and picks up `*.tar.gz`, `*.tgz`, `*.tar` and `*.zip`
- protects the newest `--keep` archives no matter how old they are
- deletes anything else whose mtime is older than `--older-than`
- accepts durations in `s`, `m`, `h`, `d` and `w` units
- `--dry-run` prints the same report without unlinking anything
- symlinks and subdirectories are ignored on purpose

## Usage

    python src/archive_pruner.py ~/backups/ssh --older-than 30d --keep 3 --dry-run

Sample output:

    scanned 12 archive(s), matched 4
    would remove /home/me/backups/ssh/configs-2023-11-02.tar.gz (18432 bytes)
    dry run, nothing was deleted

Drop `--dry-run` when the list looks right. `--json` prints the same report
for cron logs or a small wrapper script.

## Edge cases worth knowing

- a missing directory exits with status 2 and a one-line error
- `--keep 0` is allowed but refuses negative numbers
- files with the same mtime are ordered by path so runs stay predictable
- deletion is plain `unlink`, there is no trash folder

## Tests

    python -m unittest discover -s tests

Pure stdlib, so there is nothing to install first. The tests build throwaway
directories under the system temp path and never touch real backups.
