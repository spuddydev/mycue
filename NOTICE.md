# Third-party notices

mycue is MIT licensed (see `LICENSE`). It includes work derived from the projects below,
whose licenses are kept in `licenses/`.

## NexusTool

- Source: https://github.com/willneedit/NexusTool
- Copyright (c) 2025 willneedit, MIT License: `licenses/NexusTool-MIT.txt`
- Ported from commit `8f8c18e22e352fbc653e3fa650dfb05a2c4ff2f8` (2025-05-27), file
  `NexusTool/Nexus.cs`.
- What was used: the iCUE Nexus HID protocol in `src/mycue/device.py`. That covers the device
  IDs and usage page, the frame report layout, the brightness, blank and animation feature
  reports, the firmware query, and the touch report format.
- `udev/99-icuenexus.rules` is NexusTool's udev rule (`_etc_udev_rules.d/99-icuenexus.rules`),
  unchanged.
