// Dec 12 (B21): ONE import for every product piece: products.ts (the six Nintendo-era pieces: it stays byte-identical, pipeline/insert_fit.json is keyed on its hash) + products2.ts (car, phone, shoe).
import type * as THREE from "three";
import { isProduct as isProduct1, productItem as productItem1, productStand as productStand1, useProduct as useProduct1, type Product as Product1 } from "./products";
import { isProduct2, productItem2, productStand2, useProduct2, type Product2 } from "./products2";

export type Product = Product1 | Product2;
export const isProduct = (n: string): n is Product => isProduct1(n) || isProduct2(n);
export const productItem = (kind: Product, accent?: string, dark?: string): THREE.Group => isProduct2(kind) ? productItem2(kind, accent, dark) : productItem1(kind, accent, dark);
export const productStand = (kind: Product, accent?: string, dark?: string): THREE.Group => isProduct2(kind) ? productStand2(kind, accent, dark) : productStand1(kind, accent, dark);
export const useProduct = (g: THREE.Group, kind: Product, t: number, s = 0, sd = 1): THREE.Vector3 => isProduct2(kind) ? useProduct2(g, kind, t, s, sd) : useProduct1(g, kind, t, s, sd);
