# Editing DNA • three finished Shorts

All three are H.264 1080 × 1920, 9:16, 30 fps with 48 kHz AAC. Source hashes, scene timestamps, normalized edge density by vertical eighth and motion percentiles are in scene_breakdowns.json. No camera originals, fonts, animation projects or isolated soundtrack stems were supplied.

| Source | Seconds | Change candidates | Mean interval including ends | Changes/min | Median luma delta | LUFS-I | True peak dBTP | LRA LU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AgentsRoom_V5_FINAL.mp4 |46.13|12|3.55 s|15.61|3.74|−14.05|−1.32|3.7|
| Mole_Short_FINAL.mp4 |45.13|10|4.10 s|13.29|4.41|−14.00|−2.61|3.0|
| StartNowHQ_Short_FINAL.mp4 |39.17|14|2.61 s|21.45|7.55|−14.05|−1.51|1.9|

## Measurement and limits

Run measure.py and reference_details.py with the speech environment from the root. FFmpeg decodes 180 × 320 at 10 Hz. OpenCV compares consecutive grayscale frames. A change over 26 levels with 450 ms separation is a candidate, including camera movement and wipes. Small dark cuts can be missed. These intervals estimate pace, not edit decision lists. The four vertical motion bands are in motion_patterns.json. The scene sheets sample every 2 seconds plus the ending. Motion sheets show 0.3–1.4 seconds at 100 ms steps. Four additional frames per source retain more detail. No reference media enters the output mix.

The median of sampled frame median colors was #17120F, #0A1217 and #10121A. Thresholding bright green or violet regions in the JPEG sheets gave respective median RGB values (87,225,142), (42,218,136), (116,119,212). These include objects and compression. Profile colors are tuned approximations. Audio measurements use FFmpeg loudnorm and 50 ms mono RMS windows. Less than 0.2% of windows in each were below −45 dBFS. signal_details.json lists steep attacks, which may be syllables, effects or percussion. The continuous mix is consistent with dense voice editing and a possible bed. Neither instruments, individual SFX, music identity nor sidechain settings can be reliably isolated. Use speech alone unless licensed media is provided.

## Visual reading and implementation choices

**AgentsRoom** opens with a dashboard result, uppercase claim and green answer line. A circular camera scales in near 1 s. The presenter takes over at 2 s. From about 5–25 s, numbered green pills, bright outlines and arrows guide a zoomed dark UI. A white-ringed camera, roughly 30% of canvas width, switches sides. Around 12 s and 34 s a lower portrait sits over blurred side fill. The result is enlarged near 26 s. A full presenter returns around 37 s, followed by a red subscribe lockup over the dashboard at 41–45 s and a clean loop. White heavy sans with black stroke and green active text sits around 70–74% height, or near the split.

**Mole** starts with a red storage warning over real evidence and lower portrait separated by captions. At 5–10 s a cascade of feature rows builds over near-black navy with a green radial wash and upper-right circular camera about 27% of width. A floating portrait, screen and command close-ups follow. From 31–35 s a large numerical result and meter replace the screen. At 37 s the split returns, followed by presenter and a compact green follow CTA dissolving into the opening. Active words are dark on bright green rounded blocks. The early sequence shows a small new word growing in about 100–200 ms.

**StartNowHQ** opens close on the presenter with an oversized two-line claim, violet phrase accents and white text. Around 2–13 s the screen floats above a small centered lower circular camera, roughly 25% width. A diagram builds from parent to connected children at 8–12 s. Full portrait and stacked views alternate with focused UI, glowing region outlines, a progress report and provider list. Final seconds return to presenter and a white follow pill at the top. Captions are around 60% on demos and 73% on presenter, with white on violet active blocks. Higher measured motion supports shorter intervals.

**Shared identity** emphasizes a real demonstration first, 1–4 word Roman Hinglish groups, high contrast, fast settling entrances, quiet backgrounds and returning presenter. Scale changes and short dissolves suggest eased motion. Exact typefaces, zoom factors, curves and keyframe times are unknown. The presets use an installed heavy sans, 140 ms entry, conservative composition and measured pacing. The combined profile averages the interval to 3.42 s and targets −14 LUFS. Observed CTA names, claims, product data and logos are not copied by default.

## Independent geometry check

motion_scan.py adds optical flow and circle candidates to motion_patterns.json at 4 Hz. Each sample uses a 270 × 480 grayscale frame. Sparse Lucas–Kanade tracks feed a robust partial affine fit with a minimum of ten inliers and 55% agreement. Circle measurements are normalized center x, center y, and diameter divided by frame width. Circular UI elements can create false hits. The medians agree with the contact sheets.

| Reference | Usable affine pairs | Scale changes over 2% per pair | Circle hits | Median circle x / y / diameter |
|---|---:|---:|---:|---|
| AgentsRoom | 157 | 16 | 105 | .81 / .24 / .31 |
| Mole | 130 | 10 | 87 | .82 / .18 / .28 |
| StartNowHQ | 105 | 15 | 71 | .50 / .75 / .26 |

Model motion includes physical movement, cuts and scrolling as well as digital zoom. These counts guide restrained motion, not a reconstruction of editor keyframes. Run motion_scan.py after measure.py when rebuilding this report.
