// Dec 15: just enough browser for worldpic.ts to BUILD the world under node (canvas textures are never looked at: only the camera / the geometry are read)
const noop: any = new Proxy(function () {}, { get: (_t, k) => (k === "measureText" ? () => ({ width: 10 }) : k === Symbol.toPrimitive ? () => 0 : noop), apply: () => noop, set: () => true });
const mk = () => ({ width: 8, height: 8, style: {}, getContext: () => noop, addEventListener() {}, toDataURL: () => "" });
const g = globalThis as any;
g.document = { createElement: () => mk(), createElementNS: () => mk() };
g.window = g; g.self = g;
// real node has no addEventListener on globalThis (deno does): remotion calls window.addEventListener at import (cloud: campath.mjs:30010 TypeError)
for (const k of ["addEventListener", "removeEventListener", "dispatchEvent"]) g[k] = () => true;
g.Image = class { addEventListener() {} set src(_v: string) {} };
g.Path2D = class { moveTo() {} lineTo() {} arc() {} closePath() {} quadraticCurveTo() {} bezierCurveTo() {} ellipse() {} rect() {} };
