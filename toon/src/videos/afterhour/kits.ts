// Dec 2 (Sam): the Kenney CC0 kit packs (toon/public/models/<pack>, registered as k_<pack>_<piece> by toon/scripts/kits_index.py) turn the flat
// sets into real modular 3D places, restyled like every library model (models.ts: cel shading + ink outline):
//   upgrades:  town/street (road tiles, traffic lights, street lamps), throne (castle walls, towers, banners), stage (arena columns, statues, bleachers),
//              showroom + store (mini-shop + city-commercial pieces), factory (factory machines inside, industrial plant outside), farm (nature crops/trees)
//   new sets:  port (watercraft + containers), station (train + rails + platform), arcade, themepark (coaster kit), suburb (suburban houses + road tiles), oldtown (old European piazza from the Retro Urban kit)
// Pieces load only when a shot uses the set (KIT_MODELS via Ah.tsx); a missing or failed piece is skipped, never fatal (makeKitPiece returns null).
// Rule for every placement: keep the hero zone clear (|x| < 2.6 for z > -2.6) so nothing ever covers a face.
import * as THREE from "three";
import { toonMat, paintMat, canvasTex, seeded } from "./common";
import { makeKitPiece } from "./models";
import { skyDome } from "./town";
import type { SetObj } from "./sets";

type V3 = [number, number, number];
const PI = Math.PI;

/** one kit piece at `unit` metres per pack unit, base on y, turned ry; returns null when not loaded */
const kp = (g: THREE.Object3D, name: string, unit: number, x: number, y: number, z: number, ry = 0) => {
  const m = makeKitPiece(name, unit); if (!m) return null;
  m.position.set(x, y, z); m.rotation.y = ry; g.add(m); return m;
};
const flat = (g: THREE.Object3D, w: number, d: number, mat: THREE.Material, x: number, y: number, z: number) => {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat); m.rotation.x = -PI / 2; m.position.set(x, y, z); m.receiveShadow = true; g.add(m); return m;
};
const box = (g: THREE.Object3D, w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; g.add(m); return m;
};
const glowBar = (g: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, k = 2.2) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(col).multiplyScalar(k) })); m.position.set(x, y, z); m.userData.noFly = true; g.add(m); return m;
};
const lights = (hemi: [string, string, number], key: [string, number, V3], pts: Array<[string, number, V3, number?]> = [], ext = 14) => {
  const L: THREE.Light[] = [new THREE.HemisphereLight(hemi[0], hemi[1], hemi[2] * 0.62)];
  const d = new THREE.DirectionalLight(key[0], key[1] * 1.05); d.position.set(...key[2]); d.target.position.set(0, 0, 0); d.target.updateMatrixWorld();
  d.castShadow = true; d.shadow.mapSize.set(2048, 2048);
  const c = d.shadow.camera; c.left = -ext; c.right = ext; c.top = ext; c.bottom = -ext; c.near = 1; c.far = 70;
  d.shadow.bias = -0.0006; d.shadow.normalBias = 0.03; d.shadow.radius = 4; L.push(d);
  pts.forEach(([col, i, pos, dist]) => { const l = new THREE.PointLight(col, i * 0.35, dist ?? 14, 2); l.position.set(...pos); L.push(l); });
  return L;
};
const noise = (base: string, dots: string[], n: number, seed: number, rx: number, ry: number) => {
  const t = canvasTex(256, 256, (c) => { c.fillStyle = base; c.fillRect(0, 0, 256, 256); const r = seeded(seed); for (let i = 0; i < n; i++) { c.fillStyle = dots[Math.floor(r() * dots.length)]; c.fillRect(r() * 256, r() * 256, 2 + r() * 5, 2 + r() * 4); } });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); return t;
};
const clearOfHero = (x: number, z: number) => !(Math.abs(x) < 2.6 && z > -2.6);

