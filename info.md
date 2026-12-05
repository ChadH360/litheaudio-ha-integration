# Lithe Audio (ChadH360 fork)

Local control of Lithe Audio Wi-Fi ceiling speakers. No cloud: Home Assistant talks to
each speaker directly.

An unofficial, slimmed-down fork of Lithe Audio's own integration, tested on the WiFi
Speaker V3 (firmware `CR443GP_3566`).

## Features

- **Media player:** playback, volume, mute, shuffle, repeat, source selection, live
  now-playing, browse Home Assistant media sources, play URLs and TTS announcements
- **Sound settings that reach the amplifier:** EQ bass, mid and treble, EQ preset,
  balance, speaker output, loudness, night mode
- **Bluetooth** on/off and a **Restart** button
- **Diagnostic sensors:** source, model, firmware, MAC, IP, SSID, status, timezone
- **Stays up when the network drops:** connections are rebuilt cleanly instead of
  freezing Home Assistant

Not included (removed from the official integration): Spotify browser, Music Assistant
browsing, prayer times, alarms, groups, favourites and chimes.

## Setup

After installing and restarting Home Assistant, go to **Settings → Devices & services →
Add integration → Lithe Audio**, then scan for speakers or enter an IP address.

Full details are in the
[README](https://github.com/ChadH360/litheaudio-ha-integration#readme).
