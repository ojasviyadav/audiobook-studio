import json
from pathlib import Path
import stat
import tempfile
import unittest

from scripts import thermal_sensors as ts

REPO = Path(__file__).resolve().parent.parent
BUNDLED = REPO/'vendor/smctemp'


def fake_reader(folder, output, code=0):
    """A stand-in read_sensors that prints fixed output, so no SMC is needed."""
    path = Path(folder)/'read_sensors'
    path.write_text(f'#!/bin/sh\ncat <<"EOF"\n{output}\nEOF\nexit {code}\n')
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class ThermalSensorTests(unittest.TestCase):
    def test_bundled_profiles_cover_m4_pro_and_m5_pro(self):
        m4 = ts.load_profile(BUNDLED, 'Apple M4 Pro')
        m5 = ts.load_profile(BUNDLED, 'Apple M5 Pro')
        self.assertEqual(m4['min_live'], {'Tp': 1, 'Te': 1, 'Tg': 1})
        self.assertNotIn('Te', m5['min_live'])  # the M5 Pro SMC has no Te keys
        self.assertIn('Tp00', m5['keys'])
        self.assertIn('Tg43', m5['keys'])
        self.assertNotIn('Tp09', m5['keys'])
        self.assertNotIn('Tg05', m5['keys'])

    def test_unknown_chip_is_refused_not_guessed(self):
        with self.assertRaisesRegex(RuntimeError, 'No checked temperature sensor profile for Apple M9 Ultra'):
            ts.load_profile(BUNDLED, 'Apple M9 Ultra')

    def test_legacy_flat_key_list_keeps_m4_pro_rules(self):
        with tempfile.TemporaryDirectory() as folder:
            keys = json.loads((BUNDLED/'sensor_keys.json').read_text())['Apple M4 Pro']['keys']
            (Path(folder)/'sensor_keys.json').write_text(json.dumps(keys))
            self.assertEqual(ts.load_profile(folder, 'Apple M4 Pro')['min_live'], {'Tp': 1, 'Te': 1, 'Tg': 1})
            with self.assertRaises(RuntimeError):
                ts.load_profile(folder, 'Apple M5 Pro')

    def test_profile_must_require_cpu_and_gpu(self):
        with tempfile.TemporaryDirectory() as folder:
            keys = ['Tp00', 'Tp04', 'Tp08', 'Tp0C', 'Tg08', 'Tg0C', 'Tg0O', 'Tg0R']
            (Path(folder)/'sensor_keys.json').write_text(json.dumps({'X': {'keys': keys, 'min_live': {'Tp': 1}}}))
            with self.assertRaisesRegex(RuntimeError, 'live CPU and GPU'):
                ts.load_profile(folder, 'X')

    def test_m5_pro_read_requires_enough_live_cpu_and_gpu_sensors(self):
        profile = ts.load_profile(BUNDLED, 'Apple M5 Pro')
        cpu = [k for k in profile['keys'] if k.startswith('Tp')]
        gpu = [k for k in profile['keys'] if k.startswith('Tg')]
        full = {k: 50.0 for k in cpu + gpu}
        self.assertEqual(ts.validate_readings(full, profile), full)
        # The empty object the M4 Pro key list produced on an M5 Pro must not pass.
        with self.assertRaisesRegex(RuntimeError, 'Live CPU or GPU sensor group is unavailable'):
            ts.validate_readings({}, profile)
        # GPU only, as the old key list returned on this Mac, must not pass either.
        with self.assertRaisesRegex(RuntimeError, r'Tp: 0 of 11'):
            ts.validate_readings({k: 50.0 for k in gpu}, profile)
        with self.assertRaisesRegex(RuntimeError, r'Tg: 2 of 21'):
            ts.validate_readings({k: 50.0 for k in cpu + gpu[:2]}, profile)

    def test_out_of_range_or_unexpected_readings_are_rejected(self):
        profile = ts.load_profile(BUNDLED, 'Apple M5 Pro')
        base = {k: 50.0 for k in profile['keys']}
        for bad in ({'Tp00': 151.0}, {'Tp00': float('nan')}, {'Tp00': True}, {'TZZZ': 50.0}):
            with self.assertRaisesRegex(RuntimeError, 'Incomplete or invalid'):
                ts.validate_readings(base | bad, profile)

    def test_reader_failure_is_reported(self):
        profile = ts.load_profile(BUNDLED, 'Apple M5 Pro')
        with tempfile.TemporaryDirectory() as folder:
            fake_reader(folder, '', code=4)
            with self.assertRaisesRegex(RuntimeError, 'Sensor read failed'):
                ts.read_temperatures(folder, profile)
            fake_reader(folder, json.dumps({k: 55.5 for k in profile['keys']}))
            self.assertEqual(len(ts.read_temperatures(folder, profile)), len(profile['keys']))


if __name__ == '__main__':
    unittest.main()
