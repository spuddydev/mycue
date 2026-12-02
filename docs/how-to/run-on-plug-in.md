# Run it whenever the Nexus is plugged in (macOS)

`ui.run()` returns once the Nexus is unplugged, so the natural way to run an app is to have
macOS start it when the device appears. mycue installs a launchd agent that does this:

```sh
mycue launchd install com.example.mydisplay -- "$(command -v uv)" run --project "$PWD" python app.py
```

- The label is any reverse-DNS name. It names the agent and its log.
- Everything after `--` is the command, with absolute paths, since launchd has no PATH of
  yours.
- It compiles a tiny launcher to `~/.local/libexec/nexus-launch` (this needs the Xcode command
  line tools for `cc`). It writes `~/Library/LaunchAgents/<label>.plist` and loads it.
- Output goes to `~/Library/Logs/<label>.log`.

Plug the Nexus in and the app starts. Unplug it and the app exits. Nothing runs in between.

```sh
mycue launchd uninstall com.example.mydisplay
launchctl bootout gui/$(id -u)/com.example.mydisplay    # stop it for now, e.g. to test by hand
```

Only one program can hold the device, so stop the agent before running `mycue info` or your
app by hand. Install it again afterwards to pick up changes.

From Python: `mycue.launchd.install(label, command)` and `mycue.launchd.uninstall(label)`.

Why a launcher at all? See [how it works](../explanation/how-it-works.md#launchd).

## Linux

Not built in. A udev rule can start a systemd user unit on attach. Use
`ATTRS{idVendor}=="1b1c", ATTRS{idProduct}=="1b8e"` and `ENV{SYSTEMD_USER_WANTS}`.
