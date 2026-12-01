import fs from 'node:fs';
import path from 'node:path';
import type { LayerView, UeLayerView, UeLayersSection } from '../types';
import { OVERVIEW_SOURCES, STANDARD_UE_LAYERS, abs, asObj, asStr, type J, type OverviewHelpers } from './shared';

const UE_PATH_RE = /\/Game\/PipelineCandidates\/([A-Za-z0-9_]+)\/([A-Za-z0-9_-]+)/g;
const MENTION_FILE_RES = [
  /^docs\/art-pipeline\/.+\.md$/i,
  /^docs\/game-design\/decisions\/[^/]+\.md$/i,
  /^art\/pipeline-candidates\/[^/]+\/[^/]+\/[^/]+\.(json|md)$/i,
  /^art\/pipeline-candidates\/[^/]+\/[^/]+\/reports\/[^/]+\.json$/i,
  /^art\/pipeline-candidates\/[^/]+\/build-profiles\/[^/]+\.json$/i,
];
const MENTION_EXCLUDE = new Set(['docs/art-pipeline/asset-registry.json', 'docs/art-pipeline/animation-library/clip-manifest.json']);

/** `Folder/Layer` → files that mention /Game/PipelineCandidates/Folder/Layer. */
export type MentionIndex = Map<string, { files: string[]; runs: Set<string> }>;

export function buildMentionIndex(h: OverviewHelpers): MentionIndex {
  const index: MentionIndex = new Map();
  for (const f of h.watched) {
    if (MENTION_EXCLUDE.has(f.rel) || !MENTION_FILE_RES.some((re) => re.test(f.rel))) continue;
    const keys = h.cache.derive(abs(h, f.rel), 'ue-paths', (text) => [...new Set([...text.matchAll(UE_PATH_RE)].map((m) => `${m[1]}/${m[2]}`))]);
    if (!keys?.length) continue;
    const parts = f.rel.split('/');
    // art/pipeline-candidates/<ASSET>/<run>/… → run id (build-profiles are not runs)
    const run = parts[0] === 'art' && parts.length >= 5 && parts[3] !== 'build-profiles' ? parts[3] : undefined;
    for (const k of keys) {
      const slot = index.get(k) ?? { files: [], runs: new Set<string>() };
      slot.files.push(f.rel);
      if (run) slot.runs.add(run);
      index.set(k, slot);
    }
  }
  return index;
}

function countUassets(dir: string, depth = 0, acc = { n: 0 }): number {
  if (depth > 6 || acc.n > 5000) return acc.n;
  let entries: fs.Dirent[];
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return acc.n;
  }
  for (const e of entries) {
    if (e.isSymbolicLink()) continue;
    if (e.isDirectory()) countUassets(path.join(dir, e.name), depth + 1, acc);
    else if (e.isFile() && /\.(uasset|umap)$/i.test(e.name)) acc.n++;
  }
  return acc.n;
}

