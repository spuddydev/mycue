"""Now playing: the track, and play/pause and next buttons. The player here is a stub that only
keeps state; the comments say where a real one would go.

uv run python examples/now_playing.py
"""

import mycue as mc

TRACKS = [
    ("Teardrop", "Massive Attack", 330),
    ("Windowlicker", "Aphex Twin", 367),
    ("Roygbiv", "Boards of Canada", 151),
]


class Player:
    """A stand-in for a real player. On macOS, each method could run osascript instead:
    subprocess.run(["osascript", "-e", 'tell application "Music" to playpause'], check=True)
    and now() could ask it for the current track, name and artist, as a source with @ui.every."""

    def __init__(self):
        self.track, self.playing = 0, False

    def now(self) -> tuple[str, str, int]:
        return TRACKS[self.track]

    def play_pause(self) -> None:
        self.playing = not self.playing

    def next(self) -> None:
        self.track = (self.track + 1) % len(TRACKS)


def build(player: Player | None = None) -> mc.Display:
    ui = mc.Display()
    player = player or Player()

    with ui.tab("music", lambda: "playing" if player.playing else "paused"):
        ui.stat("NOW PLAYING", lambda: player.now()[0], size=2.0,
                tone=lambda: "good" if player.playing else "dim")  # fmt: skip
        ui.stat("ARTIST", lambda: player.now()[1], size=1.5)
        # music controls run on one tap: nothing here is worth confirming
        ui.button("PLAY", player.play_pause, confirm=False, text="toggle")
        ui.button("NEXT", player.next, confirm=False, text="skip")
    return ui


if __name__ == "__main__":
    build().run(exit=True)
