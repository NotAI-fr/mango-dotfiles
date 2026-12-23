#!/usr/bin/env bash
# Checks music-queue (home/bin/.local/bin/music-queue): the second queue and
# the fresh shuffle in rmpc.
# Run from anywhere:  bash tests/music-queue-test.sh   (about 30 seconds)
#
# It starts its own silent mpd on a private socket with made-up songs, in a
# temporary home, so your music, queue and mpd are never touched. Needs mpd
# and ffmpeg; skips without them. Passing here does NOT prove it feels right
# in rmpc on the live desktop.

set -uo pipefail

repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
tool="$repo/home/bin/.local/bin/music-queue"
passes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }

check "script is executable" test -x "$tool"
config="$repo/home/rmpc/.config/rmpc/config.ron"
for action in album swap fresh; do
    check "rmpc has a key for $action" grep -q "music-queue\", \"$action\"" "$config"
done
check "login starts the listener" grep -qxF "exec_once=\$HOME/.local/bin/music-queue watch" \
    "$repo/home/mango/.config/mango/config.d/launch.conf"

if ! command -v mpd >/dev/null || ! command -v ffmpeg >/dev/null; then
    echo "SKIP: the rest needs mpd and ffmpeg"
    echo "$passes passed, $failures failed"
    exit $((failures > 0))
fi

work=$(mktemp -d)
pids=()
trap 'kill "${pids[@]}" 2>/dev/null; wait 2>/dev/null; rm -rf "$work"' EXIT
export HOME="$work/home" MPD_HOST="$work/socket"
unset PID MPD_PORT
mkdir -p "$HOME" "$work/playlists" "$work/music/Mix"
state="$HOME/.local/state/music-queue.json"

# song FILE SECONDS ALBUM TRACK
song() {
    mkdir -p "$(dirname "$work/music/$1")"
    ffmpeg -nostdin -loglevel error -f lavfi -i "sine=duration=$2" -metadata title="$1" \
        -metadata album="$3" -metadata artist=Someone -metadata track="$4" "$work/music/$1"
}
# File names run against the track numbers, and one has quotes and an accent.
song 'Some "Album" é/b.flac' 2 'Some "Album" é' 1
song 'Some "Album" é/a.flac' 2 'Some "Album" é' 2
song 'Other/1.flac' 30 Same 1
song 'Else/1.flac' 30 Same 1
for n in 01 02 03 04 05 06 07 08; do song "Mix/$n.flac" 30 "" "$n"; done

cat >"$work/mpd.conf" <<CONF
music_directory "$work/music"
playlist_directory "$work/playlists"
db_file "$work/database"
sticker_file "$work/stickers"
log_file "$work/mpd.log"
bind_to_address "$work/socket"
audio_output {
    type "null"
    name "silent"
}
CONF
mpd --no-daemon "$work/mpd.conf" >"$work/mpd.out" 2>&1 &
pids+=($!)
for _ in {1..50}; do [[ -S $MPD_HOST ]] && break; sleep 0.1; done
[[ -S $MPD_HOST ]] || { echo "FAIL: mpd did not start"; cat "$work/mpd.out"; exit 1; }

# mpd_say LINE...: send lines to mpd and print what it answers.
mpd_say() {
    python3 - "$@" <<'PY'
import os, socket, sys
s = socket.socket(socket.AF_UNIX)
s.connect(os.environ["MPD_HOST"])
f = s.makefile("rw", encoding="utf-8", newline="\n")
f.readline()
for line in sys.argv[1:]:
    f.write(line + "\n")
    f.flush()
    while (answer := f.readline().rstrip("\n")) != "OK":
        print(answer)
        if not answer or answer.startswith("ACK"):
            break
PY
}
queue() { mpd_say playlistinfo | sed -n 's/^file: //p'; }
status() { mpd_say status | sed -n "s/^$1: //p"; }
playing() { mpd_say currentsong | sed -n 's/^file: //p'; }
last_played() { mpd_say 'sticker find song "" lastPlayed' | sed -n 's/^file: //p'; }
is() { [[ $1 == "$2" ]] || { echo "  got: $1"; echo "  wanted: $2"; return 1; }; }
wait_for() { # wait_for SECONDS FUNCTION WANTED
    for ((i = 0; i < $1 * 10; i++)); do [[ $("$2") == "$3" ]] && return 0; sleep 0.1; done
    return 1
}

mpd_say 'update' >/dev/null
for _ in {1..50}; do [[ $(mpd_say stats | sed -n 's/^songs: //p') == 12 ]] && break; sleep 0.1; done
"$tool" watch 2>"$work/watch.log" &
pids+=($!)
album=$'Some "Album" é/b.flac\nSome "Album" é/a.flac'