// ---------------- model lists per set (loaded up front only when a shot uses that set) ----------------
const HOUSES = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p"].map((c) => `k_suburb_building_type_${c}`);
export const KIT_MODELS: Record<string, string[]> = {
  town: ["k_roads_road_straight", "k_roads_road_crossroad", "k_roads_traffic_light", "k_roads_light_curved", "k_roads_road_sign_stop", "k_roads_construction_cone", "k_roads_dumpster"],
  street: ["k_roads_road_straight", "k_roads_road_crossroad", "k_roads_traffic_light", "k_roads_light_curved", "k_roads_dumpster"],
  throne: ["k_castle_wall", "k_castle_wall_pillar", "k_castle_tower_square_base", "k_castle_tower_square_mid_windows", "k_castle_tower_square_top_roof", "k_castle_flag_banner_long", "k_castle_flag_wide", "k_castle_gate", "k_castle_stairs_stone"],
  stage: ["k_arena_column", "k_arena_statue", "k_arena_stairs", "k_arena_banner", "k_arena_border_straight", "k_arena_trophy"],
  showroom: ["k_shop_column", "k_shop_wall_window", "k_shop_display_flowers", "k_shop_display_small", "storefront", "cornershop", "bigstore"],
  store: ["k_shop_freezers_standing", "k_shop_shopping_cart", "k_shop_cash_register_self", "k_shop_display_bread", "k_shop_display_flowers", "k_shop_shelf_end", "k_shop_bottle_return", "k_shop_shopping_basket"],
  factory: ["k_fac_robot_arm_a", "k_fac_robot_arm_b", "k_fac_machine", "k_fac_hopper_high_round", "k_fac_catwalk_straight", "k_fac_screen_hanging_wide", "k_fac_box_large",
    "k_ind_building_a", "k_ind_building_c", "k_ind_building_f", "k_ind_building_k", "k_ind_chimney_large", "k_ind_detail_tank_large", "k_ind_water_tower"],
  farm: ["k_nat_crops_corn_stage_d", "k_nat_crops_wheat_stage_b", "k_nat_crop_pumpkin", "k_nat_tree_oak", "k_nat_tree_default", "k_nat_tree_fat", "k_nat_flower_red_a", "k_nat_flower_yellow_a", "k_nat_stump_round", "k_nat_rock_large_a"],
  port: ["k_boat_ship_cargo_a", "k_boat_ship_cargo_b", "k_boat_boat_tug_a", "k_boat_boat_speed_a", "k_boat_boat_sail_a", "k_boat_cargo_container_a", "k_boat_cargo_container_b", "k_boat_cargo_container_c",
    "k_boat_cargo_pile_a", "k_boat_buoy", "k_ind_building_f", "k_ind_detail_tank_large", "k_ind_water_tower", "k_ind_building_c"],
  station: ["k_train_train_electric_city_a", "k_train_train_electric_city_b", "k_train_train_locomotive_passenger_a", "k_train_railroad_rail_straight", "k_train_track",
    "k_coaster_bench", "k_roads_light_square", "k_ind_building_a", "k_ind_building_f", "midrise", "officeblock", "glassoffice"],
  arcade: ["k_arcade_arcade_machine", "k_arcade_claw_machine", "k_arcade_air_hockey", "k_arcade_dance_machine", "k_arcade_pinball", "k_arcade_basketball_game",
    "k_arcade_prize_wheel", "k_arcade_ticket_machine", "k_arcade_vending_machine", "k_arcade_prizes", "k_arcade_cash_register"],
  themepark: ["k_coaster_coaster_hanging_looping", "k_coaster_coaster_hanging_straight", "k_coaster_coaster_hanging_straight_hill_complete", "k_coaster_coaster_hanging_corner_large",
    "k_coaster_support_large", "k_coaster_park_entrance", "k_coaster_stall_food", "k_coaster_stall_drinks", "k_coaster_stall_information", "k_coaster_tree", "k_coaster_tree_large",
    "k_coaster_bench", "k_coaster_trash", "k_coaster_flowers", "k_coaster_path_straight", "k_coaster_ride_entrance", "k_coaster_train_monorail"],
  suburb: [...HOUSES, "k_suburb_tree_large", "k_suburb_tree_small", "k_suburb_driveway_long",
    "k_roads_road_straight", "k_roads_light_curved", "sedan", "hatchback", "suv", "van"],
  oldtown: ["k_retro_wall_a", "k_retro_wall_a_window", "k_retro_wall_a_door", "k_retro_wall_a_painted", "k_retro_wall_b_window", "k_retro_wall_b_door", "k_retro_wall_a_flat_window",
    "k_retro_wall_a_roof", "k_retro_wall_a_roof_slant", "k_retro_wall_b_roof_slant", "k_retro_wall_a_corner_painted", "k_retro_door_type_a", "k_retro_door_type_b",
    "k_retro_detail_awning_wide", "k_retro_detail_awning_small", "k_retro_balcony_type_a", "k_retro_window_wide_type_a", "k_retro_detail_bench", "k_retro_detail_light_single",
    "k_retro_detail_light_double", "k_retro_tree_park_large", "k_retro_tree_large", "k_retro_tree_shrub"],
};
export const KIT_SETS = ["port", "station", "arcade", "themepark", "suburb", "oldtown"] as const;
export const KIT_OUTDOOR = ["port", "station", "themepark", "suburb", "oldtown"];

// ---------------- upgrades of the existing sets (added after the hand-built set, before dressing) ----------------
const roads = (s: SetObj, night: boolean) => {
  const g = new THREE.Group(); g.userData.kit = "roads"; s.root.add(g);
  // 7.2 m road tiles from the crossing back to the vanishing point: their top sits just under the painted lines (0.011+) and above the old road plane
  const W = 7.2, top = 0.008;
  for (let i = 0; i < 12; i++) { const z = 4.4 - i * W; const t = kp(g, i === 4 ? "k_roads_road_crossroad" : "k_roads_road_straight", W, 0, 0, z, PI / 2); if (t) { const b = new THREE.Box3().setFromObject(t); t.position.y += top - b.max.y; } }
  // traffic lights at the crossing, curved street lamps down both sidewalks
  kp(g, "k_roads_traffic_light", 9, -4.3, 0.22, -6.4, PI / 2); kp(g, "k_roads_traffic_light", 9, 4.3, 0.22, -2.2, -PI / 2);
  for (let i = 0; i < 4; i++) for (const sx of [-1, 1]) kp(g, "k_roads_light_curved", 9.5, sx * 4.4, 0.22, -12 - i * 13 + (sx > 0 ? 6 : 0), sx > 0 ? PI : 0);
  if (!night) { kp(g, "k_roads_road_sign_stop", 4.4, 4.6, 0.22, -7.2, -PI / 2); kp(g, "k_roads_construction_cone", 1.6, -3.0, 0, -14); kp(g, "k_roads_construction_cone", 1.6, -2.4, 0, -15.5); }
  kp(g, "k_roads_dumpster", 2.2, 5.4, 0.22, -17, -PI / 2);
};

const throne = (s: SetObj) => {
  const g = new THREE.Group(); s.root.add(g);
  const U = 3.0;   // castle wall = 3.9 m tall
  // stone castle walls lining both sides of the hall, with pillars between them and long banners hanging on them
  for (const sx of [-1, 1]) {
    for (let i = 0; i < 4; i++) kp(g, "k_castle_wall", U, sx * 9.2, 0, 1.5 - i * 3.0, PI / 2);
    for (let i = 0; i < 5; i++) kp(g, "k_castle_wall_pillar", U, sx * 9.0, 0, 3.0 - i * 3.0, 0);
    for (const z of [0, -6]) kp(g, "k_castle_flag_banner_long", 2.0, sx * 8.5, 0.3, z, sx > 0 ? -PI / 2 : PI / 2);
  }
  // two square towers in the back corners (base + windowed middle + roof), a stone stair to the gate
  for (const sx of [-1, 1]) {
    let y = 0;
    for (const p of ["k_castle_tower_square_base", "k_castle_tower_square_mid_windows", "k_castle_tower_square_mid_windows", "k_castle_tower_square_top_roof"]) {
      const m = kp(g, p, U, sx * 7.4, y, -8.6, 0); if (!m) break; y += new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3()).y;
    }
    kp(g, "k_castle_flag_wide", 2.2, sx * 4.8, 5.6, -10.2, 0);
  }
};

const stage = (s: SetObj) => {
  const g = new THREE.Group(); s.root.add(g);
  // stone arena columns down both sides, statues on the wings, bleacher stairs behind the crowd barrier sides, banners on the columns
  for (const sx of [-1, 1]) {
    for (const z of [-9.4, -5.0, -0.8]) { kp(g, "k_arena_column", 7, sx * 10.6, 0, z, 0); kp(g, "k_arena_banner", 3.4, sx * 10.1, 1.8, z, sx > 0 ? -PI / 2 : PI / 2); }
    kp(g, "k_arena_statue", 2.4, sx * 9.6, 0, -11.8, 0);
    for (let i = 0; i < 3; i++) kp(g, "k_arena_stairs", 3.2, sx * (12.2 + i * 0.0), i * 1.6, 2.5 + i * 3.2, sx > 0 ? -PI / 2 : PI / 2);
    for (let i = 0; i < 4; i++) kp(g, "k_arena_border_straight", 3, sx * 6.2, 0, -11.2 + i * 0, 0);
  }
};

