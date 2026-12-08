// Dec 8: unit check of faceCutChars with SYNTHETIC people (run: deno run -A probe.check.ts; wired into tests/test_quality_gates.py)
import * as THREE from "three";
import { faceCutChars } from "./probe.ts";
const person = (x: number) => { const g = new THREE.Group(); g.userData.char = true; g.position.x = x;
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.5, 1.1, 0.3), new THREE.MeshBasicMaterial()); body.position.y = 0.55; g.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.28, 12, 12), new THREE.MeshBasicMaterial()); head.position.y = 1.4; g.add(head); return g; };
const cam = new THREE.PerspectiveCamera(40, 9 / 16, 0.1, 100); cam.position.set(0, 1.3, 4); cam.lookAt(0, 1.3, 0); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
// the frame edge at depth 4 sits at x = +-(4*tan(20deg)*9/16) = +-0.82 m
const edge = 4 * Math.tan(THREE.MathUtils.degToRad(20)) * (9 / 16);
const test = (x: number) => { const s = new THREE.Scene(), p = person(x); s.add(p); s.updateMatrixWorld(true); return faceCutChars(s, cam, new Set()).length; };
const res = { inside: test(0), halfOut: test(edge), mostlyIn: test(edge - 0.1), gone: test(edge + 1.5) };
console.log(JSON.stringify(res));
const heroSkip = (() => { const s = new THREE.Scene(), p = person(edge); s.add(p); s.updateMatrixWorld(true); return faceCutChars(s, cam, new Set([p])).length; })();
if (!(res.inside === 0 && res.halfOut === 1 && res.mostlyIn === 1 && res.gone === 0 && heroSkip === 0)) { console.error("face_cut check FAILED"); (globalThis as { Deno?: { exit(n: number): void } }).Deno?.exit(1); }