/** Most frequent /Game/PipelineCandidates/<Folder>/ in the given texts. */
function detectFolder(texts: string[]): string | undefined {
  const counts = new Map<string, number>();
  for (const t of texts) for (const m of t.matchAll(UE_PATH_RE)) counts.set(m[1]!, (counts.get(m[1]!) ?? 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0];
}

export function buildUeLayers(
  h: OverviewHelpers,
  a: { assetId: string; shortName: string; entriesRaw: J[]; layers: LayerView[]; clips: J[]; mentions: MentionIndex },
): UeLayersSection {
  const clips = a.clips.filter((c) => asStr(c.asset_id) === a.assetId);
  const clipPaths = clips.map((c) => asStr(asObj(c.ue).target_path)).filter((s): s is string => Boolean(s));
  let folder = detectFolder(a.entriesRaw.map((e) => JSON.stringify(e)));
  let folderSource = 'реестр';
  if (!folder) {
    folder = detectFolder(clipPaths);
    folderSource = 'clip-manifest';
  }
  if (!folder) {
    folder = a.shortName.replace(/[^A-Za-z0-9]/g, '');
    folderSource = 'по имени персонажа';
  }
  const contentRoot = abs(h, OVERVIEW_SOURCES.ueContent);
  const ueRoot = abs(h, `${OVERVIEW_SOURCES.uePipelineCandidates}/${folder}`);
  const ueProject = h.cache.stat(contentRoot).isDir;
  let onDiskDirs: string[] = [];
  if (ueProject) {
    try {
      onDiskDirs = fs.readdirSync(ueRoot, { withFileTypes: true }).filter((e) => e.isDirectory() && !e.isSymbolicLink()).map((e) => e.name);
    } catch {
      onDiskDirs = [];
    }
  }
  const esc = (v: string) => v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const layerRe = (key: string) => new RegExp(`/Game/PipelineCandidates/${esc(folder)}/${esc(key)}(?![A-Za-z0-9_-])`);
  const registryKeys = new Set<string>();
  for (const e of a.entriesRaw) {
    for (const m of JSON.stringify(e).matchAll(UE_PATH_RE)) if (m[1] === folder) registryKeys.add(m[2]!);
  }
  const keys = [...STANDARD_UE_LAYERS] as string[];
  for (const k of [...registryKeys, ...onDiskDirs]) if (!keys.includes(k)) keys.push(k);

  const layers: UeLayerView[] = keys.map((key) => {
    const gamePath = `/Game/PipelineCandidates/${folder}/${key}`;
    const re = layerRe(key);
    const registry = a.layers
      .filter((l) => re.test(l.layer) || l.files.some((f) => re.test(f.path)) || Object.values(l.extra ?? {}).some((v) => re.test(v)))
      .map((l) => ({ entryId: l.entryId, layer: l.layer, status: l.status, stage: l.stage }));
    const clipStatuses: Record<string, number> = {};
    for (const c of clips) {
      const tp = asStr(asObj(c.ue).target_path);
      const st = asStr(asObj(c.ue).status);
      if (tp && st && tp.startsWith(`${gamePath}/`)) clipStatuses[st] = (clipStatuses[st] ?? 0) + 1;
    }
    const m = a.mentions.get(`${folder}/${key}`);
    const files = m?.files ?? [];
    const docFirst = [...files].sort((x, y) => Number(/\.md$/i.test(y)) - Number(/\.md$/i.test(x)) || x.localeCompare(y));
    const onDisk = ueProject ? onDiskDirs.includes(key) : null;
    const view: UeLayerView = {
      key,
      gamePath,
      standard: (STANDARD_UE_LAYERS as readonly string[]).includes(key),
      onDisk,
      registry,
      mentions: docFirst.slice(0, 12).map((p) => h.makeRef(p, { origin: 'упоминание' })),
      mentionsTotal: files.length,
      runs: [...(m?.runs ?? [])].sort(),
    };
    if (onDisk) view.uassetCount = countUassets(path.join(ueRoot, key));
    if (Object.keys(clipStatuses).length) view.clipStatuses = clipStatuses;
    return view;
  });
  return { folder, folderSource, layers };
}

/** Cheap fingerprint of the UE PipelineCandidates tree (two levels of directory mtimes). */
export function ueTreeFingerprint(root: string): string {
  const base = path.join(root, ...OVERVIEW_SOURCES.uePipelineCandidates.split('/'));
  const parts: string[] = [];
  let heroes: fs.Dirent[];
  try {
    heroes = fs.readdirSync(base, { withFileTypes: true });
  } catch {
    return 'no-ue';
  }
  for (const hd of heroes) {
    if (!hd.isDirectory() || hd.isSymbolicLink()) continue;
    let layers: fs.Dirent[];
    try {
      layers = fs.readdirSync(path.join(base, hd.name), { withFileTypes: true });
    } catch {
      continue;
    }
    for (const l of layers) {
      if (!l.isDirectory() || l.isSymbolicLink()) continue;
      try {
        parts.push(`${hd.name}/${l.name}:${fs.statSync(path.join(base, hd.name, l.name)).mtimeMs}`);
      } catch {
        /* vanished */
      }
    }
  }
  return parts.sort().join('|');
}