const showroom = (s: SetObj) => {
  const g = new THREE.Group(); s.root.add(g);
  // tall glass bays on both side walls with real shopfronts across the road behind them, square columns, flower displays
  for (const sx of [-1, 1]) {
    for (let i = 0; i < 5; i++) kp(g, "k_shop_wall_window", 4.4, sx * 13.6, 0, 2.4 - i * 4.4, PI / 2);
    for (const z of [-9.6, -4.6, 0.4]) kp(g, "k_shop_column", 9, sx * 11.6, 0, z, 0);
    kp(g, "k_shop_display_flowers", 1.8, sx * 10.4, 0, -1.8, sx > 0 ? -PI / 2 : PI / 2);
    const row = sx < 0 ? ["storefront", "cornershop", "bigstore"] : ["bigstore", "storefront", "cornershop"];
    row.forEach((n, i) => { const m = makeKitPiece(n, 1); if (!m) return; const b = new THREE.Box3().setFromObject(m), k = 11 / Math.max(0.01, b.getSize(new THREE.Vector3()).y); m.scale.multiplyScalar(k); m.position.set(sx * 24, 0, 4 - i * 11); m.rotation.y = sx > 0 ? -PI / 2 : PI / 2; g.add(m); });
  }
  kp(g, "k_shop_display_small", 1.6, 5.6, 0, 1.2, -0.4);
};

const store = (s: SetObj) => {
  const g = new THREE.Group(); s.root.add(g);
  // standing freezers along the back corners, carts and baskets near the front, a self-checkout, bread and flower displays, bottle return
  for (let i = 0; i < 2; i++) kp(g, "k_shop_freezers_standing", 2.6, -6.2 + i * 0, 0, -8.6 + i * 2.6, PI / 2);
  kp(g, "k_shop_shopping_cart", 1.15, 4.4, 0, 2.6, -0.5); kp(g, "k_shop_shopping_cart", 1.15, 5.2, 0, 1.6, -0.3);
  kp(g, "k_shop_shopping_basket", 0.55, -4.4, 0, 3.4, 0.4);
  kp(g, "k_shop_cash_register_self", 2.0, 5.6, 0, -1.6, -PI / 2);
  kp(g, "k_shop_display_bread", 2.2, -4.9, 0, -0.6, PI / 2);
  kp(g, "k_shop_display_flowers", 2.0, 0, 0, -8.2, 0);
  kp(g, "k_shop_bottle_return", 2.0, 6.4, 0, -8.4, -PI / 2);
  for (const sx of [-1, 1]) kp(g, "k_shop_shelf_end", 2.2, sx * 3.25, 0, -2.6, 0);
};

const factory = (s: SetObj) => {
  const g = new THREE.Group(); s.root.add(g);
  // inside: two more robot arms, machines and hoppers along the side walls, a hanging status screen
  kp(g, "k_fac_robot_arm_b", 1.0, -7.8, 0, -1.6, 0.4); kp(g, "k_fac_robot_arm_a", 1.0, 7.4, 0, -1.8, -0.5);
  for (const [x, z, ry] of [[-11.8, -5.6, PI / 2], [11.8, -5.6, -PI / 2], [-11.8, 1.2, PI / 2]] as V3[]) kp(g, "k_fac_machine", 1.6, x, 0, z, ry);
  kp(g, "k_fac_hopper_high_round", 1.4, 11.6, 0, 1.4, 0);
  kp(g, "k_fac_screen_hanging_wide", 2.6, 0, 6.2, -8.4, 0);
  for (const [x, z] of [[-6.2, 2.4], [6.6, 2.6]] as Array<[number, number]>) kp(g, "k_fac_box_large", 0.9, x, 0, z, 0.3);
  // outside the tall windows: an industrial plant (sheds, tanks, a water tower, chimneys) for parallax depth
  const ZO = -26;
  [["k_ind_building_a", -15, 7], ["k_ind_building_f", -5, 8], ["k_ind_building_c", 8, 7], ["k_ind_building_k", 17, 6]].forEach(([n, x, u], i) => kp(g, n as string, u as number, x as number, 0, ZO - (i % 2) * 5, 0));
  kp(g, "k_ind_detail_tank_large", 5, -10, 0, ZO + 6); kp(g, "k_ind_detail_tank_large", 5, 12, 0, ZO + 7, 0.6);
  kp(g, "k_ind_water_tower", 7, 0, 0, ZO - 9); kp(g, "k_ind_chimney_large", 8, 13, 0, ZO - 8);
};

const farm = (s: SetObj) => {
  const g = new THREE.Group(); s.root.add(g);
  // corn rows on the far end of the ploughed field (left), wheat on the right behind the young crops, pumpkins by the road
  for (let r = 0; r < 6; r++) for (let k = 0; k < 9; k++) kp(g, "k_nat_crops_corn_stage_d", 1.5, -5.0 - r * 1.3, 0, -17 - k * 1.2, (r * 9 + k) * 0.7);
  for (let r = 0; r < 4; r++) for (let k = 0; k < 7; k++) kp(g, "k_nat_crops_wheat_stage_b", 1.4, 5.2 + r * 1.2, 0, -6.8 - k * 1.1, (r + k) * 0.9);
  for (const [x, z] of [[-3.0, 4.6], [-3.4, 5.4], [3.2, 5.0]] as Array<[number, number]>) kp(g, "k_nat_crop_pumpkin", 0.9, x, 0, z, x);
  // real trees at several depths, flowers along the fences, a stump and a boulder
  const trees: Array<[string, number, number, number]> = [["k_nat_tree_oak", -9.5, -1.5, 5.2], ["k_nat_tree_default", 14, -7, 6], ["k_nat_tree_fat", -16, -9, 5.6], ["k_nat_tree_oak", 18, -17, 6.4], ["k_nat_tree_default", -20, -20, 7]];
  for (const [n, x, z, u] of trees) kp(g, n, u, x, 0, z, x * 0.3);
  for (let i = 0; i < 8; i++) for (const sx of [-1, 1]) kp(g, i % 2 ? "k_nat_flower_red_a" : "k_nat_flower_yellow_a", 0.8, sx * 2.75, 0, 3.4 - i * 1.6, i);
  kp(g, "k_nat_stump_round", 1.2, -6.6, 0, 2.6); kp(g, "k_nat_rock_large_a", 2.2, 7.2, 0, 6.0, 0.4);
};

