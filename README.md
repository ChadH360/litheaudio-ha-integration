# Lithe Audio — Home Assistant integration (ChadH360 fork)

Local control of Lithe Audio Wi-Fi ceiling speakers from Home Assistant. Home Assistant
talks to each speaker directly over its local control protocol (LUCI). Nothing goes
through the cloud.

This is a **slimmed-down, unofficial fork** of Lithe Audio's own integration (1.4.114).
It keeps speaker control and the sound settings, drops the extras, and fixes several
problems found on WiFi Speaker V3 hardware. See [What changed from the official
integration](#what-changed-from-the-official-integration).

**Current version: 1.4.114.10** · tested on Home Assistant 2026.12 with two WiFi
Speaker V3 units on firmware `CR443GP_3566`. See [CHANGELOG.md](CHANGELOG.md).

---

## What you get

Each speaker becomes one device in Home Assistant with these entities.

### Media player

- Play, pause, stop, next and previous track, seek (when the source allows it)
- Volume, volume step and mute
- Shuffle and repeat
- Source selection (the sources each model supports, e.g. AirPlay, Spotify, Bluetooth,
  Google Cast, Tidal, TuneIn)
- Now playing (title, artist, album, artwork, position), pushed live by the speaker
- **Browse media:** Home Assistant's media sources (Radio Browser, TTS, My Media)
- **Play media / announce:** HTTP(S) URLs and media-source items, including TTS.
  An announcement can set the volume first with `extra: {volume: 0-100}`.

### Sound settings

| Entity | Range |
|---|---|
| Audio — EQ Bass / Mid / Treble | −5 to +5 |
| Audio — EQ Preset | Normal, Acoustic, Jazz, Pop, Hip-Hop (manual bands apply in Normal) |
| Audio — Balance | −6 to +6 |
| Audio — Speaker Output | Mono, Stereo, Left, Right |
| Audio — Loudness | On / off |
| Audio — Night Mode | On / off |
| Inputs — Bluetooth | On / off |

These match the controls in the Lithe app. Their values are read back from the
speaker's amplifier when Home Assistant connects, and after each change.

### Other entities

- **Actions — Restart** button: restarts the speaker (takes about a minute)
- Diagnostic sensors: Active Source, Model, Firmware, MAC Address, IP Address, SSID,
  Speaker Status, Timezone

### Services

| Service | What it does |
|---|---|
| `lithe_audio.play_url` | Play a direct HTTP(S) audio URL, with an optional title |
| `lithe_audio.set_name` | Change the speaker's name (as shown in the Lithe app and AirPlay) |
| `lithe_audio.reboot` | Restart the speaker, same as the Restart button |

---

## Supported speakers

| Product | Connection | Status in this fork |
|---|---|---|
| WiFi Speaker V3 | Secure (TLS) | **Tested** |
| WiFi PRO 2 | Secure (TLS) | Code kept from the official integration, untested |
| iO1 | Secure (TLS) | Code kept, untested |
| WiFi Speaker V2 | Plain TCP | Code kept, untested |
| WiFi PRO | Plain TCP | Code kept, untested |
| Micro Subwoofer | Plain TCP | Code kept, untested |

Each model only gets the controls it supports.

---

## Installation

### HACS (custom repository)

1. In HACS, open the **⋮** menu and choose **Custom repositories**.
2. Add `https://github.com/ChadH360/litheaudio-ha-integration` with the category
   **Integration**.
3. Search for **Lithe Audio**, download it, then restart Home Assistant.

### Manual

Copy `custom_components/lithe_audio/` into your Home Assistant
`config/custom_components/` folder and restart Home Assistant.

### Adding a speaker

1. Go to **Settings → Devices & services → Add integration → Lithe Audio**.
2. Choose **Scan network for speakers**, or **Enter speaker IP manually** and pick the
   model.
3. Speakers are also discovered automatically through Google Cast, and offered on the
   Devices & services page.

Give each speaker a fixed IP address (a DHCP reservation on your router).

---

## What changed from the official integration

### Removed

The official 1.4.114 polled the speakers heavily and ran a lot of extra code inside Home
Assistant. On these speakers it was linked to the speaker's web server crashing and to
Home Assistant freezing. This fork removes:

- the Spotify browser and target picker, and the patch the official integration applied
  to Home Assistant's own Spotify library at start-up
- Music Assistant library browsing (use Music Assistant's own player instead)
- prayer times, Adhan and Quran playback
- alarms, multi-room groups, favourites, built-in chimes and the custom dashboard card
- Apple TV and Spotify bridges
- reading the speaker's web page and Google Cast setup page on every refresh
- Wi-Fi band, Wi-Fi signal, uptime and network-status sensors (the V3 never reports
  them) and the sound-mode selector on the media player (it duplicated the EQ Preset)

### Fixed

- **Home Assistant freezing when the network drops.** With the official integration,
  losing the network froze Home Assistant within about 10 seconds; memory grew until it
  was killed. Each speaker connection is now torn down and rebuilt cleanly, with
  timeouts on every write and on silent connections. Tested with both speakers through
  a 14-minute outage: no freeze, memory steady, both speakers reconnected on their own.
- **Sound settings had no effect.** On firmware `CR443GP_3566` the speaker accepts
  setting changes on its normal control channel and replies "SUCCESS", but never passes
  them to the amplifier. They are now sent through the amplifier tunnel (port 4444),
  the same route the readings use. The amplifier confirms each change and keeps it
  after a reconnect.
- **Restart button did nothing.** It now restarts the speaker through the speaker's own
  web form.
- **Timezone showed Unknown.** The V3 only answers the timezone request when it's sent
  the way the Lithe app sends it.
- **The 60-second refresh never ran**, and the start-up device-name sync failed on
  Home Assistant 2026.11 and later.
- **"Partial install" warning** at start-up, caused by an install check in the official
  integration, removed.

---

## How it talks to the speaker

Useful if you are debugging with the speaker's own logs (the **Download logs** button
on the speaker's web page, `http://<speaker-ip>/`).

- **Control:** LUCI over TLS on TCP port 7777 (V3, PRO 2, iO1) or plain TCP (older
  models). The speaker pushes changes (now playing, position, volume) as they happen.
- **Heartbeat:** Home Assistant re-registers every 30 seconds so the speaker keeps it
  as a client.
- **Refresh:** a light re-read of name, firmware, volume, play state, now playing and
  timezone every 60 seconds, to catch anything a push missed.
- **Sound settings:** read and written through the amplifier tunnel on TCP port 4444.
- **Restart:** an HTTP POST to the speaker's web form (`/goform/SaveAllHandler`).

The secure models need a client certificate. The one shipped in
`custom_components/lithe_audio/certs/` comes from the official integration.

---

## Known limitations

- **Bluetooth state:** the speaker doesn't report whether Bluetooth is on, so the switch
  shows the last value Home Assistant sent.
- **Lithe app EQ (firmware `CR443GP_3566`):** the app shows 0 for bass, mid and treble,
  and its EQ changes never reach the speaker. Home Assistant reads the real values.
  This is a Lithe app or firmware issue.
- **Only the V3 has been tested** with this fork.

---

## Troubleshooting

- **Logs:** add this to `configuration.yaml`, or use **Enable debug logging** on the
  integration's page:

  ```yaml
  logger:
    logs:
      custom_components.lithe_audio: debug
  ```

- **Freeze recorder:** while the integration is loaded, if Home Assistant's event loop
  stops for 10 seconds, the stack of every thread is written to
  `/config/lithe_audio_freeze_trace.txt`. Attach that file to any freeze report.
- **Diagnostics:** **Settings → Devices & services → Lithe Audio → ⋮ → Download
  diagnostics** includes the speaker state and the raw amplifier readback.

Report problems at
[github.com/ChadH360/litheaudio-ha-integration/issues](https://github.com/ChadH360/litheaudio-ha-integration/issues).

---

## Development

The tests run without Home Assistant installed:

```bash
python3 tests/test_connection.py custom_components/lithe_audio
python3 tests/test_dsp_tunnel_set.py custom_components/lithe_audio
python3 tests/test_timezone.py custom_components/lithe_audio
rm -rf /tmp/fr && mkdir /tmp/fr && python3 tests/test_freeze_recorder.py custom_components/lithe_audio /tmp/fr
```

Pull requests run Home Assistant's `hassfest` and the HACS validation
(`.github/workflows/validate.yml`).

---

## Licence

MIT. Based on Lithe Audio's official Home Assistant integration.
