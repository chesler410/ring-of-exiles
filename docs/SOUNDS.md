# Drop sounds

Eight original sounds for the loot filter, made by `make_sounds.py` from maths. No samples and nothing borrowed, so they can
ship with the tool.

**Nobody has listened to these yet, and they have not been tried in the game.** They were checked by measurement only.

## The sounds and their filter lines

| File | For | Length | What it should sound like |
|---|---|---|---|
| `roe_jackpot.mp3` | 100 exalted or more | 2.4 s | Harp run up two octaves into a big bell chord, glass sparkle after |
| `roe_jackpot2.mp3` | alternate | 2.4 s | Bell fanfare: short, short, climb, wide chord |
| `roe_great.mp3` | 20 to 100 exalted | 1.35 s | Four rising harp notes with a bell on top |
| `roe_great2.mp3` | alternate | 1.35 s | Three slower bells: down, then up |
| `roe_good.mp3` | 5 to 20 exalted | 0.55 s | Two quick rising vibraphone notes |
| `roe_good2.mp3` | alternate | 0.5 s | One clear glass ting |
| `roe_upgrade.mp3` | possible gear upgrade | 0.85 s | Thumb piano: tap, tap, step up |
| `roe_upgrade2.mp3` | alternate | 0.85 s | Three falling thumb piano notes |

```
CustomAlertSoundOptional "roe_jackpot.mp3" 300
CustomAlertSoundOptional "roe_jackpot2.mp3" 300
CustomAlertSoundOptional "roe_great.mp3" 300
CustomAlertSoundOptional "roe_great2.mp3" 300
CustomAlertSoundOptional "roe_good.mp3" 300
CustomAlertSoundOptional "roe_good2.mp3" 300
CustomAlertSoundOptional "roe_upgrade.mp3" 300
CustomAlertSoundOptional "roe_upgrade2.mp3" 300
```

Keep a built-in sound in the same rule as a safety net. It plays only if the file is missing:

```
PlayAlertSound 1 300
CustomAlertSoundOptional "roe_jackpot.mp3" 300
```

## Install

Copy the `.mp3` files from `sounds/` into the folder that holds your `.filter` files, usually
`Documents\My Games\Path of Exile 2`. Not into `OnlineFilters`. Then reload the filter in the game's options.
Custom sounds do not work on consoles, and people who follow your filter online do not receive the files.

## Use your own sound

1. Take an MP3 you like, ideally under 2.5 seconds.
2. Give it the same name as the one it replaces, such as `roe_great.mp3`, and put it in the game's filter folder over the old one.
3. Reload the filter. If the old sound still plays, restart the game (not tested).

The filter needs no change, because the name is the same. Convert a WAV or OGG file to MP3, do not just rename it.
To try an alternate, do the same with its file: copy `roe_great2.mp3` over `roe_great.mp3`.
To change only the loudness, edit the last number on the line, from 0 to 300.
To keep a different name, change the name inside the quotes. Making the filter again will overwrite that edit.

## What the sources say

Checked 2026-12-19.