const UPGRADE: Record<string, (s: SetObj) => void> = {
  town: (s) => roads(s, false), street: (s) => roads(s, true), throne, stage, showroom, store, factory, farm,
};
/** add the kit pieces to a hand-built set (sets.ts makeSet, right after BUILD); a failure only logs */
export const kitSet = (name: string, s: SetObj) => {
  const f = UPGRADE[name];
  if (f) try { f(s); } catch (e) { console.warn("kit failed", name, String(e)); }
};
/** run last in makeSet (after the dressing and the extras): see clearLane */
export const kitClear = (name: string, s: SetObj) => {
  if ((KIT_SETS as readonly string[]).includes(name)) try { clearLane(s.root); } catch (e) { console.warn("kit clear failed", name, String(e)); }
};
/** Dec 2 cloud stills (suburb fence beside the hero, twice): in the kit-built places nothing taller than an ankle stands on the hero's spot or in the
 *  lane between him and the camera (|x| < 2.4, z from -2.2 to 12). Floors, roads and big backdrops (footprint > 7 m) stay. */
const _cb = new THREE.Box3(), _cs = new THREE.Vector3();
const clearLane = (root: THREE.Object3D) => {
  root.updateMatrixWorld(true);
  const drop: THREE.Object3D[] = [];
  const visit = (n: THREE.Object3D) => {
    if ((n as THREE.Light).isLight) return;
    _cb.setFromObject(n); if (_cb.isEmpty()) return; _cb.getSize(_cs);
    if (_cb.max.y < 0.25) return;
    if (!(_cb.max.x > -2.4 && _cb.min.x < 2.4 && _cb.max.z > -2.2 && _cb.min.z < 12)) return;
    if (Math.max(_cs.x, _cs.z) > 7) {
      if (_cs.y > 0.25 && _cs.y < 3 && Math.min(_cs.x, _cs.z) < 1.5) { drop.push(n); return; }   // Dec 2 stills r4: a long fence / low wall line crossing the lane is not a backdrop
      if (_cs.y > 0.3) n.children.slice().forEach(visit); return;   // big groups: look inside; flat floors / roads stay
    }
    drop.push(n);
  };
  root.children.slice().forEach(visit);
  drop.forEach((n) => n.parent?.remove(n));
};

// ---------------- new sets built from the kits ----------------
const ground = (g: THREE.Group, col: string, dots: string[], w = 260, d = 260, z = -60, seed = 5) => flat(g, w, d, paintMat("#ffffff", { map: noise(col, dots, 900, seed, w / 12, d / 12) }), 0, -0.01, z);

/** a container port: concrete quay, a moored cargo ship, stacked containers, tug and boats on the water, tanks and sheds across the harbour */
export function port(): SetObj {
  const g = new THREE.Group();
  skyDome(g, false, 0.6);
  // quay (z > -3) and water (z < -3); the quay edge has a dark kerb and bollards
  flat(g, 120, 40, paintMat("#ffffff", { map: noise("#b8b4aa", ["#a9a59b", "#c6c2b8", "#9d998f"], 900, 31, 10, 4) }), 0, 0, 16);
  box(g, 120, 0.4, 0.5, toonMat("#4a4a52"), 0, 0.2, -3.25);
  const water = canvasTex(256, 256, (c) => { c.fillStyle = "#2f7fc0"; c.fillRect(0, 0, 256, 256); const r = seeded(9); for (let i = 0; i < 120; i++) { c.fillStyle = r() < 0.5 ? "#4a9bd8" : "#2a6fa8"; c.fillRect(r() * 256, r() * 256, 18 + r() * 30, 2); } });
  water.wrapS = water.wrapT = THREE.RepeatWrapping; water.repeat.set(20, 20);
  flat(g, 400, 300, paintMat("#ffffff", { map: water }), 0, -0.9, -153);
  for (let i = -6; i <= 6; i++) { if (Math.abs(i * 4) < 3) continue; const b = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.28, 0.6, 10), toonMat("#2c2c34")); b.position.set(i * 4, 0.3, -2.6); b.castShadow = true; g.add(b); }
  for (let i = 0; i < 18; i++) box(g, 0.14, 0.02, 1.6, toonMat("#f2c230"), -14 + i * 1.6, 0.012, 6.5).rotation.y = PI / 2;   // painted lane line
  // the cargo ship along the quay, a second one further out, a tug, a speed boat, a sail boat, buoys
  kp(g, "k_boat_ship_cargo_a", 2.4, -16, -0.9, -24, PI / 2 + 0.35);   // Dec 2 stills: behind the hero its hull was a flat navy wall; off to the left the harbour shows
  kp(g, "k_boat_ship_cargo_b", 3.4, 24, -0.9, -38, PI / 2 + 0.3);
  kp(g, "k_boat_boat_tug_a", 2.4, 18, -0.9, -8, -PI / 2);
  kp(g, "k_boat_boat_speed_a", 1.6, -18, -0.9, -16, 0.8); kp(g, "k_boat_boat_sail_a", 2.0, -30, -0.9, -30, 0.3);
  for (const [x, z] of [[-10, -22], [8, -24], [30, -20]] as Array<[number, number]>) kp(g, "k_boat_buoy", 1.6, x, -0.9, z);
  // container stacks on both sides of the hero (2-3 high), a loose pile further back
  const cs = ["k_boat_cargo_container_a", "k_boat_cargo_container_b", "k_boat_cargo_container_c"];
  const stack = (x: number, z: number, n: number, seed: number) => { let y = 0; for (let i = 0; i < n; i++) { const m = kp(g, cs[(seed + i) % 3], 2.4, x, y, z, PI / 2 + (i % 2) * 0.04); if (!m) return; y += new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3()).y; } };
  stack(-7.5, 1.2, 3, 0); stack(-7.5, 4.4, 2, 1); stack(-12.5, 0.4, 3, 2); stack(7.6, 0.8, 2, 1); stack(7.6, 4.0, 3, 0); stack(12.6, 2.0, 3, 2);
  kp(g, "k_boat_cargo_pile_a", 4.6, 17, 0, 6, 0.4);
  // across the harbour: tanks, sheds and a water tower (parallax depth)
  const far: Array<[string, number, number, number]> = [["k_ind_building_f", -40, -70, 10], ["k_ind_detail_tank_large", -22, -66, 7], ["k_ind_water_tower", -8, -74, 9], ["k_ind_building_c", 12, -72, 9], ["k_ind_detail_tank_large", 34, -68, 8]];
  for (const [n, x, z, u] of far) kp(g, n, u, x, 0, z, 0);
  flat(g, 160, 30, paintMat("#ffffff", { map: noise("#a4a09a", ["#96928c", "#b0aca4"], 300, 33, 12, 3) }), 0, 0.0, -72);
  const L = lights(["#e8f4ff", "#8aa0b0", 1.35], ["#fff2d8", 2.6, [-8, 16, 10]], [["#ffffff", 20, [0, 6, 6], 22]], 18);
  return { root: g, lights: L, fog: new THREE.Fog("#cfe6f6", 50, 160), bg: "#9ccff2",
    spots: { spot: [0, 0, 0], dock: [0, 0, 0], ship: [-16, 4, -24], containers: [-7.5, 2.6, 1.2], water: [0, -0.9, -8], boat: [18, 0.5, -8], sign: [0, 6.5, -9.6] } };
}

