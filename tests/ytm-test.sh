#!/usr/bin/env bash
# shellcheck disable=SC2016  # fakes are single-quoted code
# Checks the `ytm` command (home/bin/.local/bin/ytm) in a throwaway home.
# Run from anywhere:  bash tests/ytm-test.sh
#
# YouTube Music, the lyrics site, yt-dlp, fzf and rmpc are fakes; ffmpeg and
# mutagen (python-mutagen) are real, so real .opus files are written and read.
# Passing here does NOT prove that YouTube lets yt-dlp download, or that
# lrclib.net has the lyrics.

set -uo pipefail

ytm=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)/home/bin/.local/bin/ytm
python3 -c 'import mutagen' 2>/dev/null || { echo "skipped: python-mutagen is not installed"; exit 0; }
command -v ffmpeg >/dev/null || { echo "skipped: ffmpeg is not installed"; exit 0; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
passes=0
failures=0
check() {
    local message=$1
    shift
    if "$@"; then passes=$((passes + 1)); else failures=$((failures + 1)); echo "FAIL: $message"; fi
}
not() { ! "$@"; }
said() { grep -qF -- "$1" "$work/out"; }
logged() { grep -qF -- "$1" "$FAKE_LOG"; }

mkdir -p "$work/fakes/py" "$work/home/Music"
fake() { printf '#!/usr/bin/env bash\n%s\n' "$2" >"$work/fakes/$1"; chmod +x "$work/fakes/$1"; }
export HOME="$work/home" FAKE_LOG="$work/log" PYTHONPATH="$work/fakes/py" PATH="$work/fakes:$PATH"
export PYTHONDONTWRITEBYTECODE=1

ffmpeg -v error -f lavfi -i sine=d=1 -c:a libopus -metadata title="Messy (Official Video)" "$work/sound.opus"
export SOUND="$work/sound.opus"

cat >"$work/fakes/py/ytmusicapi.py" <<'PY'
import os
def song(id, title, artists, album, seconds):
    return {"videoId": id, "title": title, "artists": [{"name": a} for a in artists],
            "album": {"name": album}, "duration_seconds": seconds, "thumbnails": []}
class YTMusic:
    def search(self, words, filter, limit):
        if words == "offline":
            raise OSError("no internet")
        if words == "nothing":
            return []
        return [song("id-synced", "Song/One: ?", ["Ann", "Bob"], "First", 200),
                song("id-plain", "Two", ["Ann"], "First", 100),
                song("id-other", "Three", ["Ann"], "Single", 100),
                song("id-broken", "Four", ["Ann"], "First", 100),
                {"videoId": None, "title": "No id", "artists": []}]
PY
# Every web request of ytm goes through urllib: answer the lyrics ones here.
cat >"$work/fakes/py/sitecustomize.py" <<'PY'
import io, json, urllib.error, urllib.parse, urllib.request
def fake(request, timeout=None):
    url = urllib.parse.urlsplit(request.full_url)
    q = dict(urllib.parse.parse_qsl(url.query))
    title = q["track_name"]
    if url.path.endswith("/get"):
        if title == "Song/One: ?":
            return io.BytesIO(json.dumps({"syncedLyrics": "[00:01.00] la"}).encode())
        raise urllib.error.HTTPError(request.full_url, 404, "no", {}, None)
    found = {"Two": [{"duration": 100, "plainLyrics": "la", "syncedLyrics": None},
                     {"duration": 160, "syncedLyrics": "[00:01.00] wrong version"}],
             "Three": [{"duration": 101, "syncedLyrics": "[00:01.00] other album"}]}
    return io.BytesIO(json.dumps(found.get(title, [])).encode())
urllib.request.urlopen = fake
PY
# Picks the lines matching $PICK, after saving what it was shown.
fake fzf 'cat >"'"$work"'/list"; grep -E -- "$PICK" "'"$work"'/list" || exit 130'
fake yt-dlp '
echo "yt-dlp $*" >>"$FAKE_LOG"
[[ $* == *id-broken* ]] && { echo "$YT_ERROR" >&2; exit 1; }
while [[ $1 != -o ]]; do shift; done
cp "$SOUND" "${2/%.%(ext)s/.opus}"'
fake rmpc 'echo "rmpc $*" >>"$FAKE_LOG"'

fake vpn 'echo "$VPN"'
export YT_ERROR="ERROR: Video unavailable" VPN=off

run() { : >"$FAKE_LOG"; printf '%s' "${INPUT:-}" | "$ytm" "$@" >"$work/out" 2>&1; }
tag() { python3 -c 'import sys; from mutagen.oggopus import OggOpus
print("|".join(OggOpus(sys.argv[1]).get(sys.argv[2], [])))' "$1" "$2"; }

yt="$HOME/Music/YouTube"
one="$yt/Ann - Song_One_ _ [id-synced].opus"

PICK='Song/One' run some words
check "saves under a name FAT accepts" test -f "$one"
check "clean title" test "$(tag "$one" title)" = "Song/One: ?"
check "one artist, the rest kept aside" test "$(tag "$one" artist)|$(tag "$one" artists)" = "Ann|Ann|Bob"
check "album" test "$(tag "$one" album)" = "First"
check "lyrics beside the song" grep -q "la" "${one%.opus}.lrc"
check "mpd reads the file before it is queued" test "$(grep rmpc "$FAKE_LOG")" = \
"rmpc update --wait YouTube/${one##*/}
rmpc add YouTube/${one##*/}"
check "nothing half-done is left" test -z "$(find "$yt" -name '*.part')"
check "results without an id are hidden" not grep -q "No id" "$work/list"

PICK='Song/One' run again
check "a saved song is marked" grep -q "✓ Song/One" "$work/list"
check "a saved song is not downloaded again" not logged "yt-dlp"
check "but is queued again" logged "rmpc add"

PICK='Two|Three' run several
check "marked songs are all queued" test "$(grep -c "rmpc add" "$FAKE_LOG")" -eq 2
check "plain or wrong-length lyrics are not used" test ! -e "$yt/Ann - Two [id-plain].lrc"
check "says so" said "no synced lyrics"
check "lyrics from another album are used when the length fits" grep -q "other album" "$yt/Ann - Three [id-other].lrc"

PICK='Four' run broken
check "a failed download shows yt-dlp's reason" said "Video unavailable"
check "a failed download queues nothing" not logged "rmpc"
check "a failed download leaves no file" test -z "$(find "$yt" -name '*id-broken*')"

export YT_ERROR="ERROR: Sign in to confirm you’re not a bot. Use --cookies"
PICK='Four' run bot
check "bot check without a VPN: wait or change network" said "try another network"
check "bot check: yt-dlp's cookie advice is left out" not said "cookies"
VPN=on PICK='Four' run bot
check "bot check with the VPN on: says to turn it off" said "vpn off"

PICK='ESC' run esc
check "Esc adds nothing" not logged "rmpc"
INPUT=$'nothing\noffline\n\n' PICK=x run
check "says when nothing is found" said "Nothing found."
check "says when the search fails" said "no internet"

echo "$passes passed, $failures failed"
((failures == 0))
