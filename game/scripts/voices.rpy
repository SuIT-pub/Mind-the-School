################################################################################
# Scene voices: moans, oral sounds, climax and gasp in scenes (wiki/Audio.md,
# "Scene voices"). The logic that needs no engine lives in
# game/python-packages/scene_voices.py and is unit tested there.
#
# A running voice is a queue on its own channel: clip, <silence>, clip, ...
# drawn from a shuffle bag. _voice_tick keeps the queue topped up and brings
# channels back in line with voice_state after a load, a rollback or a
# hidden UI.
################################################################################

init -5 python:
    import random as _voice_random
    import time as _voice_clock
    from scene_voices import (ShuffleBag, build_registry, choose_profile, pick_gap,
        pick_relative_volume, reconcile_actions, sandbox_voice_for, set_name,
        SANDBOX_VOICE_DEFAULTS)

    # Not Ren'Py's "voice" channel: that one stops on every dialogue line.
    # These only share its mixer, so the Voices slider covers them.
    VOICE_CHANNELS = ("scene_voice_1", "scene_voice_2", "scene_voice_3")
    for _voice_channel in VOICE_CHANNELS:
        renpy.music.register_channel(_voice_channel, mixer = "voice", loop = False, stop_on_mute = True)

    # clip + silence pairs queued at once, and the depth below which the tick
    # adds more
    VOICE_QUEUE_PAIRS = 3
    VOICE_TOPUP_BELOW = 2
    VOICE_TICK = 0.25
    # a channel just given a queue can read as "not playing" while the audio
    # thread opens the file; the tick doesn't treat it as idle before this
    VOICE_START_GRACE = 1.0
    # switching set: the current clip fades out, the new set starts after a
    # short breath, so it reads as the same woman going on
    VOICE_SWITCH_FADE = 0.3
    VOICE_SWITCH_GAP = (0.3, 1.0)
    # a second voice joining doesn't open in unison with the first
    VOICE_JOIN_GAP = (1.0, 2.0)
    # after a climax or gasp the running set picks up again after this
    VOICE_ONESHOT_RESUME = (1.0, 2.0)

    _voice_rng = _voice_random.Random()

    class _VoiceRuntime(NoRollback):
        """What each channel was actually given. Not saved and not rolled
        back, but an init-time object, so it survives a load as it was: never
        trust it over the channels themselves (the tick checks is_playing)."""

        def __init__(self):
            self.signatures = {}    # channel -> "profile/set" last queued
            self.bags = {}          # channel -> ShuffleBag
            self.touched = {}       # channel -> time of the last queue/stop
            self.oneshots = {}      # person key -> channel of a lone one-shot
            self.missing = set()    # signatures already logged as having no files
            # set while un-hiding the UI replays the statements since the last
            # click: a climax in there already played once
            self.replaying = False
            self.last_tick = 0.0

    _voice_runtime = _VoiceRuntime()

    voice_registry = {}

init 2 python:
    # after the mods are loaded, so their audio/voice/<profile>/ folders count
    voice_registry = build_registry(renpy.list_files())

# person key -> {"profile", "kind", "intensity", "volume", "channel"}
default voice_state = {}

