#!/bin/sh
# scripts/import/run.sh <folder with the listings> <retrokit checkout> <YYYY-MM-DD>: makes sets/all-*.json, extras/all.json and v1
set -e
cd "$(dirname "$0")/../.."
python3 -I scripts/import/lists.py "$1" "$2" --write
rm -f extras/all.json # its games may have changed; it is made again below
node scripts/build.js --date "$3" > /dev/null
python3 -I scripts/import/extras.py "$1" "$2" --write
node scripts/build.js --date "$3" > /dev/null
node scripts/build.js --check
