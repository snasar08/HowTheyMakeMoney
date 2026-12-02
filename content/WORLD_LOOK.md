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

## Not done yet / known weak
- Not rendered end to end in the cloud before Dec 2 03:50 UTC; the place dissolve was never checked in a real video.
- Farm barn and some sets (throne, stage, showroom) still flat; running sports acts keep the hero ~16-18% tall.
- Kenney Roads/Suburban/Industrial packs ARE added (Dec 2, toon/public/models/roads, suburban, industrial; GLB + Textures/colormap.png) but not wired in yet: roads tiles under town/street, suburban houses for home/neighbourhood scenes, industrial for factory/warehouse sets (register in models.ts like the city kit).
- The look is not live on main until a cloud test is checked every scene. When clean: fast-forward main, send Sam small copies (540 wide, crf 28).

## Model packs on disk (Kenney CC0, toon/public/models/<folder>, GLB + Textures/colormap.png)
Wired in: city, car-kit, toy-car-kit, furniture, food-kit, space, survival.
Added Dec 2, NOT wired in yet (register in models.ts like the city kit, then use in sets/town):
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
