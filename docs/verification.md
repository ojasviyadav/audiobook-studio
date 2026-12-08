# Verification — 17 September 2026

Audiobook Studio 1.2, build 4, was built and signed on this Mac. The app was reopened only after the original book and all comparison conversions had finished.

- 16 base Python tests passed.
- 6 MLX adapter and download tests passed.
- The Swift/Python bridge test passed in the final build.
- The process-group test passed for CPU heat, GPU heat, cooling, manual pause/resume, sensor failure, and stop.
- The final release build and strict code-signature check passed. The monitored build peak was 80.875°C.
- Both downloaded MLX checkpoints passed their repository file digest checks.
- Qwen and Voxtral each converted the same 669 words to a two-chapter M4B. Chapter, duration, and full audio-decoding checks passed. Resume reused the saved chunks without changing their receipts.
- The original Emotional Design M4B passed the final audio checks: 21 chapters, 31,799.143 seconds, and 377,959,798 bytes.

The model test results, revisions, output paths, and timing method are in [the model comparison](../reports/qwen-vs-kokoro.md). Qwen used Ryan at speed 1.0. Voxtral used neutral male at speed 1.0. No reference audio was used.

Voxtral's test recorded a 100.438°C peak, above the requested target. High CPU readings also occurred after both narration workers had been stopped for about one minute, with an unrelated Xcode build active. The test included manual pauses and changes to cooling controls. It passed the functional checks, but its elapsed time is not a controlled speed comparison. The final Voxtral defaults retain the Qwen temperature thresholds and use 3-second work periods with at least 10 seconds of rest. Software pauses cannot guarantee a physical temperature ceiling for the whole Mac.

Offscreen layouts were inspected in light and dark appearances. Live window interaction checks could not run because the computer-control service returned “native pipe closed before response.” The original native M4B player load check passed. Audio validation does not prove perfect pronunciation or that every word was spoken; the samples are available for listening.

## Qwen speed update

Build 5 sets the default Qwen speed to 1.25× in the app, engine selection, Python settings, and command-line preparation. Explicit saved speeds remain valid. The 16 Python tests, Swift bridge test, release build, and strict signature check passed. The 30-second sample passed duration and audio-decoding checks. It uses the earlier Ryan recording with the app’s pitch-preserving speed change. See [the sample record](../reports/qwen-1.25x-sample.json).

## App clarity and task handling update

Version 1.3, build 6 adds saved-engine labels, a separate Qwen-version draft, local diagnostic reports, and guards against stale asynchronous results. The normal status response no longer reads conversion logs. Completed projects do not poll. See [the app review](app-review.md) for measurements and scope.

Final checks for build 6: 10 Swift tests, 16 base Python tests, 6 MLX tests, and the simulated process-group guard check passed. The release build and strict signature check passed. The new-book layout was rendered from SwiftUI source and inspected. The app was reopened after confirming that narration was complete. The native control service could open Finder and Activity Monitor but returned “native pipe closed before response” for the Audiobook Studio window, so live control testing remains limited.

The app now sets its running Dock icon from the bundled PNG. The build also registers the bundle with Launch Services, and the Info.plist names the ICNS file explicitly. No global icon cache was deleted.

Finder Get Info confirmed version 1.3 and displayed the teal book-and-sound icon after the update. The app process was reopened with the new binary.

## M5 Pro temperature sensors — 8 December 2026

Mac17,8, Apple M5 Pro (6 + 12 CPU cores), 48 GB, macOS 27.2.1.

**Symptom.** **Make sample** failed after about 60 seconds, three times in a row. `kokoro-audiobook.log` was empty because narration never started. `app-job.log` showed `Live CPU or GPU sensor group is unavailable` followed by `Sensor readings failed for 60 seconds`. The failure message also pointed to the empty log.

**Cause.** The temperature guard reads a fixed list of SMC keys that was checked only on the M4 Pro. On the M5 Pro, none of its `Tpx*` (CPU) or `Te*` keys exist, and the guard required both groups. Missing keys read as 0 and are omitted, so every read was rejected. Seven of the M4 Pro GPU keys did respond. MLX, MLX-Audio, and the Qwen model were not the cause.

