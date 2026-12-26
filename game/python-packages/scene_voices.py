"""Engine-free logic of the scene voices (wiki/Audio.md, "Scene voices").

Everything here is plain Python so it can be unit tested outside Ren'Py
(tools/test_scene_voices.py); game/scripts/voices.rpy does the playing.
Ren'Py 8.1 runs Python 3.9: no `match`, no `X | Y` annotations.
"""

import re
from typing import Collection, Dict, Iterable, List, Optional, Tuple, Union

# audio/voice/<profile>/<set>-NN.ogg, in the game or inside a mod folder.
# The set is "moan-heavy", "oral-soft" ... or a one-shot like "climax".
_VOICE_PATH = re.compile(r"(?:^|/)audio/voice/([a-z0-9_]+)/([a-z]+(?:-[a-z]+)?)-(\d{2,})\.ogg$")

# Seconds of silence between two clips of a running set. Starting values,
# tuned by ear; unknown intensities get the calmer range.
GAP_RANGES = {"soft": (2.5, 6.0), "heavy": (0.8, 3.0)}
# Kinds whose sound doesn't stop between clips get their own ranges: oral is
# one continuous act, and seconds of silence in it read as drop-outs
# (LO, 2026-11-14). Any other kind uses GAP_RANGES.
KIND_GAP_RANGES = {"oral": {"soft": (0.3, 1.2), "heavy": (0.1, 0.6)}}

# Each clip plays 0 to -4 dB under its mastered level, so a clip heard twice
# doesn't sound identical; never louder than mastered.
VOLUME_SPREAD_DB = 4.0


def parse_voice_path(path: str) -> Optional[Tuple[str, str, int]]:
    """(profile, set name, index) of a voice clip path, or None for anything else."""
    match = _VOICE_PATH.search(path.replace("\\", "/"))
    if match is None:
        return None
    return match.group(1), match.group(2), int(match.group(3))


def build_registry(paths: Iterable[str]) -> Dict[str, Dict[str, List[str]]]:
    """{profile: {set name: [paths]}} from every file Ren'Py knows. A mod's
    clips join the profile's set, ordered by their number like the base ones."""
    found = {}
    for path in paths:
        parsed = parse_voice_path(path)
        if parsed is None:
            continue
        profile, name, index = parsed
        found.setdefault(profile, {}).setdefault(name, []).append((index, path))
    return {profile: {name: [path for _, path in sorted(clips)] for name, clips in sets.items()}
            for profile, sets in found.items()}


def set_name(kind: str, intensity: Optional[str]) -> str:
    """'moan' + 'heavy' -> 'moan-heavy'; a one-shot has no intensity."""
    return kind if intensity is None else "%s-%s" % (kind, intensity)


class ShuffleBag:
    """Hands out every clip once before any repeats, and never the same clip
    twice in a row, not even across the seam between two rounds."""

    def __init__(self, items: List[str], rng):
        self._items = list(items)
        self._rng = rng
        self._round = []
        self._last = None

    def next(self) -> Optional[str]:
        if not self._items:
            return None     # a set whose files are gone: nothing to play
        if not self._round:
            self._round = list(self._items)
            self._rng.shuffle(self._round)
            # the round is served from the end
            if len(self._round) > 1 and self._round[-1] == self._last:
                swap = self._rng.randrange(len(self._round) - 1)
                self._round[-1], self._round[swap] = self._round[swap], self._round[-1]
        self._last = self._round.pop()
        return self._last


def pick_gap(intensity: str, rng, kind: Optional[str] = None) -> float:
    ranges = KIND_GAP_RANGES.get(kind, GAP_RANGES)
    low, high = ranges.get(intensity, ranges.get("soft", GAP_RANGES["soft"]))
    return rng.uniform(low, high)


def pick_relative_volume(rng) -> float:
    return 10 ** (-rng.uniform(0.0, VOLUME_SPREAD_DB) / 20)


def choose_profile(voice: Union[None, str, Tuple[str, str]], taken: Collection[str]) -> Tuple[Optional[str], bool]:
    """The profile a character speaks with, given the profiles other active
    voices already use: her primary, else her alternate. Returns
    (profile, collided); collided means she sounds like someone else on screen."""
    if voice is None:
        return None, False
    if isinstance(voice, str):
        return voice, voice in taken
    primary, alternate = voice
    if primary not in taken:
        return primary, False
    if alternate not in taken:
        return alternate, False
    return primary, True


def reconcile_actions(wanted: Dict[str, str], playing: Dict[str, str], idle: Collection[str],
                      muted: bool, skipping: bool) -> Tuple[List[str], List[str]]:
    """Which channels to stop and which to (re)build a queue for.

    wanted:  channel -> set signature the saved state asks for
    playing: channel -> set signature last queued on it
    idle:    channels with nothing playing

    After a load, rollback or hidden UI the channels and the state disagree;
    this brings them back together. While the Voices slider is muted the
    engine stops the channels itself (stop_on_mute) and while skipping
    nothing should pile up, so in both cases nothing is rebuilt."""
    stop = sorted(channel for channel in playing if channel not in wanted and channel not in idle)
    rebuild = []
    if not (muted or skipping):
        rebuild = sorted(channel for channel, signature in wanted.items()
                         if channel in idle or playing.get(channel) != signature)
    return stop, rebuild


# What the office sandbox (and any other sandbox) sounds like per position
# when its call passes no voice_map of its own. A handjob leaves her mouth
# free but gives her little to react to, so it stays quiet.
SANDBOX_VOICE_DEFAULTS = {
    "handjob": None,
    "blowjob": ("oral", "heavy"),
    "missionary": ("moan", "heavy"),
    "doggy": ("moan", "heavy"),
    "cowgirl": ("moan", "heavy"),
}


def sandbox_voice_for(position: str, voice_map: Optional[Dict[str, Optional[Tuple[str, str]]]]) -> Optional[Tuple[str, str]]:
    """(kind, intensity) for a sandbox position, or None for silence. The
    sandbox call's voice_map wins; positions it leaves out fall back to the
    defaults; a position nobody knows stays silent."""
    if voice_map is not None and position in voice_map:
        return voice_map[position]
    return SANDBOX_VOICE_DEFAULTS.get(position)
