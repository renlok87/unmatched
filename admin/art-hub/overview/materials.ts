import path from 'node:path';
import { kindFromPath, type WalkEntry } from '../fs-utils';
import type { FileRef, MaterialLibraryView, MaterialSetView } from '../types';
import { OVERVIEW_SOURCES, asArr, asNum, asObj, asStr, cut, docView, isObj, type J, type OverviewHelpers } from './shared';

export function buildMaterials(h: OverviewHelpers): MaterialLibraryView {
  const root = OVERVIEW_SOURCES.materialLibrary;
  const view: MaterialLibraryView = {
    root,
    docs: [],
    classes: [],
    sets: [],
    procedural: [],
    evidenceGroups: [],
    evidenceImages: [],
    evidenceTotal: 0,
  };
  for (const f of h.watched) {
    if (f.rel.startsWith(`${root}/`) && /\.md$/i.test(f.rel) && !f.rel.slice(root.length + 1).includes('/')) {
      view.docs.push(docView(h, f.rel));
    }
  }
  view.docs.sort((a, b) =>
    /README\.md$/i.test(a.file.path) ? -1 : /README\.md$/i.test(b.file.path) ? 1 : a.file.path.localeCompare(b.file.path),
  );

  const presets = h.readJson(OVERVIEW_SOURCES.materialPresets);
  if (presets) {
    view.presets = {
      file: h.makeRef(OVERVIEW_SOURCES.materialPresets, { role: 'пресеты классов' }),
      version: asStr(presets.version),
      date: asStr(presets.date),
      status: asStr(presets.status),
    };
  }
  const sources = h.readJson(OVERVIEW_SOURCES.materialSources);
  const setsByClass = new Map<string, string[]>();
  const proceduralByClass = new Map<string, string>();
  if (sources) {
    for (const s of asArr(sources.sets).filter(isObj)) {
      const license = asStr(s.license);
      const set: MaterialSetView = {
        id: asStr(s.id) ?? '?',
        status: asStr(s.status),
        class: asStr(s.class) ?? null,
        license,
        page: asStr(s.page),
        reason: cut(asStr(s.reason), 600),
        cc0: /\bCC0\b/i.test(license ?? ''),
      };
      view.sets.push(set);
      if (set.class) setsByClass.set(set.class, [...(setsByClass.get(set.class) ?? []), set.id]);
    }
    for (const p of asArr(sources.procedural).filter(isObj)) {
      const cls = asStr(p.class) ?? '?';
      view.procedural.push({ class: cls, generator: asStr(p.generator), reason: cut(asStr(p.reason), 600) });
      if (asStr(p.generator)) proceduralByClass.set(cls, asStr(p.generator)!);
    }
    view.sources = {
      file: h.makeRef(OVERVIEW_SOURCES.materialSources, { role: 'CC0-наборы и лицензии' }),
      note: cut(asStr(sources.note), 800),
      licenseNote: cut(asStr(sources.licenseNote), 800),
      allCC0: view.sets.length > 0 && view.sets.every((s) => s.cc0),
    };
    const notCc0 = view.sets.filter((s) => !s.cc0).map((s) => s.id);
    if (notCc0.length) h.warnings.push(`material-library/sources.json: наборы без лицензии CC0: ${notCc0.join(', ')}`);
  }

  const tilesByClass = new Map<string, FileRef[]>();
  const tilePrefix = `${OVERVIEW_SOURCES.materialTiles}/`;
  for (const f of h.watched) {
    if (!f.rel.startsWith(tilePrefix) || kindFromPath(f.rel) !== 'image') continue;
    const cls = f.rel.slice(tilePrefix.length).split('/')[0]!;
    tilesByClass.set(cls, [...(tilesByClass.get(cls) ?? []), h.makeRef(f.rel, { role: `тайл ${cls}` })]);
  }
  const addClass = (c: J, extension: boolean) => {
    const id = asStr(c.id);
    if (!id) return;
    const bc = asObj(c.baseColor);
    const typical = asArr(bc.typicalLinear).map(asNum).filter((n): n is number => n !== undefined);
    view.classes.push({
      index: asNum(c.index),
      id,
      nameRu: asStr(c.nameRu),
      family: asStr(c.family),
      metallic: asNum(c.metallic),
      shadingModel: asStr(c.shadingModel),
      baseColorLinear: typical.length === 3 ? typical : undefined,
      roughness: asNum(asObj(c.roughness).typical),
      teamDyeAllowed:
        c.teamDyeAllowed === undefined
          ? undefined
          : cut(typeof c.teamDyeAllowed === 'object' ? JSON.stringify(c.teamDyeAllowed) : asStr(c.teamDyeAllowed), 200),
      extension,
      sets: setsByClass.get(id) ?? [],
      procedural: proceduralByClass.get(id),
      tiles: tilesByClass.get(id) ?? [],
    });
  };
  asArr(presets?.classes).filter(isObj).forEach((c) => addClass(c, false));
  asArr(presets?.extensionClasses).filter(isObj).forEach((c) => addClass(c, true));

  const sheet = h.makeRef(OVERVIEW_SOURCES.materialTilesSheet, { role: 'контактный лист тайлов' });
  if (sheet.exists) view.tilesSheet = sheet;

  const evPrefix = `${root}/evidence/`;
  const groups = new Map<string, number>();
  const images: WalkEntry[] = [];
  for (const f of h.watched) {
    if (!f.rel.startsWith(evPrefix)) continue;
    const parts = f.rel.slice(evPrefix.length).split('/');
    const group = parts.length > 2 ? `${parts[0]}/${parts[1]}` : parts[0]!;
    groups.set(group, (groups.get(group) ?? 0) + 1);
    if (kindFromPath(f.rel) === 'image') images.push(f);
  }
  view.evidenceGroups = [...groups.entries()].map(([group, count]) => ({ group, count })).sort((a, b) => a.group.localeCompare(b.group));
  view.evidenceTotal = images.length;
  const sheetFirst = (f: WalkEntry) => (/sheet/i.test(path.posix.basename(f.rel)) ? 0 : 1);
  view.evidenceImages = images
    .sort((a, b) => sheetFirst(a) - sheetFirst(b) || b.mtimeMs - a.mtimeMs)
    .slice(0, 36)
    .map((f) => h.makeRef(f.rel, { origin: 'material-library' }));
  return view;
}
