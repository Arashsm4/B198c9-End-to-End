"""Common sensor definitions and audit baseline for the UCI adapter."""
from pathlib import Path
# The instrument register. Nobody gets to invent a new unit halfway through a test.
ROOT = Path(__file__).resolve().parents[1]
NAME = "condition+monitoring+of+hydraulic+systems.zip"
BASELINE = "24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2"  # Fingerprint of the actual input; do not casually 'fix' it.
DEFAULT = ("PS1", "EPS1", "FS1", "TS1", "VS1")  # Five channels, three sampling rates. Enough to make one little database work for its dinner.
CHANNELS = {
    **{f"PS{i}": ("Pressure", "bar", 100) for i in range(1, 7)},
    "EPS1": ("Motor power", "W", 100),
    **{f"FS{i}": ("Volume flow", "L/min", 10) for i in (1, 2)},
    **{f"TS{i}": ("Temperature", "°C", 1) for i in range(1, 5)},
    "VS1": ("Vibration", "mm/s", 1),
    "CE": ("Virtual cooling efficiency", "%", 1),
    "CP": ("Virtual cooling power", "kW", 1),
    "SE": ("Efficiency factor", "%", 1),
}
CYCLES = 2205