# -- 1. set aside, play the album, come back by itself -----------------------
mpd_say 'add "Mix"' 'shuffle' 'repeat 1' 'consume 1' 'consume 0' 'play 3' 'seekcur 12' >/dev/null
before=$(queue)
at=$(playing)
SELECTED_SONGS=$'Some "Album" é/b.flac' "$tool" album >"$work/out"
mpd_say 'add "Some \"Album\" é/a.flac"' >/dev/null # a song he adds to the album queue
check "b on one song queues its whole album in track order" is "$(queue | head -2)" "$album"
check "the album starts at its first song" is "$(playing)" 'Some "Album" é/b.flac'
check "repeat is off for the album" is "$(status repeat)" 0
check "it says how to go back" grep -q "B goes back" "$work/out"
check "the queue is set aside in a file" test -s "$state"
check "the album ends and the shuffle comes back" wait_for 10 playing "$at"
check "the shuffle has its old order" is "$(queue)" "$before"
check "repeat is back on" is "$(status repeat)" 1
elapsed=$(status elapsed)
check "it goes on where it was (12 s), not from the start: $elapsed" test "${elapsed%.*}" -ge 11 -a "${elapsed%.*}" -le 15
"$tool" swap >/dev/null
check "B brings the finished album back, with the song added to it" is "$(queue)" "$album"$'\nSome "Album" é/a.flac'
check "from its first song" is "$(playing) $(status song)" 'Some "Album" é/b.flac 0'
"$tool" swap >/dev/null
check "and B goes to the shuffle again" is "$(queue)" "$before"
rm -f "$state"
check "both album songs count as heard" is "$(last_played | sort)" "$(sort <<<"$album")"

# -- 2. switching by hand ----------------------------------------------------
"$tool" swap >"$work/out"
check "B with nothing aside changes nothing" is "$(queue)" "$before"
check "B with nothing aside says so" grep -q "No other queue" "$work/out"
SELECTED_SONGS=$'Other/1.flac\nElse/1.flac' "$tool" album >/dev/null
check "several songs are played as they are" is "$(queue)" $'Other/1.flac\nElse/1.flac'
mpd_say 'play 1' 'seekcur 20' >/dev/null
"$tool" swap >/dev/null
check "B goes back to the shuffle" is "$(queue)" "$before"
"$tool" swap >/dev/null
check "B again goes back to the album" is "$(queue)" $'Other/1.flac\nElse/1.flac'
check "at the song it was on" is "$(playing)" Else/1.flac
elapsed=$(status elapsed)
check "and the second it was at (20 s): $elapsed" test "${elapsed%.*}" -ge 19 -a "${elapsed%.*}" -le 23
SELECTED_SONGS='Other/1.flac' "$tool" album >/dev/null
check "same album name in another folder is not mixed in" is "$(queue)" Other/1.flac
mpd_say stop >/dev/null
sleep 0.5
check "pressing stop does not bring the shuffle back" is "$(queue)" Other/1.flac
mpd_say clear >/dev/null
sleep 0.5
check "clearing the queue does not either" is "$(queue)" ""
"$tool" swap >/dev/null
check "a second album did not replace the shuffle set aside" is "$(queue)" "$before"

# rmpc hands over "Mix 2/..." too when the folder is "Mix".
SELECTED_SONGS=$'Other/1.flac\nOther (Deluxe)/1.flac\nOther.flac' "$tool" album >/dev/null
check "a folder with a longer name is not mixed in" is "$(queue)" Other/1.flac
SELECTED_SONGS=$'Mix/01.flac\nMix/02.flac' "$tool" album >/dev/null
check "a folder's own songs all stay" is "$(queue)" $'Mix/01.flac\nMix/02.flac'

# A new queue made while the old one is aside is the one to come back to.
rm -f "$state"
SELECTED_SONGS='Other/1.flac' "$tool" album >/dev/null
mpd_say clear 'add "Mix/01.flac"' 'add "Mix/02.flac"' 'play 0' >/dev/null
SELECTED_SONGS='Else/1.flac' "$tool" album >/dev/null
"$tool" swap >/dev/null
check "the newest queue is the one set aside" is "$(queue)" $'Mix/01.flac\nMix/02.flac'

# A song deleted while the queue was aside.
rm -f "$state"
mpd_say clear 'add "Mix"' 'play 5' >/dev/null
SELECTED_SONGS='Else/1.flac' "$tool" album >/dev/null
sed -i 's|"Mix/02.flac"|"Mix/gone.flac"|' "$state"
"$tool" swap >/dev/null
check "a deleted song is left out" is "$(queue | wc -l)" 7
check "and the right song still plays" is "$(playing)" Mix/06.flac

# -- 3. the fresh shuffle ----------------------------------------------------
rm -f "$state"
for n in 01 02 03 04 05 06; do mpd_say "sticker set song \"Mix/$n.flac\" lastPlayed 100$n" >/dev/null; done
mpd_say clear 'add "Mix"' 'random 1' 'play 2' >/dev/null
"$tool" fresh >/dev/null
check "the playing song keeps playing, now first" is "$(queue | head -1) $(playing)" "Mix/03.flac Mix/03.flac"
check "never heard songs come next" is "$(queue | sed -n 2,3p | sort | xargs)" "Mix/07.flac Mix/08.flac"
check "no song is lost" is "$(queue | sort | wc -l)" 8
check "random mode is off" is "$(status random)" 0
check "the last heard one is last" is "$(queue | tail -1)" Mix/06.flac
mpd_say next >/dev/null
sleep 0.5
check "a skipped song does not count as heard" is "$(mpd_say 'sticker get song "Mix/03.flac" lastPlayed')" "sticker: lastPlayed=10003"
mpd_say stop clear >/dev/null
check "an empty queue is fine" "$tool" fresh

check "a second listener ends at once" timeout 2 "$tool" watch
check "the listener wrote no errors" not test -s "$work/watch.log"
check "a wrong word prints the usage" grep -q usage <("$tool" nonsense 2>&1)
kill "${pids[0]}"
wait "${pids[0]}" 2>/dev/null
check "without mpd it says so" grep -q "music-queue: mpd" <("$tool" swap 2>&1)

echo "$passes passed, $failures failed"
exit $((failures > 0))