/** a train station: platform with a canopy, benches and lamps, a train standing at the platform edge, rails into the distance, the city behind */
export function station(): SetObj {
  const g = new THREE.Group();
  skyDome(g, false, 2.1);
  const conc = paintMat("#ffffff", { map: noise("#c9c4ba", ["#bdb8ae", "#d4cfc5", "#b2ada3"], 900, 41, 6, 4) });
  flat(g, 80, 26, conc, 0, 0, 10);                                          // our platform, top y = 0, edge at z = -3
  box(g, 80, 0.06, 0.6, toonMat("#f2c230"), 0, 0.03, -2.65);                // yellow safety line
  box(g, 80, 1.1, 0.4, toonMat("#8e8a82"), 0, -0.55, -3.2);                 // platform wall down to the track bed
  flat(g, 80, 9, paintMat("#ffffff", { map: noise("#6d655c", ["#7d756a", "#5e574f", "#8a8478"], 900, 43, 8, 1) }), 0, -1.1, -7.5);   // ballast
  flat(g, 80, 40, conc, 0, 0, -32);                                          // far platform
  box(g, 80, 1.1, 0.4, toonMat("#8e8a82"), 0, -0.55, -11.8);
  // two tracks (rail pieces 8.8 m long) and a train on the near one
  for (const tz of [-5.6, -9.4]) for (let i = -5; i <= 5; i++) kp(g, "k_train_railroad_rail_straight", 2.2, i * 8.8, -1.1, tz, PI / 2);
  const cars = ["k_train_train_locomotive_passenger_a", "k_train_train_electric_city_b", "k_train_train_electric_city_a", "k_train_train_electric_city_b"];
  let x = -14; for (const c of cars) { const m = kp(g, c, 2.3, x, -1.0, -5.6, PI / 2); if (!m) continue; x += new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3()).x + 0.3; }
  // canopy: posts and a roof over our platform (behind the hero's head height), benches, lamps
  for (let i = -3; i <= 3; i++) { if (i === 0) continue; box(g, 0.24, 5.2, 0.24, toonMat("#3a4a5a"), i * 4.6, 2.6, 2.2); }
  const roof = box(g, 36, 0.3, 6.4, toonMat("#2f6f8f"), 0, 5.3, 0.6); roof.rotation.x = -0.06;
  glowBar(g, 30, 0.08, 0.2, "#fff4d8", 0, 5.1, -1.6, 1.6);
  for (const bxp of [-6.4, 6.4, -11.2, 11.2]) kp(g, "k_coaster_bench", 2.6, bxp, 0, 3.4, PI);
  for (const lx of [-8.8, 8.8]) kp(g, "k_roads_light_square", 7, lx, 0, 5.2, PI / 2);
  // departures board on a post (worldtext writes on it via the `sign` spot)
  box(g, 0.2, 3.6, 0.2, toonMat("#2c2c34"), 4.6, 1.8, -1.6); box(g, 3.4, 1.2, 0.2, toonMat("#141824"), 4.6, 4.0, -1.6);
  // the city across the tracks
  const city: Array<[string, number, number, number]> = [["midrise", -22, -24, 16], ["k_ind_building_a", -9, -22, 8], ["officeblock", 3, -26, 18], ["glassoffice", 16, -24, 22], ["k_ind_building_f", 28, -22, 7]];
  for (const [n, cx, cz, h] of city) { const m = makeKitPiece(n, 1); if (!m) continue; const b = new THREE.Box3().setFromObject(m); m.scale.multiplyScalar(h / Math.max(0.01, b.getSize(new THREE.Vector3()).y)); m.position.set(cx, 0, cz); g.add(m); }
  const L = lights(["#eef4ff", "#9a9488", 1.3], ["#fff0d0", 2.4, [-9, 15, 9]], [["#fff4d8", 22, [0, 4.6, 1], 16]], 18);
  return { root: g, lights: L, fog: new THREE.Fog("#d6e4ee", 45, 140), bg: "#a8d2f0",
    spots: { spot: [0, 0, 0], platform: [0, 0, 0], train: [-6, 1.2, -5.6], board: [4.6, 4.0, -1.5], sign: [4.6, 4.0, -1.45], rails: [0, -1.1, -9.4] } };
}