init -5 python:
    def _voice_key(person) -> str:
        return person.get_name()

    def _voice_signature(entry: dict) -> str:
        return entry["profile"] + "/" + set_name(entry["kind"], entry["intensity"])

    def _voice_clips(profile: str, name: str) -> list:
        return voice_registry.get(profile, {}).get(name, [])

    def _voice_muted() -> bool:
        return bool(_preferences.mute.get("voice", False)) or _preferences.get_volume("voice") == 0

    def _voice_skipping() -> bool:
        return bool(config.skipping)

    def _voice_touch(channel: str):
        _voice_runtime.touched[channel] = _voice_clock.time()

    def _voice_queue_pairs(channel: str, entry: dict, pairs: int):
        bag = _voice_runtime.bags[channel]
        for _ in range(pairs):
            clip = bag.next()
            if clip is None:
                return
            renpy.music.queue([clip], channel = channel, clear_queue = False,
                relative_volume = pick_relative_volume(_voice_rng) * entry["volume"])
            renpy.music.queue(["<silence %.2f>" % pick_gap(entry["intensity"], _voice_rng, entry["kind"])],
                channel = channel, clear_queue = False)
        _voice_touch(channel)

    def _voice_start_queue(channel: str, entry: dict, first_gap: float):
        """Give the channel a fresh queue of the entry's set, after first_gap
        seconds of silence. Whatever the channel still plays fades on its own
        (the caller stopped it) before the queue starts."""
        signature = _voice_signature(entry)
        if not _voice_clips(entry["profile"], set_name(entry["kind"], entry["intensity"])):
            # a saved voice whose files are gone (a renamed set, a removed mod)
            if signature not in _voice_runtime.missing:
                _voice_runtime.missing.add(signature)
                log("Voice '{}' has no files any more; it stays silent".format(signature),
                    log_type = "warning", category = "audio")
            return
        if _voice_runtime.signatures.get(channel) != signature or channel not in _voice_runtime.bags:
            _voice_runtime.bags[channel] = ShuffleBag(_voice_clips(entry["profile"], set_name(entry["kind"], entry["intensity"])), _voice_rng)
        _voice_runtime.signatures[channel] = signature
        if first_gap > 0:
            renpy.music.queue(["<silence %.2f>" % first_gap], channel = channel, clear_queue = False)
        _voice_queue_pairs(channel, entry, VOICE_QUEUE_PAIRS)

    def _voice_free_channel():
        used = {entry["channel"] for entry in voice_state.values()}
        for channel in VOICE_CHANNELS:
            if channel not in used and not renpy.music.is_playing(channel):
                return channel
        for channel in VOICE_CHANNELS:
            if channel not in used:
                return channel
        return None

    def _voice_profile_for(person, key: str):
        """The profile this person speaks with now: the one she already uses,
        else her primary or alternate (whichever nobody else on screen uses)."""
        if key in voice_state:
            return voice_state[key]["profile"]
        taken = [entry["profile"] for other, entry in voice_state.items() if other != key]
        profile, collided = choose_profile(getattr(person, "voice", None), taken)
        if collided:
            log("{} sounds like another voice in this scene: profile '{}' and her alternate are both in use".format(key, profile),
                log_type = "warning", category = "audio")
        return profile

    def start_voice(person, kind: str, intensity: str, volume: float = 1.0):
        """
        Starts a person's voice in a scene, or switches it. It keeps going
        across lines, pauses and videos until stop_voice or end_event.

        ### Parameters:
        1. person: Person
            - Who makes the sound. A person without a voice profile (the
                Headmaster, anyone not assigned yet) stays silent.
        2. kind: str
            - "moan", "oral", or any kind a profile has files for.
        3. intensity: str
            - "soft" or "heavy" (sets audio/voice/<profile>/<kind>-<intensity>-NN.ogg).
        4. volume: float (default 1.0)
            - 0.0-1.0, on top of the Voices slider.
        """

        if person is None:
            return
        key = _voice_key(person)
        existing = voice_state.get(key)
        if existing is not None and existing["kind"] == kind and existing["intensity"] == intensity:
            existing["volume"] = volume
            return

        profile = _voice_profile_for(person, key)
        if profile is None:
            return
        if not _voice_clips(profile, set_name(kind, intensity)):
            log("No voice clips for {} in profile '{}' (audio/voice/{}/{}-NN.ogg)".format(set_name(kind, intensity), profile, profile, set_name(kind, intensity)),
                log_type = "warning", category = "audio")
            return

        channel = existing["channel"] if existing is not None else _voice_free_channel()
        if channel is None:
            log("No free voice channel for {}: {} voices already run".format(key, len(VOICE_CHANNELS)),
                log_type = "warning", category = "audio")
            return

        entry = {"profile": profile, "kind": kind, "intensity": intensity, "volume": volume, "channel": channel}
        others_running = any(other != key for other in voice_state)
        voice_state[key] = entry

        if _voice_muted() or _voice_skipping():
            return      # the tick builds the queue once sound is wanted again
        # the same set already sounding on this channel (a hidden-UI replay
        # re-running this line): leave it alone
        if _voice_runtime.signatures.get(channel) == _voice_signature(entry) and renpy.music.is_playing(channel):
            return

        if existing is not None:
            renpy.music.stop(channel = channel, fadeout = VOICE_SWITCH_FADE)
            gap = _voice_rng.uniform(*VOICE_SWITCH_GAP)
        else:
            renpy.music.stop(channel = channel, fadeout = 0.1)
            gap = _voice_rng.uniform(*VOICE_JOIN_GAP) if others_running else 0.0
        _voice_start_queue(channel, entry, gap)

    def stop_voice(person = None, fadeout: float = 1.0):
        """
        Stops one person's voice, or every voice when person is None.
        end_event does the latter for every scene.
        """

        if person is None:
            voice_state.clear()
            _voice_runtime.oneshots.clear()
            channels = VOICE_CHANNELS
        else:
            key = _voice_key(person)
            entry = voice_state.pop(key, None)
            channels = [entry["channel"]] if entry is not None else []
            # a one-shot she played without a running set (stop right after a
            # lone climax, e.g. when she passes out)
            if key in _voice_runtime.oneshots:
                channels.append(_voice_runtime.oneshots.pop(key))
            if not channels:
                return
        for channel in channels:
            renpy.music.stop(channel = channel, fadeout = fadeout)
            _voice_runtime.signatures.pop(channel, None)
            _voice_runtime.bags.pop(channel, None)
            _voice_touch(channel)

    def play_voice(person, oneshot: str, volume: float = 1.0):
        """
        Plays one hand-placed sound: "climax" or "gasp" (audio/voice/<profile>/<oneshot>-NN.ogg).
        A running set pauses for it and picks up again after a breath.
        Nothing plays while the player skips.
        """

        if person is None or _voice_skipping() or _voice_runtime.replaying:
            return
        key = _voice_key(person)
        profile = _voice_profile_for(person, key)
        if profile is None:
            return
        clips = _voice_clips(profile, oneshot)
        if not clips:
            log("No '{}' clips in voice profile '{}'".format(oneshot, profile), log_type = "warning", category = "audio")
            return

        entry = voice_state.get(key)
        channel = entry["channel"] if entry is not None else _voice_free_channel()
        if channel is None:
            log("No free voice channel for {}'s {}".format(key, oneshot), log_type = "warning", category = "audio")
            return

        renpy.music.stop(channel = channel, fadeout = 0.1)
        renpy.music.queue([_voice_rng.choice(clips)], channel = channel, clear_queue = False, relative_volume = volume)
        _voice_touch(channel)
        if entry is not None:
            _voice_start_queue(channel, entry, _voice_rng.uniform(*VOICE_ONESHOT_RESUME))
        else:
            # a lone one-shot is no running set: the tick must not stop it,
            # but stop_voice(person) must find it
            _voice_runtime.signatures.pop(channel, None)
            _voice_runtime.oneshots[key] = channel

    def _voice_tick():
        # the first interaction after an un-hide ends its replay
        _voice_runtime.replaying = False
        now = _voice_clock.time()
        if now - _voice_runtime.last_tick < VOICE_TICK:
            return
        _voice_runtime.last_tick = now

        by_channel = {entry["channel"]: entry for entry in voice_state.values()}
        wanted = {channel: _voice_signature(entry) for channel, entry in by_channel.items()}
        idle = [channel for channel in VOICE_CHANNELS
                if not renpy.music.is_playing(channel)
                and now - _voice_runtime.touched.get(channel, 0.0) >= VOICE_START_GRACE]
        muted, skipping = _voice_muted(), _voice_skipping()
        stop, rebuild = reconcile_actions(wanted, dict(_voice_runtime.signatures), idle, muted, skipping)

        for channel in stop:
            renpy.music.stop(channel = channel, fadeout = 0.5)
            _voice_runtime.signatures.pop(channel, None)
            _voice_runtime.bags.pop(channel, None)
            _voice_touch(channel)
        for channel in rebuild:
            renpy.music.stop(channel = channel, fadeout = 0.0 if channel in idle else VOICE_SWITCH_FADE)
            _voice_start_queue(channel, by_channel[channel], _voice_rng.uniform(*VOICE_SWITCH_GAP))

        if muted or skipping:
            return
        for channel, entry in by_channel.items():
            if channel in rebuild or channel in idle:
                continue
            if len(renpy.audio.audio.get_channel(channel).queue) < VOICE_TOPUP_BELOW * 2:
                _voice_queue_pairs(channel, entry, 1)

    config.periodic_callbacks.append(_voice_tick)
