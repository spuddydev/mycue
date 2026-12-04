# Install and get the device talking

## Requirements

- Python 3.12 or later.
- [hidapi](https://github.com/libusb/hidapi). The `hidapi` package on PyPI ships wheels with
  the native library built in for macOS, Windows and most Linux systems, so normally there is
  nothing else to install.
- [Pillow](https://python-pillow.org), installed automatically.
- iCUE must not be running. It holds the device open, and mycue cannot open it while it does.

Platforms:

- **macOS 15 (Apple silicon)**: tested, including the launchd agent that runs your app when
  the Nexus is plugged in.
- **Linux**: expected to work (plain HID; NexusTool runs there) with the udev rule below.
  Untested.
- **Windows**: untested. hidapi supports it, but Corsair's services may hold the device.

Other Corsair displays almost certainly speak a different protocol. If you try one, please
open an issue.

```sh
pip install mycue          # or: uv add mycue
```

## macOS

This is the tested platform. Quit iCUE and stop it starting at login, then:

```sh
mycue info
```

## Linux

Untested, but expected to work: the protocol is plain HID, and NexusTool, which mycue's
protocol comes from, runs on Linux. Users need permission to open the device. Install the
udev rule from this repository (it is NexusTool's):

```sh
sudo cp udev/99-icuenexus.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Then unplug and replug the Nexus. If it still fails, log out and in again. Don't run mycue
with `sudo` as a workaround.

The default font is DejaVu Sans when it is installed (`fonts-dejavu-core` on Debian and
Ubuntu). Otherwise set a font in the [theme](theming.md).

## Windows

Untested. hidapi supports Windows, so try `mycue info` with iCUE closed. Corsair's
background services may still hold the device; stop them if opening fails.

## Check it works

```sh
mycue info            # name, serial, firmware
mycue test            # colour bars
mycue touch 10        # prints tap / swipe_left / swipe_right / jitter as you touch
mycue calibrate       # optional: tap the lines; prints a Calibration if yours differs
mycue demo            # a demo app; Ctrl-C to stop
```

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `iCUE Nexus not connected` | Not plugged in, or iCUE or another process has it | Replug it, quit iCUE, and stop any other mycue app (or launchd agent) |
| Opens, but `write to Nexus failed` | Unplugged mid-run, or a USB hub dropped it | Plug it straight into the computer |
| Permission error (Linux) | No udev rule | Install the rule above, then replug |
| Permission error (macOS) | A privacy setting blocks HID access for your terminal | Check System Settings, Privacy & Security, Input Monitoring |
| Text looks plain or blocky | The system font was not found | Set `font=` in the theme |
| Swipes are missed | Something else is reading the device too | Run only one app at a time |
| A card shows `--` | Its value was None, or its function raised | Check the value function, or the source's `.error` |
| A tab's header says `stale` | Its source hasn't answered for 3 intervals plus 10 s | See the log (logger `mycue.poll`) |