/** an arcade: dark carpet with neon shapes, rows of cabinets, claw machines, a prize counter with a ticket wheel, neon strips */
export function arcade(): SetObj {
  const g = new THREE.Group();
  const carpet = canvasTex(256, 256, (c) => { c.fillStyle = "#1a1036"; c.fillRect(0, 0, 256, 256); const r = seeded(51); const cols = ["#ff4da6", "#37e0ff", "#ffd23a", "#7cff6b"]; for (let i = 0; i < 40; i++) { c.strokeStyle = cols[i % 4]; c.lineWidth = 3; c.beginPath(); const x = r() * 256, y = r() * 256; if (i % 3 === 0) c.arc(x, y, 6 + r() * 8, 0, PI * 2); else { c.moveTo(x, y); c.lineTo(x + 14, y + 8); c.lineTo(x + 4, y + 18); } c.stroke(); } });
  carpet.wrapS = carpet.wrapT = THREE.RepeatWrapping; carpet.repeat.set(6, 6);
  flat(g, 24, 30, paintMat("#ffffff", { map: carpet }), 0, 0, -4);
  const wall = toonMat("#2a1a4a");
  box(g, 24, 6, 0.3, wall, 0, 3, -11).castShadow = false;
  for (const sx of [-1, 1]) box(g, 0.3, 6, 28, wall, sx * 7.2, 3, -3).castShadow = false;
  box(g, 24, 0.3, 28, toonMat("#140c28"), 0, 6, -3).castShadow = false;
  for (const [y, c] of [[5.2, "#ff4da6"], [0.4, "#37e0ff"]] as Array<[number, string]>) { glowBar(g, 14, 0.08, 0.08, c, 0, y, -10.8); for (const sx of [-1, 1]) glowBar(g, 0.08, 0.08, 26, c, sx * 7.0, y, -3); }
  for (let i = 0; i < 4; i++) glowBar(g, 0.9, 0.05, 0.9, "#ffd8f0", -4.5 + i * 3, 5.85, -4, 1.4);
  // cabinets along the back wall and both side walls, claw machines and games in islands
  for (let i = 0; i < 7; i++) kp(g, "k_arcade_arcade_machine", 2.6, -5.4 + i * 1.8, 0, -10.0, 0);
  for (const sx of [-1, 1]) for (let i = 0; i < 5; i++) kp(g, i % 2 ? "k_arcade_pinball" : "k_arcade_arcade_machine", 2.6, sx * 6.3, 0, -7.6 + i * 2.0, sx > 0 ? -PI / 2 : PI / 2);
  kp(g, "k_arcade_claw_machine", 2.4, -3.6, 0, -4.8, 0.2); kp(g, "k_arcade_claw_machine", 2.4, -2.0, 0, -5.2, -0.1); kp(g, "k_arcade_claw_machine", 2.4, 3.4, 0, -4.6, -0.3);
  kp(g, "k_arcade_dance_machine", 2.4, 4.2, 0, -7.6, -0.2); kp(g, "k_arcade_basketball_game", 2.8, -4.4, 0, -7.6, 0.2);
  kp(g, "k_arcade_air_hockey", 2.4, 4.6, 0, 0.6, -PI / 2);
  // prize counter on the left front with the prize shelf and the wheel
  kp(g, "k_arcade_prizes", 2.6, -5.6, 0, 1.6, PI / 2); kp(g, "k_arcade_cash_register", 2.0, -4.6, 0, 3.2, PI / 2);
  kp(g, "k_arcade_prize_wheel", 3.0, -6.6, 1.0, -1.2, PI / 2); kp(g, "k_arcade_ticket_machine", 2.4, 5.6, 0, 3.4, -PI / 2);
  kp(g, "k_arcade_vending_machine", 2.6, 6.2, 0, -10.2, 0);
  // neon sign board on the back wall
  box(g, 5.6, 1.4, 0.2, toonMat("#0c0818"), 0, 4.3, -10.75); glowBar(g, 5.8, 0.06, 0.1, "#ffd23a", 0, 5.05, -10.6); glowBar(g, 5.8, 0.06, 0.1, "#ffd23a", 0, 3.55, -10.6);
  const L = lights(["#9a7aff", "#1a0a30", 0.95], ["#e8d8ff", 1.4, [2, 9, 7]], [["#ff4da6", 40, [-4, 3.6, -3], 12], ["#37e0ff", 36, [4, 3.6, -3], 12], ["#fff0e0", 40, [0, 3.2, 4], 10]], 10);
  return { root: g, lights: L, fog: new THREE.Fog("#1a0f30", 20, 50), bg: "#120a24",
    spots: { spot: [0, 0, 0], claw: [-3.6, 1.2, -4.8], counter: [-5.2, 1.1, 2.2], sign: [0, 4.3, -10.6], cabinets: [0, 1.0, -10], wheel: [-6.6, 2.2, -1.2] } };
}

/** a theme park: path plaza, a looping coaster on supports behind, food and drink stalls, the park gate, trees, benches */
export function themepark(): SetObj {
  const g = new THREE.Group();
  skyDome(g, false, 1.2);
  ground(g, "#6fbf4e", ["#7cca5a", "#5fae44", "#86d266"], 300, 300, -80, 61);
  flat(g, 16, 60, paintMat("#ffffff", { map: noise("#e8c89a", ["#dcb987", "#f0d4a8", "#d0ad7a"], 900, 63, 3, 10) }), 0, 0.006, -14);
  flat(g, 50, 10, paintMat("#ffffff", { map: noise("#e8c89a", ["#dcb987", "#f0d4a8"], 600, 64, 10, 2) }), 0, 0.007, -12);
  // the coaster: a raised run on big supports, a loop, a hill, a curve, with a train on it
  const U = 3.2, Y = 7.5, Z = -20;
  for (let i = -5; i <= 5; i++) { const x = i * U * 4; if (i === 0) continue; kp(g, i === 2 ? "k_coaster_coaster_hanging_straight_hill_complete" : "k_coaster_coaster_hanging_straight", U, x, Y, Z, PI / 2); }
  kp(g, "k_coaster_coaster_hanging_looping", U, 0, Y - U, Z, PI / 2);
  kp(g, "k_coaster_coaster_hanging_corner_large", U, 22 * 1.0 + 2, Y, Z + 6, 0);
  for (let i = -5; i <= 5; i += 1) { const sp = kp(g, "k_coaster_support_large", 1, i * U * 4 + U * 2, 0, Z, 0); if (sp) sp.scale.set(sp.scale.x * 1.6, Y + 0.4, sp.scale.z * 1.6); }
  kp(g, "k_coaster_train_monorail", U * 0.9, -U * 8, Y + 0.6, Z, PI / 2);
  // the gate behind the plaza, stalls and a ride entrance at the sides, benches, bins, flowers, trees
  kp(g, "k_coaster_park_entrance", 4.2, 0, 0, -36, 0);
  kp(g, "k_coaster_stall_food", 3.2, -6.4, 0, -6.6, PI / 2); kp(g, "k_coaster_stall_drinks", 3.2, 6.4, 0, -6.0, -PI / 2);
  kp(g, "k_coaster_stall_information", 3.0, 7.4, 0, 2.0, -PI / 2); kp(g, "k_coaster_ride_entrance", 3.0, -8.2, 0, -12.5, 0.3);
  for (const [x, z, r] of [[-4.4, 3.2, PI / 2], [4.4, -1.4, -PI / 2], [-4.4, -2.4, PI / 2]] as V3[]) kp(g, "k_coaster_bench", 2.4, x, 0, z, r);
  kp(g, "k_coaster_trash", 1.6, 4.6, 0, 3.8); kp(g, "k_coaster_flowers", 2.4, -5.2, 0, 6.2); kp(g, "k_coaster_flowers", 2.4, 5.4, 0, 7.0);
  for (const [n, x, z, u] of [["k_coaster_tree_large", -11, -2, 6.5], ["k_coaster_tree", 11, -8, 5.2], ["k_coaster_tree_large", 14, 2, 6.8], ["k_coaster_tree", -14, -14, 5.6], ["k_coaster_tree_large", -20, -26, 7], ["k_coaster_tree", 22, -28, 6]] as Array<[string, number, number, number]>)
    kp(g, n, u, x, 0, z, x);
  // bunting over the plaza (behind head height)
  const cols = ["#ff4da6", "#ffd23a", "#37e0ff", "#7cff6b"];
  for (let i = 0; i < 24; i++) { const f = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.5, 3), toonMat(cols[i % 4])); f.rotation.x = PI; f.position.set(-11 + i * 0.95, 4.6 - Math.sin((i / 23) * PI) * 0.7, -4.2); g.add(f); }
  const L = lights(["#f4faff", "#7ab060", 1.35], ["#fff4d6", 2.7, [-7, 15, 9]], [["#ffffff", 20, [0, 6, 6], 22]], 18);
  return { root: g, lights: L, fog: new THREE.Fog("#d4ecff", 50, 160), bg: "#90ccff",
    spots: { spot: [0, 0, 0], plaza: [0, 0, 0], coaster: [0, Y + 2, Z], loop: [0, Y + 2, Z], stall: [-6.4, 2.2, -6.6], gate: [0, 6, -36], sign: [0, 6.2, -36] } };
}

