# Cache state after the 2026-12-13 data run

The published stand is the catalogue `2026-12-13` of
[lotro-data-catalogue](https://github.com/Sirhexalot/lotro-data-catalogue)
(commit `2497a31`): 55 files, 49.732 KiB packed (50,8 MB), which is 54
families plus `manifest.json`. It carries four families the `2026-12-09`
build did not: warband (`warbands.json`, 84 leaders), mission
(`missions.json`, 415), relic (`relics.json`, 706) and the barter requirement
rows in `vendors.json` (`barter.profiles.*.requires`).

Everything below lives outside the repository in `~/.cache`. Every folder under
*Kept* is a recipe — regenerate it with the command in the table — and a folder
under *Deleted* can go without loss.

## Kept

| Path | Size | What it is | Recreate with |
|---|---|---|---|
| `llb-catalogue` | 855 MB | shared working catalogue and the 54 Lua inputs (`Deeds_*`, `QuestDetails_*`) the website generators read | `cd lotro-dat-exporter && python3 -m llb.catalogue.all --data ~/Developer/Lotro/lotro-data --output ~/.cache/llb-catalogue`; Lua: `MagicQuestLog/tools/rebuild-from-catalogue.command <date>` |
| `llb-catalogue-2026-12-13` | 740 MB | the build the published catalogue was packed from; every unpacked file is byte-identical to `2026-12-13/*.json.gz` | the command above with `--output ~/.cache/llb-catalogue-2026-12-13`, then `python3 -m llb.catalogue.item_stats --source ~/Developer/Lotro/lotro-data/item-stats.json --output ~/.cache/llb-catalogue-2026-12-13/item-stats.json` |
| `llb-sha-2026-12-13.txt` | 8 KB | sha256 and byte size of every family of the published build | `cd ~/.cache/llb-catalogue-2026-12-13 && shasum -a 256 *.json` |
| `llb-eingaben-2026-12-12` | 3,5 MB | symlink snapshot of the input folders the build resolved | `cd lotro-dat-exporter && python3 -m llb.catalogue.all --data ~/Developer/Lotro/lotro-data --zeigen` |
| `llb-datenlauf` | 91 MB | gate state (`stand.json`), per-run diffs and baselines | `python3 tools/datenlauf.py stand --setzen --notiz "Katalog <date>"` |
| `llb-release` | 7,6 GB | `current/` is the published website build of 13.12.2026 (133.132 files / 3.580,9 MB, upload source); beside it the build of 12.12.2026 stays as the previous published state | `python3 tools/build_release.py --ziel ~/.cache/llb-release/current --daten ~/.cache/llb-php/datenlauf5-2026-12-12` |
| `llb-php/phpdata`, `llb-php/release-data` | 2,3 GB each | preview data and the frozen release data | `python3 tools/build_php_data.py --ziel ~/.cache/llb-php/phpdata --sprache alle` |
| `llb-dist` | 17 MB | plugin archive `MagicQuestLog-0.7.0.zip` | `MagicQuestLog/tools/make_release.py` |
| `llb-backup` | 61 MB | saved patches and copies of states that had to go | — |

Hashes of the keystones: `catalogue.json` `e2db226b…0accf02fb`
(24.270.046 bytes), `vendors.json` `ec83a98f…211d32f2` (7.439.024),
`warbands.json` `25174f8d…5fd23c7f` (136.631), `relics.json`
`c603c515…4a3f59ba` (874.954), `missions.json` `d4bbb07b…64eaba3`
(384.928). The full list stands in `llb-sha-2026-12-13.txt`, the per-run
manifest in the build folder.

## Deleted on 12.12.2026

These were work traces of the run, 10,7 GB together, and every one of them is
an output of a generator whose inputs stay in `~/Developer/Lotro/lotro-data`
and the exporter repository. `llb-relikte-probe` and
`llb-catalogue-warbands` were checked file by file against the published
build: 18 of 19 and 12 of 16 files are byte-identical, the rest are older
versions of the same family. The list of removed paths with sizes is
`~/.cache/llb-backup/geloescht-2026-12-12.tsv`.

| Path | Size | Why it could go |
|---|---|---|
| `llb-catalogue-relikte` | 724 MB | intermediate build of `llb.catalogue.all`; 48 of 53 families byte-identical to the published stand, the rest older (before the item-stats, hobbies and barter fixes) |
| `llb-relikte-probe` | 443 MB | subset of the same build, identical files |
| `llb-catalogue-warbands` | 323 MB | partial `--only` build for the warband pages |
| `llb-php/warband-mit`, `llb-php/warband-ohne` | 2,3 GB each | two `build_php_data.py` runs with and without the warband family, for one comparison |
| `llb-php/probe-mit`, `llb-php/probe-ohne` | 236 KB each | the rendered HTML of that comparison |
| `llb-php/datenlauf2-2026-12-11`, `llb-php/datenlauf3-2026-12-11` | 2,3 GB each | preview data folders of the 11.12 run; `release-data` is the frozen one |
| `llb-catalogue-familie`, `llb-catalogue-ohne-familie` | 0 B | symlink farms onto `llb-catalogue` used as `--data` views |
| `llb-wt-stand`, `llb-wt-suite` | 3,2 MB, 2,1 MB | exporter worktrees on `fix/stand-kanten-und-barter` and `fix/rote-tests-enums-items-loot`, both clean; the branches stay on `origin` |

### Second pass, after the reproducibility check

These were held back as open questions until a clean build proved the published
stand is reproducible; then they went as well (15,3 GB). Their removal is in
the same TSV.

| Path | Size | Why it could go |
|---|---|---|
| `llb-stand` | 7,1 GB | website-wide backup archive of 11.12 (`weltkarte-stand-20261211-1916.tar.zst`) |
| `llb-php/datenlauf-2026-12-11`, `llb-php/phpdata-20261209`, `llb-php/npc-phpdata` | 2,3 GB each | older preview data folders, superseded by `phpdata` and `release-data` |
| `llb-catalogue-2026-12-12b` | 740 MB | the before-state of the barter change, differing from the published stand in `vendors.json` only; the diff report of that run stays in `llb-datenlauf` |
| `llb-catalogue-2026-12-12` | 740 MB | the same build before `relics.json` and the last `vendors.json` |
| `llb-barter-work`, `llb-relikte-work` | 8,1 MB, 1,0 MB | single exported records (`profiles-client.json`, `class2219.json`) that a probe read |

## Is the published stand reproducible?

Yes, and only from unmodified code. A clean detached worktree on
`origin/main` (`d0a7ae8`) built with the input snapshot
`~/.cache/llb-eingaben-2026-12-12` returns all 54 families plus
`manifest.json` byte for byte identical to `llb-catalogue-2026-12-13`; the
receipt with the hashes is `~/.cache/llb-backup/repro-pruefung-2026-12-12.txt`.

The shared checkout does **not**, and the reason is its own state, not the
generator: it stands on `4b05df1`, eleven commits behind `origin/main`, and
carries one uncommitted edit in `llb/catalogue/hobbies.py`
(`Title_Name` → `Title_String`). Both are visible in the output — edges from
`5d3ffdc` (edges only after the mob table), vendors from `7731d16` and
`3175254`, `item-stats.json` from `e77eb70`, the two hobby titles from the
edit. So `llb-catalogue-2026-12-13` stays the record, and a rebuild belongs in
a worktree of `origin/main`, never in the shared checkout.

The cache went from about 72 GB to 46 GB in total; `llb-php` from 24 GB to 7 GB.
