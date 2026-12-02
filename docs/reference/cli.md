# Command line reference

```
mycue info                       device name, serial and firmware
mycue brightness LEVEL           0-100
mycue test                       colour bars and some text
mycue image PATH                 any image Pillow reads, scaled to 640x48
mycue touch SECONDS              print "kind x dx" for each gesture
mycue calibrate [--taps N] [--timeout S]   measure where touches land; prints a Calibration
mycue demo                       a demo app until the Nexus is unplugged
mycue launchd install LABEL -- COMMAND...    run COMMAND whenever the Nexus attaches (macOS)
mycue launchd uninstall LABEL
```

Exit status 2 means no Nexus was found. Run as a module with `python -m mycue.cli`.
