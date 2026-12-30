#!/bin/sh
# File managers may start scripts without a visible terminal.
if [ ! -t 1 ] && [ -n "$DISPLAY$WAYLAND_DISPLAY" ] && [ "$1" != --terminal ]; then
    for term in x-terminal-emulator gnome-terminal konsole xterm; do
        command -v "$term" >/dev/null 2>&1 || continue
        case "$term" in
            gnome-terminal) exec "$term" -- sh "$0" --terminal ;;
            *) exec "$term" -e sh "$0" --terminal ;;
        esac
    done
fi

fail() {
    printf '%s\n' "$1" >&2
    if [ -t 0 ]; then
        printf 'Press Enter to close. '
        read -r reply
    fi
    exit 1
}

CDPATH='' cd -P "$(dirname "$0")" || fail 'Cannot open the Profile Curator folder.'
[ -f curator.py ] && [ -f editorial.py ] && [ -f grouping.py ] && [ -f copy.json ] || fail 'Keep Start.sh beside curator.py, editorial.py, grouping.py and copy.json.'
python3 -I -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null ||
    fail 'Install Python 3.10 or newer with your Linux software manager, then run Start.sh again.'

printf '%s\n' 'Profile Curator | Review public GitHub projects' \
    'Keep this window open. If the browser does not open, copy the link below.' \
    'Select End review in the browser to finish. Nothing is published.'
python3 -B curator.py --open || fail 'Review stopped. Check the message above. If GitHub is unavailable, retry later.'