| Point | Finding | Source |
|---|---|---|
| Syntax | `CustomAlertSound "Map.mp3"`, with an optional volume after it. Takes a file name or a file path. `None` turns it off | [GGG filter page](https://www.pathofexile.com/item-filter/about) |
| Volume | 0 to 300. Default 100 for custom sounds, 50 for built-in ones | [GGG filter page](https://www.pathofexile.com/item-filter/about) |
| Optional version | "if the specified file does not exist then this line is ignored and it does not override PlayAlertSound" | [GGG filter page](https://www.pathofexile.com/item-filter/about) |
| Missing file, plain version | "If ANY of the files are missing or misnamed, the entire filter won't load." | [FilterBlade FAQ](https://github.com/NeverSinkDev/FilterBlade-Public-Assets/blob/HEAD/FbSharedConfigs/FAQ_Content.json) |
| Random pick | Several files separated by a semicolon play one at random. Described for the plain version only, so not used here | [GGG filter page](https://www.pathofexile.com/item-filter/about), [3.22.2b notes](https://www.pathofexile.com/forum/view-thread/3452244/page/1) |
| Folder | A bare name must be "in the same location as your Item Filter". Elsewhere needs the full path. Written for the first game | [GGG 3.4.0 notes](https://www.pathofexile.com/forum/view-thread/2201188) |
| Folder, this game | The `Path of Exile 2` filter folder | [FilterBlade FAQ](https://github.com/NeverSinkDev/FilterBlade-Public-Assets/blob/HEAD/FbSharedConfigs/FAQ_Content.json) |
| MP3 | NeverSink ships a PoE2 custom sounds style that uses MP3 at volume 300 | [NeverSink PoE2 filter](https://github.com/NeverSinkDev/NeverSink-Filter-for-PoE2) |
| WAV, OGG | "Almost all of the common file extensions should be supported", pointing to the FMOD sound library's list. Written for the first game | [GGG 3.4.0 notes](https://www.pathofexile.com/forum/view-thread/2201188) |

Not confirmed:

- **WAV or OGG in PoE2.** No official PoE2 source or proven example was found. That is why the filter uses MP3. The WAV files in
  `sounds/` are the originals, not needed by the game.
- **Subfolders.** A public filter for the first game uses `"gucci_sounds/regret.mp3"`
  ([example](https://github.com/GucciPradasPoE/poe-filters/blob/HEAD/gpWander.filter)), but nothing official was found for PoE2.
  That is why the files sit next to the filter, with a `roe_` name so they do not replace anyone else's.
- **Sample rate, length or size limits.** None were found written down. These files are 44.1 kHz stereo like NeverSink's, at 192 kbps.
- **Whether volume 300 distorts.** Nothing found. NeverSink uses it on louder files.

## How they were checked

`python -B make_sounds.py --check` prints the measurements and `python -B -m unittest test_make_sounds` tests them.

| Sound | Peak (dBFS) | Loudest 0.1 s (dBFS) | Average pitch centre (Hz) |
|---|---|---|---|
| good, good2 | -5.8, -5.1 | -16.0, -16.0 | 1147, 1418 |
| upgrade, upgrade2 | -6.0, -4.6 | -14.6, -14.6 | 1101, 881 |
| great, great2 | -3.0, -3.0 | -13.4, -13.3 | 1264, 1017 |
| jackpot, jackpot2 | -3.0, -3.0 | -12.1, -12.1 | 980, 782 |

- No clipped samples, no DC offset, silent at the end, and each sound starts within 3 thousandths of a second.
- Each step up is at least 1 dB louder and at least 0.3 seconds longer. The quieter ones peak lower than -3 on purpose.
- Likeness between any two sounds is 0.66 or less, where 1 means identical.
- The MP3 copies were decoded and measured too: same length, no clipping, level within 0.3 dB of the WAV.
- They are quieter than the four NeverSink custom sounds measured, whose loudest moments are 1 to 5 dB higher on a standard
  loudness meter than the jackpot's. If drops get lost in combat, raise the loudness numbers in `SOUNDS` in `make_sounds.py`.

Not checked: whether they are pleasant, and whether they cut through combat.

## Make them again

`python -B make_sounds.py` writes the WAV files with Python alone. It also writes the MP3 copies if ffmpeg is already on the PC.
The MP3 files are in `sounds/`, so nobody who only uses the tool needs ffmpeg.

## Free sounds made by other people

Not downloaded and not heard. Licences are as stated on each page on 2026-12-19.

| Page | Licence on the page | Why look |
|---|---|---|
| [Pleasing Bell Sound Effect](https://opengameart.org/content/pleasing-bell-sound-effect) | CC0 | One WAV, a bell |
| [Bell dings/chimes](https://opengameart.org/content/bell-dingschimes) | CC0 | At least four WAV bells |
| [Completion sound](https://opengameart.org/content/completion-sound) | CC0 or OGA-BY 3.0 | One MP3 and one WAV. The author suggests a coin or rupee sound |
| [UI Sound Effects](https://opengameart.org/content/ui-sound-effects-button-clicks-user-feedback-notifications) | CC0 | Notification sounds, WAV and OGG zips |
| [Kenney Music Jingles](https://kenney.nl/assets/music-jingles) | CC0 | Jingles, so worth a try for the jackpot |
| [Kenney Interface Sounds](https://kenney.nl/assets/interface-sounds) | CC0 | Interface sounds, worth a try for the 5 to 20 band |

Avoid sounds taken from other games or films if the filter will be shared.
