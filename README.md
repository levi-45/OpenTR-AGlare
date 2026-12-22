# OpenTR-AGlare (v9.2.0)

OpenTR Edition of the AGlare Full-HD Enigma2 skin (based on `popking159/aglare` v9.2.0), customized and maintained for **OpenTR**.

## OpenTR Customizations
- **OpenTR / OpenATV 8.0 Profile**: Maps `opentr` to the OpenATV 8.0 / OE-A 6.0 screen family with built-in OpenTR logos and OpenTR Information menu badge.
- **Centered InfoBar Picon**: Picon + Provider centered cleanly in the middle of InfoBar & SecondInfoBar, with Channel Name and Now/Next EPG on the left and Signal/Tuner/Badges on the right, plus custom `picon_default.png`.
- **TV Overscan-Safe Color Buttons**: Bottom button bar lifted to `y=992..1050` with 8px Red/Green/Yellow/Blue bars at `y=994` above the labels.
- **Performance Fixes**: Instant `Setup Aglare` remote navigation (cached & debounced previews, no per-keypress Pillow re-encoding) and native C++ `VirtualKeyBoard` rendering (`88x92` full-width grid).
- **SecondInfoBar OA-Weather Default**: Pre-configured with `Second Infobar OAWeather`.
- **Self-Hosted Updates**: In-plugin updater points to `https://github.com/levi-45/OpenTR-AGlare` and respects OpenTR's `opkg hold` flag.
