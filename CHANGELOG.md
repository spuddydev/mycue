# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

- Before publishing to PyPI: point the README screenshot at an absolute URL again (PyPI does
  not serve repository files), once the repository is public.

## [0.1.0]

First release.

- Nexus device layer: frames, brightness, blank, info, and touch with tap and swipe gestures.
  The protocol is ported from NexusTool.
- Framework: App, Page, Tab, Widget, StatWidget, ClockWidget, MessageWidget, Popup,
  ScrollLog, Issues, Banner, Poller, and the run loop.
- Display: the declarative, one-line-per-card API, with `preview()`.
- Theme: every colour, font, size, spacing, threshold and animation setting, with dark and
  light presets.
- `mycue` CLI: info, brightness, test, image, touch, demo, and launchd install and uninstall.
- Docs, examples and the Linux udev rule.