**Sensor investigation.** `smctemp -l` listed 285 temperature keys. The M5 Pro has 23 `Tp*` keys (`Tp00`–`Tp1g`), 42 `Tg*` keys (`Tg08`–`Tg43`), and no `Te*` or `Tpx*` keys. Every `Tp` and `Tg` key returned a live reading. Under load, readings moved as follows (hottest key in each group):

| Condition | CPU (`Tp`) | GPU (`Tg`) |
|---|---|---|
| Idle | 78.0 °C | 66.4 °C |
| MLX 4096² matmul, 10 s | 82.7 °C | 96.9 °C |
| MLX matmul, 19 s | 82.2 °C | 100.9 °C |
| 12 × `yes`, 12 s | 91.4 °C | 73.7 °C |
| 3 s after load | 82.3 °C | 72.3 °C |

Reading all 65 keys takes about 20 ms.

**Change.**
- `sensor_keys.json` now holds one profile per chip, selected by `machdep.cpu.brand_string`. The M4 Pro profile keeps its original keys and rules: at least one live `Tp`, `Te`, and `Tg` reading. The M5 Pro profile uses the 65 keys above and requires at least 11 live CPU and 21 live GPU readings in every read. A flat list from an earlier release is still read as the M4 Pro profile.
- `scripts/thermal_sensors.py` loads and validates profiles and checks every reading. A chip without a profile is refused; readings are never estimated or substituted.
- `temperature_guard.py` uses the profile. It refuses an unsupported chip at once, instead of after 60 seconds. Thresholds, pause and resume behavior, and the 60-second failure stop are unchanged.
- **Check Setup**, and therefore **Make sample**, now performs one live sensor read and reports problems before any narration starts.
- The sample failure message now points to `app-job.log`, which contains the error.

**Tests.**
- Python unit tests: 23 pass, including 7 new sensor-profile tests. MLX tests: 6 pass. Swift tests pass. `check_parallel_guard.py` passes.
- Live guard on the M5 Pro: with resume set below the current CPU temperature, the guard held the job ("Waiting for CPU below 40 C", CPU 53.3 °C). It started the job once the defaults were restored.
- Unsupported chip, simulated: **Check Setup** refuses with "No checked temperature sensor profile for Apple M9 Max". The M4 Pro key list on this Mac is refused with "Tp: 0 of 1 required readings".
- **Make sample** through `app_bridge.py`, with the same interpreter, working folder, and environment as the app, using the settings of the three failed attempts:

| Settings | Result | Time | Audio |
|---|---|---|---|
| Ryan, 96 kbps, short instruction | Complete | 11.6 s | 16.7 s AAC, mean −25.6 dB, peak −6.4 dB |
| Aiden, 96 kbps | Complete | 8 s | 11.5 s AAC, mean −20.0 dB, peak −2.2 dB |
| Ryan, 192 kbps, long instruction | Complete | 7 s | 10.4 s AAC, mean −23.7 dB, peak −6.3 dB |

All three files decode without errors. Silence appears only at sentence breaks and in the closing chapter gap. The guard logged valid readings throughout; peak 70.9 °C, with no sensor errors. Speech content was not machine-transcribed because no speech-recognition model is installed; listen to confirm it.

**GPU.** `mlx_backend.py` sets `mx.gpu` and refuses to run without Metal. During both monitored samples, IOAccelerator "Device Utilization" rose from 22–25 % at idle to 83–100 % while generating.

**App.** `App/build-app.sh` rebuilt and re-signed `Audiobook Studio.app`; `codesign -v` passes. No Swift source changed, because the fix is in the Python scripts that the app runs from the repository.

**Note for long books.** Under sustained full GPU load, the M5 Pro GPU sensors exceeded the 89 °C GPU pause point within about 10 seconds. Qwen samples peaked well below it. In long conversions, expect more frequent cooling pauses than on the M4 Pro. That is the safeguard working. The limits were not changed.
