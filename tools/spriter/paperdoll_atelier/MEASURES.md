# How official Tibia armour is drawn: rules and numbers
Measured on CipSoft's 15.25 pack: the 238 outfits on our body's skeleton (118 male), all four ways, plus 27 outfits read by eye at 8x (18 also with addons).
Picture: `measures.png`. L = CIELAB lightness 0-100. (dx, dy) in pixels, x right, y down. Ways N E S W.

## 1. Two facts that change how you build (check them first)
1. **East is south transposed (swap x and y). West is north transposed.** `east = south.transpose(1, 0, 2)`.
   - Our bare body: silhouette and hair mask agree 100% in all 72 poses, both pairs. Its skin tones do not (about 70% equal), which does not matter for layers.
   - Officials: 45% of the 238 base outfits are pixel-identical this way (Citizen, Golden, Nightmare 268, Champion, Retro Knight: 100%), 56% are at least 80% equal. 10 of 10 helmets tested agree 86-100% (south to east).
     Where they differ it is mostly a weapon or shield that stays in its hand (Jouster 65%) or a retouched part.
   - It is legal because the projection and the light are both symmetric about the up-left diagonal. The light stays upper left after the swap.
   - So draw **south and north only**. Never draw east on its own: a helmet that looks right south is right east.
   - Exceptions: held items (the swap also swaps the hands), lettering, one-sided emblems. Draw or place those per way.
2. **Head, helmet, chest, pauldrons and belly are ONE picture that is pasted, not redrawn, in every step.** Pixels identical to the
   standing picture after the shift: helmets 100%, chest 100%, belly 95-100%, far pauldron 84-100%, head 96-100%. Thighs 49-70%, forearms 57-82%, feet 41-100%: those are redrawn.

| on foot, phase | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| S and E, shift from standing | 0,0 | -1,-1 | 0,0 | +1,+1 | 0,0 | -1,-1 | 0,0 | +1,+1 |
| N and W | +1,+1 | 0,0 | -1,-1 | 0,0 | +1,+1 | 0,0 | -1,-1 | 0,0 |

| mounted, from mounted standing | 0 | 1 | 2 | 3 | 4..7 |
|---|---|---|---|---|---|
| S | -1,0 | 0,0 | +1,0 | 0,0 | repeat |
| E | 0,-1 | 0,0 | 0,+1 | 0,0 | repeat |
| N | +1,0 | +2,0 | +1,0 | 0,0 | repeat |
| W | 0,+1 | 0,+2 | 0,+1 | 0,0 | repeat |

   The bob runs along the body's diagonal, whole pixels only. Use these tables, not rounded joints: `tibia-body.json` was fitted and wobbles by
   1 px (its head says 0,1 where the art says 0,0), which reads as crawling. Mounted S and E need their own helmet picture (the head turns);
   N and W mounted often reuse the one on foot. A helmet is therefore 3 or 4 drawings for 72 poses.