/** a suburban street: the hero on a front lawn by the sidewalk, houses with driveways and fences on both sides and across the road, parked cars, trees */
export function suburb(): SetObj {
  const g = new THREE.Group();
  skyDome(g, false, 0.3);
  ground(g, "#6cbf4c", ["#79ca58", "#5eae42", "#88d466"], 300, 300, -60, 71);
  const walk = paintMat("#ffffff", { map: noise("#d2cdc2", ["#c4bfb4", "#dcd8ce"], 500, 73, 30, 1) });
  flat(g, 120, 2.2, walk, 0, 0.012, -3.4); flat(g, 120, 2.2, walk, 0, 0.012, -16.6);
  // the road across the frame (road tiles turned along x), top just above the grass
  for (let i = -8; i <= 8; i++) { const t = kp(g, "k_roads_road_straight", 8.4, i * 8.4, 0, -10, 0); if (t) { const b = new THREE.Box3().setFromObject(t); t.position.y += 0.01 - b.max.y; } }
  // houses: two flanking the hero's lawn, a row across the road
  const r = seeded(77);
  const house = (x: number, z: number, ry: number) => { const n = HOUSES[Math.floor(r() * HOUSES.length)]; kp(g, n, 7.2, x, 0, z, ry); };
  house(-10.5, 2.5, 0); house(10.5, 3.0, 0);
  for (let i = -3; i <= 3; i++) house(i * 12.5 + 2, -24, PI);
  // driveways, fences, planters, trees, cars
  for (const sx of [-1, 1]) kp(g, "k_suburb_driveway_long", 10, sx * 5.8, 0.014, -0.4, 0);   // Dec 2 stills r1-r5: a fence beside the hero survived every move; the suburb has no fence or planter pieces now
  for (const [n, x, z, u] of [["k_suburb_tree_large", -4.4, -1.6, 7.4], ["k_suburb_tree_large", 16, -2, 7.8], ["k_suburb_tree_small", -17, 0.5, 5], ["k_suburb_tree_large", -6, -19, 7.6], ["k_suburb_tree_small", 9, -19, 5.4], ["k_suburb_tree_large", 22, -19.5, 8]] as Array<[string, number, number, number]>)
    kp(g, n, u, x, 0, z, x);
  for (const [n, x, z, ry] of [["sedan", 5.8, -0.6, 0.1], ["hatchback", -14, -12.4, PI / 2], ["suv", 12, -7.6, -PI / 2], ["van", -7, -18.8, 0]] as Array<[string, number, number, number]>) {
    const m = makeKitPiece(n, 1); if (!m) continue; const b = new THREE.Box3().setFromObject(m); m.scale.multiplyScalar(4.4 / Math.max(0.01, b.getSize(new THREE.Vector3()).x, b.getSize(new THREE.Vector3()).z)); m.position.set(x, 0, z); m.rotation.y = ry; g.add(m);
  }
  for (let i = -3; i <= 3; i++) kp(g, "k_roads_light_curved", 9, i * 16 + 6, 0, -16.2, PI / 2);
  // a mailbox at the lawn's edge (the planted detail a story can pay off)
  box(g, 0.1, 1.1, 0.1, toonMat("#5a3a22"), -2.9, 0.55, -2.6); box(g, 0.5, 0.36, 0.3, toonMat("#2a62b0"), -2.9, 1.25, -2.6);
  const L = lights(["#f4faff", "#7ab060", 1.35], ["#fff4d6", 2.7, [-7, 15, 9]], [["#ffffff", 18, [0, 6, 6], 22]], 18);
  return { root: g, lights: L, fog: new THREE.Fog("#d4ecff", 50, 150), bg: "#90ccff",
    spots: { spot: [0, 0, 0], yard: [0, 0, 0], house: [-10.5, 2.5, 2.5], road: [0, 0, -10], mailbox: [-2.9, 1.25, -2.6], street: [0, 0, -10], sign: [0, 5.5, -24] } };
}

/** an old European piazza (Dec 2): warm cobbles, 2-4 storey plaster buildings with windows, doors, awnings and balconies across the back and down both sides,
 *  lamps, benches and potted trees, golden light. The middle (hero at 0,0 and the open ground at x -1.3, z -3.2 for a fountain or landmark) stays empty. */
