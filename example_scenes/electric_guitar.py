"""Two electric instruments using the same lessons as the acoustic guitar."""

from example_scenes.acoustic_guitar import AcousticChanges, AcousticToDiagram
from manim import ElectricGuitar


class ElectricToDiagram(AcousticToDiagram):
    """Double cutaway and a bridge humbucker, then a live vector board."""

    guitar_type = ElectricGuitar


class ElectricChanges(AcousticChanges):
    """Single cutaway with a rounder neck pickup and a fretting hand close-up."""

    guitar_type = ElectricGuitar

    def __init__(self, *args, player_config=None, **kwargs):
        style = {
            "body": "single",
            "headstock": "split",
            "pickups": "HH",
            "selector": min(1, len((player_config or {}).get("pickups", "HH")) - 1),
            "top": "#863F48",
            "sides": "#421F2D",
            "binding": "#D9AF7D",
            "knobs": 2,
            "pickguard": None,
            "frets": 24,
            "drive": 0.2,
            "volume": 0.46,
            "inlays": "blocks",
            **(player_config or {}),
        }
        super().__init__(*args, player_config=style, **kwargs)
