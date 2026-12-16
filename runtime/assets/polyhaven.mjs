// ../../src/assets/polyhaven.ts
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { basename, join } from "node:path";
import { inflateRawSync } from "node:zlib";
var ROOT = process.cwd();
var cfg = JSON.parse(readFileSync(join(ROOT, "config", "polyhaven.json"), "utf8"));
var API = "https://api.polyhaven.com";
var UA = { "user-agent": "StoryShorts-asset-setup" };
var MAPS = { Diffuse: "diff", nor_gl: "nor_gl", Rough: "rough", AO: "ao", Displacement: "disp" };
async function json(url) {
  const r = await fetch(url, { headers: UA, signal: AbortSignal.timeout(3e4) });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}
async function save(url, file, size) {
  if (existsSync(file)) return false;
  const r = await fetch(url, { headers: UA, signal: AbortSignal.timeout(3e5) });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  const buf = Buffer.from(await r.arrayBuffer());
  if (size && Math.abs(buf.length - size) > 16) throw new Error(`${url}: got ${buf.length} bytes, expected ${size}`);
  writeFileSync(file + ".part", buf);
  renameSync(file + ".part", file);
  return true;
}
function license(dir, id, info, kind) {
  writeFileSync(join(dir, "license.json"), JSON.stringify({
    asset: id,
    name: info.name,
    kind,
    source: `https://polyhaven.com/a/${id}`,
    authors: Object.keys(info.authors ?? {}),
    license: "CC0 1.0 Universal (public domain dedication): every Poly Haven asset is CC0, https://polyhaven.com/license",
    real_size_mm: info.dimensions ?? null,
    downloaded: (/* @__PURE__ */ new Date()).toISOString().slice(0, 10)
  }, null, 1) + "\n");
}
var got = 0;
var bytes = 0;
for (const [kind, id] of [...Object.entries(cfg.textures), ...Object.entries(cfg.skies).map(([k, v]) => [`sky:${k}`, v])]) {
  const dir = join(ROOT, "cache", "polyhaven", id);
  mkdirSync(dir, { recursive: true });
  try {
    const [info, files] = await Promise.all([json(`${API}/info/${id}`), json(`${API}/files/${id}`)]);
    if (kind.startsWith("sky:")) {
      const f = files.hdri?.[cfg.sky_resolution]?.hdr;
      if (!f) throw new Error("no sky file at that size");
      if (await save(f.url, join(dir, `sky_${cfg.sky_resolution}.hdr`), f.size)) {
        got++;
        bytes += f.size;
      }
    } else {
      const colour = files.Diffuse ? "Diffuse" : Object.keys(files).filter((k) => /^col/i.test(k)).sort()[0] ?? "Diffuse";
      for (const [map, short] of Object.entries(MAPS)) {
        const f = files[map === "Diffuse" ? colour : map]?.[cfg.resolution]?.jpg;
        if (!f) continue;
        if (await save(f.url, join(dir, `${short}_${cfg.resolution}.jpg`), f.size)) {
          got++;
          bytes += f.size;
        }
      }
    }
    license(dir, id, info, kind);
    console.log(`ASSETS ${kind}: ${id} \u2713`);
  } catch (e) {
    console.log(`ASSETS ${kind}: ${id} failed: ${e.message}`);
    process.exitCode = 1;
  }
}
var LEAF_MAPS = ["_Color.png", "_Opacity.png", "_NormalGL.png", "_Roughness.png"];
function unzip(zip, dir, wanted) {
  let eocd = -1;
  for (let i = zip.length - 22; i >= Math.max(0, zip.length - 65557); i--) if (zip.readUInt32LE(i) === 101010256) {
    eocd = i;
    break;
  }
  if (eocd < 0) throw new Error("not a zip file");
  let at = zip.readUInt32LE(eocd + 16);
  const out = [];
  for (let n = zip.readUInt16LE(eocd + 10); n > 0; n--) {
    if (zip.readUInt32LE(at) !== 33639248) throw new Error("broken zip directory");
    const method = zip.readUInt16LE(at + 10), csize = zip.readUInt32LE(at + 20), size = zip.readUInt32LE(at + 24);
    const nlen = zip.readUInt16LE(at + 28), elen = zip.readUInt16LE(at + 30), clen = zip.readUInt16LE(at + 32);
    const local = zip.readUInt32LE(at + 42);
    const name = basename(zip.subarray(at + 46, at + 46 + nlen).toString("utf8").replace(/\\/g, "/"));
    at += 46 + nlen + elen + clen;
    if (!wanted(name) || !/^[\w.-]+$/.test(name)) continue;
    const start = local + 30 + zip.readUInt16LE(local + 26) + zip.readUInt16LE(local + 28);
    const raw = zip.subarray(start, start + csize);
    const data = method === 0 ? raw : method === 8 ? inflateRawSync(raw) : null;
    if (!data || data.length !== size) throw new Error(`${name}: can't unpack`);
    writeFileSync(join(dir, name), data);
    out.push(name);
  }
  return out;
}
for (const [kind, id] of Object.entries(cfg.leaves ?? {})) {
  const dir = join(ROOT, "cache", "ambientcg", id);
  mkdirSync(dir, { recursive: true });
  const res = cfg.leaf_resolution ?? "1K-PNG";
  try {
    if (!LEAF_MAPS.every((m) => existsSync(join(dir, `${id}_${res}${m}`)))) {
      const info = await json(`https://ambientcg.com/api/v2/full_json?id=${id}&include=downloadData`);
      const asset = info.foundAssets?.[0];
      const f = Object.values(asset?.downloadFolders?.default?.downloadFiletypeCategories ?? {}).flatMap((c) => c.downloads ?? []).find((d) => d.attribute === res);
      if (!f) throw new Error(`no ${res} download`);
      const r = await fetch(f.downloadLink, { headers: UA, signal: AbortSignal.timeout(3e5) });
      if (!r.ok) throw new Error(`${f.downloadLink}: ${r.status}`);
      const zip = Buffer.from(await r.arrayBuffer());
      if (f.size && Math.abs(zip.length - f.size) > 16) throw new Error(`got ${zip.length} bytes, expected ${f.size}`);
      const took = unzip(zip, dir, (n) => n.startsWith(`${id}_${res}`) && LEAF_MAPS.some((m) => n.endsWith(m)));
      if (took.length < LEAF_MAPS.length) throw new Error(`only ${took.join(", ")} in the download`);
      got += took.length;
      bytes += zip.length;
      writeFileSync(join(dir, "license.json"), JSON.stringify({
        asset: id,
        name: asset.displayName,
        kind: `leaf:${kind}`,
        source: `https://ambientcg.com/view?id=${id}`,
        license: "CC0 1.0 Universal (public domain dedication): every ambientCG asset is CC0, https://docs.ambientcg.com/license/",
        downloaded: (/* @__PURE__ */ new Date()).toISOString().slice(0, 10)
      }, null, 1) + "\n");
    }
    console.log(`ASSETS leaf:${kind}: ${id} \u2713`);
  } catch (e) {
    console.log(`ASSETS leaf:${kind}: ${id} failed: ${e.message}`);
    process.exitCode = 1;
  }
}
console.log(`ASSETS done: ${got} new files, ${(bytes / 1e6).toFixed(0)} MB`);