export function oldtown(): SetObj {
  const g = new THREE.Group();
  skyDome(g, false, 0.5);
  ground(g, "#cdb48a", ["#bfa57b", "#dcc59d", "#b09468", "#d6bd92"], 300, 300, -60, 81);
  // the piazza: a lighter cobbled square with a darker band around it
  flat(g, 30, 26, paintMat("#ffffff", { map: noise("#d8c29a", ["#c8ae84", "#e4d0aa", "#bda076", "#d0b88e"], 1400, 82, 9, 8) }), 0, 0.006, -2);
  // one building = a stack of 1 m-cube wall pieces (ground floor: door or window + awning, upper floors: windows and balconies) under a slanted roof, facing `ry`
  const U = 3.0, r = seeded(83);
  const GLASS = toonMat("#2a2430"), SILL = toonMat("#f4ead8"), SHUTTER = toonMat("#3f7d5a");
  const PLASTER = ["#ffe2b8", "#ffc79a", "#ffd98c", "#f6b08a", "#fff0d6"];
  const GROUND = ["k_retro_wall_a_door", "k_retro_wall_a_window", "k_retro_wall_b_window", "k_retro_wall_a_window", "k_retro_wall_b_door"];
  const UPPER = ["k_retro_wall_a_window", "k_retro_wall_b_window", "k_retro_wall_a_window", "k_retro_wall_b_window"];
  const building = (x: number, z: number, ry: number, storeys: number) => {
    const b = new THREE.Group(); b.position.set(x, 0, z); b.rotation.y = ry; g.add(b);
    // Dec 3: Roman plaster colours (cream / ochre / terracotta) over the kit's brick-and-green atlas, one per building
    const tint = new THREE.Color(PLASTER[Math.floor(r() * PLASTER.length)]);
    for (let i = 0; i < storeys; i++) {
      const n = i === 0 ? GROUND[Math.floor(r() * GROUND.length)] : UPPER[Math.floor(r() * UPPER.length)];
      kp(b, n, U, 0, i * U, 0, 0);
      if (i === 0) kp(b, r() < 0.5 ? "k_retro_detail_awning_wide" : "k_retro_detail_awning_small", U * (r() < 0.5 ? 1 : 0.9), 0, U * 0.62, U * 0.5 + U * 0.15, 0);
      else if (i === 1 && r() < 0.6) kp(b, "k_retro_balcony_type_a", U, 0, i * U + 0.02, U * 0.5 + U * 0.14, 0);
    }
    // the Retro Urban atlas is a painted brick/grime texture (reads green + muddy under the cel ramp): flat cartoon plaster instead, ink outlines kept
    const plaster = toonMat("#" + tint.getHexString());
    b.traverse((m) => { const me = m as THREE.Mesh; if (!me.isMesh) return; const sw = (mt: THREE.Material) => (mt.side === THREE.BackSide ? mt : (mt as THREE.MeshStandardMaterial).map || (mt as THREE.ShaderMaterial).uniforms?.map ? plaster : mt); me.material = Array.isArray(me.material) ? me.material.map(sw) : sw(me.material); });
    // painted-on detail the flat plaster lost: dark windows with green shutters (a door in the ground floor), white sills
    for (let i = 0; i < storeys; i++) for (const wx of i === 0 ? [-0.75, 0.75] : [-0.75, 0.75]) {
      const y0 = i * U + (i === 0 ? 1.15 : 1.55), fz = U * 0.5 + 0.03;
      if (i === 0 && wx < 0) { box(b, 1.0, 2.1, 0.06, GLASS, wx, 1.05, fz); continue; }
      box(b, 0.62, 1.05, 0.06, GLASS, wx, y0, fz); box(b, 0.78, 0.09, 0.14, SILL, wx, y0 - 0.56, fz + 0.03);
      for (const sx of [-1, 1]) box(b, 0.3, 1.05, 0.05, SHUTTER, wx + sx * 0.47, y0, fz + 0.01);
    }
    kp(b, r() < 0.7 ? "k_retro_wall_a_roof_slant" : "k_retro_wall_b_roof_slant", U, 0, storeys * U, 0, 0);
  };
  // across the back: a continuous street wall just behind the fountain's ground (front faces at z = -7.4)
  for (let i = -7; i <= 7; i++) building(i * U, -15, 0, 2 + Math.floor(r() * 3));
  // down both sides (front faces at |x| = 6.6, turned to look in at the square)
  for (const sx of [-1, 1]) for (const z of [4.6, 1.6, -1.4, -4.4, -7.4, -10.4, -13.4]) building(sx * 10.6, z, sx > 0 ? -PI / 2 : PI / 2, 2 + Math.floor(r() * 3));
  // Dec 3 (r16 201 "You turn your back to the fountain": the reverse view saw blocky trees and black void): a closed square, a street wall behind the camera too
  // kept well clear of the cameras (a lens inside a building sees its dark inside): wider sides behind the hero, the closing wall far back
  for (const sx of [-1, 1]) for (const z of [7.6, 10.6, 13.6, 16.6, 19.6, 22.6, 25.6, 28.6, 31.6]) building(sx * 12.6, z, sx > 0 ? -PI / 2 : PI / 2, 2 + Math.floor(r() * 3));
  for (let i = -7; i <= 7; i++) building(i * U, 34, PI, 2 + Math.floor(r() * 3));
  // a second, taller row behind the first so the gaps between roofs are never sky-only
  for (let i = -6; i <= 6; i++) building(i * U + 1.5, -18.3, 0, 3 + Math.floor(r() * 2));
  // street lamps, benches and trees at the edges of the square (never in the middle)
  for (const sx of [-1, 1]) {
    kp(g, "k_retro_detail_light_single", 3.6, sx * 5.2, 0, 2.6, sx > 0 ? PI : 0); kp(g, "k_retro_detail_light_double", 3.6, sx * 5.2, 0, -11.5, sx > 0 ? PI : 0);
    kp(g, "k_retro_detail_bench", 1.8, sx * 5.0, 0, -1.4, sx > 0 ? -PI / 2 : PI / 2);

  }
  const L = lights(["#ffe8c4", "#b8905a", 1.3], ["#ffcf8a", 2.7, [-8, 13, 10]], [["#ffb85c", 14, [-5.2, 3.4, 2.6], 16], ["#ffb85c", 14, [5.2, 3.4, -11.5], 16], ["#ffd9a0", 12, [0, 6, 6], 22]], 18);
  return { root: g, lights: L, fog: new THREE.Fog("#f0d6aa", 40, 130), bg: "#f2d9ae",
    spots: { spot: [0, 0, 0], piazza: [0, 0, 0], square: [0, 0, 0], fountain: [-1.3, 0, -3.2], landmark: [-1.3, 0, -3.2], street: [0, 0, -10], sign: [0, 5.5, -9] } };
}

export const clearZone = clearOfHero;
