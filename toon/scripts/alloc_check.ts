// usage: deno run -A toon/scripts/alloc_check.ts '<json: {parts:[{cls,cands:[{dd,yaw}]}], aim?}>'  -> prints {pick, yaws, gap}   (tests/test_world_angle_alloc.py)
import { allocateAngles, minGap } from "../src/videos/afterhour/angleAlloc.ts";
const j = JSON.parse(Deno.args[0]);
const pick = allocateAngles(j.parts, j.aim);
const yaws = pick.map((k: number, i: number) => j.parts[i].cands[k].yaw);
console.log(JSON.stringify({ pick, yaws, gap: minGap(j.parts.map((p: any) => p.cls), yaws) }));