## 2. Budget and sizes (black outline included)
- Standing figure without addons: our body fills a 32 x 32 px box, 539 px; officials in clothes 34 x 34, about 630 px, of which some 110 are the outline.
- Head with hair: S 12 x 11 (x 31-42, y 30-40), E 11 x 12. N and W 12 x 12.
- Closed helmet: 11-12 px across, so hair box plus 0 or 1 px a side. Horns and crests go 5-8 px beyond it; the dome itself does not grow.
- Face opening of an open helmet: 5-6 px wide, 4 px high, 2 eyes. Visor slot of a closed one: 4 x 1 px going S, 1 x 4 going E.
- Pauldron, S, the visible one (viewer's right): 7-10 wide, 7-9 high, centre about (49, 38). It stands BESIDE THE HEAD, its top level with the brow.
  The other one shows 3-5 px at the left of the head. Going E: the near one is under the head at the lower left, centre (38, 49); the far one peeks 3-4 px above the head.
- Belt: ONE line, 1 px (2 at most), slanting across the body from lower left to upper right; buckle 2-3 x 1-2 px of the brightest or most saturated colour.
- Knee guard: a block 4-5 px wide, 3-4 high, with a black or very dark row under it. Tasset: 1 or 2 light streaks 2 x 5 px ALONG the leg.
- Boot, S: Citizen's 6 x 5 to 6 x 8 px with outline, 4 wide inside. Shaft plus toe are one shape. Feet end on y 62-63, x 50-55 and 58-63.
- Trim (gold, brown, steel edging): 1 px, never 2.

## 3. Tones
- One frame holds **5 or 6 tones per material** (middle half of all outfits: 4 to 7), about 11 exact values because a few are 1-3 L apart.
- Spacing between tones, the middle half: steel **5.5 to 11 L** (median 8), a dark red **4 to 7** (median 5.4). Below 3 it is airbrush, above 15 inside one form it is noise.
- Where a steel (176,176,180) piece sits: darkest 5% L 11-15, quarter 25, median 35-42, three quarters 45-55, lightest 5% 57-65.
  Officials are DARK: only heads and highlights pass L 70. A dark red: 4 / 10 / 17 / 24 / 32.
- One form (a pauldron, a dome) spans 21-27 L between its darks and its lights, not the whole ramp.
- Citizen's shirt, a model ramp: L 7 11 17 23 27 32 36. As greys to multiply by a colour: 18 46 66 94 128 161 189 218 242. Warrior and Champion: 51 75 99 130 163 202 239.
- Real ramps, copy them (dark to light):
  - gold plate (1210): `1c0a02 281109 401f01 4c2d07 794808 965e14 a8794b e18618 e49d27 f0ac1e f2b83b ffcc33`, with sparks near L 98 on the helmet
  - old gold trim (1489): `281109 543808 8f6722 b48432 d9a957 eac772`
  - neutral steel (1331): `161211 282828 313131 3a3a3a 484848 585858 6a6a6a 7d7d7d 8a8a8a b1b1b1`
  - blue steel (1713): `0b1116 485664 5b6672 7f8893 a3adb8 bec6cf`; (1444): `121012 2a252d 302c35 433d4a 4f4c59 5d6073 676f84 818d9e`, edge light paler still
  - dragon green (1288): `0a1801 1b360a 20442c 264e32 2c5d37 338041 3d9946 66a46f 79b87f a6e8ac`
  - bone steel (1322): `120e09 292321 352e2a 443f3c 554943 63544d 6d6561 817773 9c928e`

## 4. Hue from dark to light (own colours, medians)
| family | darkest fifth: L, hue, chroma | lightest fifth | rule |
|---|---|---|---|
| gold | 45, 70, 30 | 80, 74, 33 | darks turn brown: a 4 b 13 at L 10-20; lights go yellow, chroma falls over L 80 |
| brown, leather | 18, 57, 19 | 56, 62, 34 | hue +5 to yellow; chroma almost doubles to L 60, then falls |
| red | 9, 30, 17 | 38, 32, 32 | hue nearly fixed; chroma 24 at L 10, 44 at L 30 |
| green | 29, 120, 18 | 75, 117, 44 | darks olive and grey, chroma peaks at L 50 |
| blue | 31, 272, 14 | 74, 259, 15 | darks towards violet, lights towards cyan; chroma stays low |
| neutral steel | 7, -, 2 | 65, -, 2 | no shift at all; coloured steels keep one cool hue throughout |
Shifts are small: 2 to 13 degrees over the whole ramp. The big change is in CHROMA: low in the darks, highest in the middle, lower again in the highlight.
The colourable parts are pure grey multiplied by one colour, so the official look owes little to hue shifting. Do not overdo it.

## 5. Where light and dark sit
- **Per form, not per figure.** Averaged over 118 outfits, brightness hardly changes from chest to thigh (within 5% of the ramp): each plate has its own light and dark.
- Head and helmet: light on the crown's upper left, about 3 px from the centre at (35, 34); darkest at the lower right, where the neck begins, (40, 38). Rank falls 0.57 to 0.44 from crown to jaw.
- Pauldrons and other small plates: the lightest tone lies in the CENTRE or a pixel towards the upper left; the row before the lower-right edge is dark. On plate armour,
  against its mean: inside +4.8 L, upper-left edge +2.4, lower-right edge -1.7. On gold the lower-right edge drops 10.
- Two ways to light a dome, both official: (a) ONE bright block of 4-5 x 4 px on the crown, then a step to mid grey (268: L 77-92 beside 35); (b) a bright band 2 px wide
  along the left and upper rim, falling to brown at the right (1210: 98 85 68 53 30). Never a ring, never a dot in the middle of concentric bands (pillow shading).
- Torso: a dark seam under each arm and under the belt. Belly plates: a light row over a dark row, 1 + 1 or 2 + 1 px, running ACROSS the leaning body (lower left to upper right).
- Thighs: light down the middle of the leg, dark on the inner side, dark row above and below the knee.
- Boots: **the toe is the lightest part** (rank 0.7), the ankle the darkest (0.3).

## 6. Lines
- Silhouette: always closed, 1 px, black: median colour (3, 1, 1), 78% of rims are luma 10 or less, 98% are 26 or less, 0% lighter than 60. **No selective or coloured outline.**
- Inside: 26% of the inner pixels are ink-dark (luma 26 or less), 10% pure black. Runs: 60% 1 px, 20% 2 px, 20% longer (deep gaps between arm and body, between legs).
- An inner line has L 1-13 (median 5) beside surfaces of L 17-33: a drop of 11-22. 61% are true black, the rest the darkest tone of the plate. Black where two PARTS meet
  (head on pauldron, arm on chest), dark tone where two PLATES of one part meet.
- **The trick of nearly all good pauldrons: frame, line, field.** From outside: black outline, 1 px frame of a second material (brown, steel, gold; L about 34), 1 px dark (L 13), then the field of 3 tones.

## 7. Clusters and texture
| base outfits, no addons | lone pixels | contrast step | colours per frame | pixels in clusters of 4 or more |
|---|---|---|---|---|
| plate (10 outfits) | 23% (9-42) | 13 | 91 | 35% |
| scale, mail, gold (7) | 30% (16-62) | 18 | 47 | 27% |
| cloth, robe (14) | 17% (7-32) | 12 | 48 | 50% |
| fur, spikes, bones (8) | 29% (15-38) | 13 | 94 | 30% |
Aim for plate 18-25 / 13, cloth 12-18 / 12, scale 28-35 / 18.
- Quiet and busy must sit side by side: Golden 1210 has 48% lone pixels on torso and thighs, yet reads because pauldrons and helmet rim are calm. Dragon Slayer the same.
- Weave: cloth and steel fields often alternate two neighbouring tones like a chessboard (5-7 L apart), but only 1.5-4% of the 2 x 2 blocks. A pinch between two tones, never a whole field.
- Chain and scale: columns or rows of period 2, light pixel over dark gap, following the body's lean; gaps are the material's own dark, not black.
- A lone pixel is allowed for: an eye, a rivet, a buckle, a spark at the end of a highlight, scale mail. Nowhere else.

## 8. What makes the good ones read (27 outfits looked at)
- Three masses at 1x: head, the pauldron beside it, a dark waist. Then boots. If those four show, the rest is texture.
- **At most 3 materials**: a main colour (60%), a second one in the frames and gloves, a small bright accent (buckle, eyes, gem: 2-6 px). Best: 633, 268, 134, 512, 335. Weakest at 1x: 465, 1809, 846 (all spikes, no field).
- Neighbouring parts differ in lightness AND in hue: red chest, steel tassets, brown boots. Where one metal covers all (1444), red seams 1-2 px wide separate the plates; copy that for all-steel, all-gold and demon sets.
- Everything leans: pauldron long axis, tassets, belly bands and shield all follow the diagonal. Helmets are turned with the head, brow line going from lower left to upper right.
- Hands and face stay skin-coloured: they are the lightest warm spots and say where the person looks.
- Horns: 2 px at the root, 1 px at the tip, 3 tones, black all round, light on the upper side; they start from the dome, not above it.
- Emblems are 3-5 px: a diamond in a frame (512), a red V (268's shield). An icon's drawing never survives; its colour and its place do.

## 9. Steps
- Feet carry the walk. S, Citizen, foot boxes with outline, x 50-55 and 58-63: phase 0 one foot is raised (y 52-58) and the other planted (59-63); phases 1 and 2 they pass
  and overlap; 4-7 the planted foot slides up 1 px a frame (57-63, 56-62, 55-61, 54-60) while the other lands. Boots at standing size, translated by whole pixels, match 84-100% for the planted foot.
- Arms swing 1-2 px with the elbow almost still. Pauldrons do NOT swing: they stay on the chest picture.
- No sub-pixel animation at this size: pixel artists advise whole-pixel moves for small sprites [8], and the officials do exactly that. Any tone that changes on a rigid part is flicker.

## 10. From 3D or a big drawing to 32 px: what is known to work
1. Projection: view the ground flat, shear height up and left equally (Blender: a lattice or matrix, not a tilted camera) [3][4]. Reflect south to get east.
2. Render at the final size, 1 sample, no antialiasing, view transform "Standard", emission or hand-picked flat colours [6]. Dead Cells does this with cel shading over normal maps
   for figures of 50 px, and lives with flicker [5]. At 32 px do not: render ONE pose, then paste (section 1).
3. Better at this size: render big (8x), label every pixel by part and tone, then let each output pixel take the MAJORITY label, thin things (trim, visor, horns, seams) having priority. That is the
   spirit of Kopf's content-adaptive kernels (sharp, connected lines) [9] and Gerstner's superpixels with a palette optimised in LAB, chroma x 1.1 at the end [7]. Plain bicubic washes out, nearest speckles [7].
4. Rotating a small sprite: RotSprite (Scale2x three times with similar colours counted as equal, rotate, nearest sample, restore lone details) [10]; then redraw the outline and merge clusters under 3 px. Avoid it for multiples of 90 degrees.
5. Sprite stacking (slices, each shifted) is exactly Tibia's projection if slice h is drawn at (-h, -h) x a constant. Good for solid shapes: domes, shields, barrels, blades. It smears thin parts and cannot do overhangs [11]; repaint outline and tones after it.
6. Always finish with: ramp of 5-6 tones, 1 px black rim, inner lines, removal of lone pixels, then a person's eye at 1x and 2x.

## 11. Common ground with the craft books
- Clusters, not pixels, are the unit; lone pixels read as noise; banding is when neighbouring bands end on the same pixel; pillow shading is darkening from the middle without a light [2].
- Tibia: black outline, light from the top left going down to the south-east, light strongest on the fattest part of a form, small palette ("if 4 colours do not work, 40 will not") [1].
- Inner lines may be lighter than the outline, one shade darker than their area, broken where light falls; between two parts take the nearer part's colour [12].
- CipSoft calls its graphics crisp, "not 100% hardcore pixel art", with every pixel kept recognisable; 3D, vector or painted pictures scaled down are named as possible starts [13]. No CipSoft tutorial on outfits was found.

## 12. Ten-second check of your sheet
[ ] east == south transposed  [ ] helmet and chest identical in all steps after the table's shift  [ ] rim 1 px black, closed  [ ] 5-6 tones per material  [ ] pauldron beside the head, framed
[ ] belt 1 px  [ ] toes light  [ ] waist dark  [ ] no ring-shaped light  [ ] lone 18-25% (plate)  [ ] at 1x: head, shoulder, waist, boots

## Sources
1. OTLand, yellowhat's tutorial thread: https://otland.net/threads/yellowhats-tutorial-thread.190851/
2. Pixel Joint, The Pixel Art Tutorial: https://pixeljoint.com/forum/forum_posts.asp?TID=11299
3. OTLand, creature perspective tutorial (skew 45 degrees to the upper left): https://otland.net/threads/sprite-creature-perspective-tutorial.8824/latest
4. OTLand, Tibia sprites in Blender with a lattice (no numbers given): https://otland.net/goto/post?id=2445802
5. Dead Cells' 3D pipeline, T. Vasseur, translation: https://habr.com/post/416589
6. BNPR, Pixel art basics in Blender: https://bnpr.gitbook.io/bnpr/pixel-art/pixel-art-basics
7. Gerstner et al. 2012, Pixelated Image Abstraction: https://cragl.cs.gmu.edu/pixelate/pixelated_image_abstraction.pdf
8. Pixel Joint, thread on sub-pixel animation of a small sprite: https://pixeljoint.com/forum/printer_friendly_posts.asp?TID=16389
9. Kopf, Shamir, Peers 2013, Content-Adaptive Image Downscaling: https://johanneskopf.de/publications/downscaling
10. RotSprite: https://en.wikipedia.org/wiki/Pixel-art_scaling_algorithms
11. Sprite stacking (search summaries only): https://sozai.app/transcript/sprite-stacking-explained-3d-illusion/index.md , https://forum.defold.com/t/stacking-2d-sprites-vs-3d/67723
12. Lospec, Pixel art outlines 2: https://lospec.com/articles/pixel-art-outlines-part-2-using-color
13. CipSoft, "Tibia is Made of Pixels" (page refused the download; read through search extracts): https://www.tibia.com/news/?subtopic=newsarchive&id=2590
