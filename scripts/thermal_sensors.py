"""Per-chip SMC temperature sensor profiles for the thermal guard.

Apple does not publish SMC sensor names and they change between chip
generations. Each profile lists keys that were checked on real hardware and
the minimum number of live readings each sensor group must return. A chip
without a profile is refused rather than guessed at, and readings are never
substituted or estimated.
"""
from pathlib import Path
import json
import math
import subprocess

GROUPS = ('Tp', 'Te', 'Tg')  # CPU performance, CPU efficiency, GPU


def chip_name():
    result = subprocess.run(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string'],
                            capture_output=True, text=True, timeout=5)
    return result.stdout.strip()


def load_profile(sensor_dir, chip=None):
    """Return {'chip', 'keys', 'min_live'} for this Mac, or raise RuntimeError."""
    chip = chip or chip_name()
    profiles = json.loads((Path(sensor_dir) / 'sensor_keys.json').read_text())
    if isinstance(profiles, list):
        # Earlier releases stored one flat list, checked only on the M4 Pro.
        profiles = {'Apple M4 Pro': {'keys': profiles, 'min_live': {'Tp': 1, 'Te': 1, 'Tg': 1}}}
    profile = profiles.get(chip)
    if profile is None:
        raise RuntimeError(f'No checked temperature sensor profile for {chip or "this Mac"}. '
                           f'Supported: {", ".join(sorted(profiles))}. '
                           'Narration stays off until a profile for this chip is added to sensor_keys.json.')
    keys = list(profile['keys'])
    min_live = dict(profile['min_live'])
    # A usable profile must cover both CPU and GPU, with several keys each.
    if sum(k.startswith('Tp') for k in keys) < 4 or sum(k.startswith('Tg') for k in keys) < 4:
        raise RuntimeError(f'Sensor profile for {chip} needs at least 4 CPU and 4 GPU keys.')
    if min_live.get('Tp', 0) < 1 or min_live.get('Tg', 0) < 1 or not set(min_live) <= set(GROUPS):
        raise RuntimeError(f'Sensor profile for {chip} must require live CPU and GPU readings.')
    return dict(chip=chip, keys=keys, min_live=min_live)


def validate_readings(values, profile):
    """Check one read against the profile. Returns the values or raises RuntimeError."""
    keys = profile['keys']
    if not isinstance(values, dict) or not set(values).issubset(keys) or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 20 <= v <= 150
            for v in values.values()):
        raise RuntimeError('Incomplete or invalid sensor readings')
    for group, needed in profile['min_live'].items():
        live = sum(k.startswith(group) for k in values)
        if live < needed:
            raise RuntimeError(f'Live CPU or GPU sensor group is unavailable '
                               f'({group}: {live} of {needed} required readings on {profile["chip"]})')
    return values


def read_temperatures(sensor_dir, profile):
    result = subprocess.run([str(Path(sensor_dir) / 'read_sensors'), *profile['keys']],
                            capture_output=True, text=True, timeout=2)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Sensor read failed')
    return validate_readings(json.loads(result.stdout), profile)
