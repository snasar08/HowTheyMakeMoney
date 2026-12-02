# World look (Sam, Dec 1 2026)

Target: our Shorts should look like they come from the same creator as
- Ricks Clips "The Window That Breaks Japan's Gambling Law" (youtube.com/shorts/eQR3pgMiUF0)
- ThatStickmanExplains "Why the Best Mechanic in Town Went Broke" (youtube.com/shorts/wL3Fg5sBeK4)
Sam's words: "copy his quality and film style the way there's a world ... characters are still ours".

## What the references do
- 2D toon characters inside a REAL 3D world: textured streets, shops, garages, deep interiors (long aisles to a vanishing point), cars, sky, background people.
- Camera always moving: establishing wides when arriving in a new place, slow push-ins, pull-backs, cranes; place changes by camera move / crossfade / whip, rarely a hard cut.
- Characters ~25-40% of frame height, on a third, the place visible; close-ups only as reaction beats.
- 2-3 characters together, extras in the background, foreground people partly in frame.
- Text lives in the world: signs, boards, notices, screens that write themselves on the word. No floating cards, no top title.
- Captions: bold white, thin black outline + shadow, no box, 1-3 words, ~70% down the frame.
- Light: warm pools, bright doorway/window, darker corners, one colour mood per place (warm gold interior / cool night blue / neon).
- Story: every thing named is shown literally; cast set up by costume colour and place; a small detail planted early and paid off at the end; ending returns to the opening place or shows the payoff.

## State (branch world-look)
Built Dec 1 by 3 helpers (camera / world+light / captions+flow) then review rounds 1-5 (logs in this branch's history; summary):
- toon/src/videos/afterhour/town.ts (day town + night neon street from Kenney kits + Poly Haven skies), world.ts (skyline/extras dressing for sports sets etc.), hall.ts (deep halls behind interiors), crowd.ts (background people, realistic skin tones), detail.ts (wall/floor detail), worldtext.ts (signs hang indoors / stand outdoors, write-on letters), grade.ts MOOD per place.
- Camera: Ah.tsx fovOf/moveOf/arrival crane/minSize/ROOM_HALF, mirrored in pipeline/facemap.py; pipeline/toon.py ah_world (shot recipes: wide/mid/close, close beats 2 in 8), ah_variety (no repeated pictures), ah_camera (arrival flag), ah_one_plate, ah_name_sign, ah_motif (script field "motif": {"thing": "...", "plant": n}).
- Captions: pipeline/render.py draw_caption (CAP_BASE 1380), no top banner (NAME_BANNER=on restores), place dissolve _place_dissolve (PLACE_FADE=off disables).
- Guards: pipeline/guard_layout.py hero_problems (hero in frame, face visible, >=19% height).
- Writer guide: content/WRITER_GUIDE.md section 2b (story shapes: second-person loophole explainer, fable with a cast and a callback).

## Dec 2: cloud-checked and live on main (a5bc116)
- Tests: r6 (fdade2f, release toon-test-r6), kits (6c8cc90, toon-test-kits), r7 (2d2f5ef, toon-test-r7); the 8 ids 170 198 177 095 101 139 190 201. r7: guard_frames clean on all 8.
- Round 1 (r6): found 198 dark "remember..." end (lens inside a parked taxi) + taxi blocking "pressure"; 177/201 flythrough cone trees filling half the frame; 201 insert with a headless torso.
  Fixed: Ah.tsx pickHidden hides what the lens sits in / beside; plain-shot blocker test also tries the variety swing (alt) and pulled-back lenses; pov3d.ts trees stay off the route/roads and hide within 3 m of the lens; toon.py _insert_cam rejects head-out-body-in framings (facemap hero_view "body"). Checked in r7: all gone.
- Round 2 (r7): clean. Minor: 201 "back to the" head touches the top edge for a moment during a jump act.
- Kenney packs wired (kits.ts, models.ts makeKitPiece, index.kits.json): roads under town/street, castle on throne, arena on stage, shop + city storefronts on showroom/store, factory + industrial on factory, nature on farm; new places port / station / arcade / themepark / suburb, mapped from script words in pipeline/toon.py ah_kit_place.
  Kit rounds (toon-stills): port hull wall -> ship moved/smaller (harbour reads); suburb fence beside the hero -> kitClear (runs last in makeSet) keeps the hero spot and camera lane clear in the kit-built places.
- toon-stills results now land on toon-stills-results-<run_number>-<run_id> (old names collided).

## Not done yet / known weak
- Throne: castle walls sit at the sides; a medium shot still reads as the purple machinery backdrop. Needs a castle back wall / gate behind the throne.
- Throne room (Dec 2 stills run 70): the castle back wall was tried and reverted: every view (ws, ms, hi, wideL, wideR, lo) is filled by the GPU throne itself (black fan blocks), so the wall never shows. The "machine" look IS the throne; making it a royal/castle throne is an art decision for Sam.
- Running sports acts keep the hero ~16-18% tall. Farm barn still flat-ish.
- The 8 test ids never use port / station / arcade / themepark / suburb: only stills checked them; watch the first real Short that does.
- Main has the look; send Sam small copies (540 wide, crf 28) of the toon-test-r7 videos.

## Model packs on disk (Kenney CC0, toon/public/models/<folder>, GLB + Textures/colormap.png)
Wired in: city, car-kit, toy-car-kit, furniture, food-kit, space, survival.
Added Dec 2, wired in Dec 2 (kits.ts; racing, retro-urban and holiday are registered but not used by a set yet):
- roads, suburban, industrial: street tiles, houses/neighbourhoods, factories/warehouses
- mini-shop: small shop interiors and counters (store/brand topics)
- factory: conveyor belts, machines (how-it's-made topics)
- castle: walls, towers, throne-room pieces (kings, history, the flat throne set)
- arcade: arcade machines, claw machines (game/arcade money topics)
- nature: trees, rocks, fields, rivers (farm, outdoors, travel)
- train, watercraft, racing: trains/stations, boats/ports, race tracks
- coaster: theme-park rides (theme-park money topics)
- arena: small stadium/stage pieces (sports, concerts, the flat stage set)
- retro-urban: old brick town (history, "back then" scenes)
- holiday: seasonal props (holiday-season topics)
When a script's place matches one of these, build the set from the pack instead of flat boxes.
