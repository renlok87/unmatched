import path from 'node:path';
import { kindFromPath } from '../fs-utils';
import type { ClipSection, ClipSlotView, DeformProbe, RigSection, Vocabulary } from '../types';
import {
  SOURCES,
  asArr,
  asNum,
  asObj,
  asStr,
  cleanPath,
  dedupeRefs,
  flatStrings,
  isObj,
  makeRef,
  readJson,
  short,
  strList,
  type Ctx,
  type J,
  type PageBuild,
} from './context';

export function buildRig(ctx: Ctx, b: PageBuild, contract: J | undefined): RigSection {
  const rig: RigSection = {
    bones: [],
    sockets: [],
    extensions: [],
    retargetMaps: [],
    deformProbes: [],
    rigReports: [],
    rigLayers: b.page.layers.filter((l) => /rig|риг/i.test(l.layer)),
  };
  if (contract) {
    rig.contract = makeRef(ctx, SOURCES.rigContract, { role: 'контракт рига (json)' });
    rig.contractDoc = makeRef(ctx, SOURCES.rigContractDoc, { role: 'контракт рига (md)' });
    rig.contractStatus = asStr(contract.status);
    rig.contractStatusNote = asStr(contract.status_note);
    rig.revision = asStr(contract.revision);
    const skeletons = asObj(contract.skeletons);
    const key = b.charKey ?? b.page.shortName;
    const match =
      Object.entries(skeletons).find(([, s]) =>
        strList(asObj(s).applies_to).some((a) => a.startsWith(b.page.id) || (key && a.toLowerCase().startsWith(key.toLowerCase()))),
      ) ?? Object.entries(skeletons)[0];
    if (match) {
      const [skKey, skRaw] = match;
      const sk = asObj(skRaw);
      rig.skeletonKey = skKey;
      rig.appliesTo = strList(sk.applies_to);
      const ao = asObj(sk.armature_object);
      rig.armatureObject = { name: asStr(ao.name), status: asStr(ao.status), rule: asStr(ao.rule), legacyNames: strList(ao.legacy_names) };
      for (const bone of asArr(sk.bones).filter(isObj)) {
        rig.bones.push({ name: asStr(bone.name) ?? '?', parent: asStr(bone.parent) ?? null, role: asStr(bone.role) });
        const byChar = asObj(bone.parent_by_character);
        if (asStr(bone.name) === 'weapon' && key && key in byChar) rig.weaponParent = asStr(byChar[key]) ?? null;
      }
    }
    for (const s of asArr(asObj(contract.ue_import).sockets).filter(isObj)) {
      rig.sockets.push({
        name: asStr(s.name) ?? '?',
        bone: asStr(s.bone),
        offset: asArr(s.offset).map(asNum).filter((n): n is number => n !== undefined),
        note: asStr(s.note),
      });
    }
    for (const [k, v] of Object.entries(asObj(contract.optional_extensions))) {
      rig.extensions.push({ key: k, status: asStr(asObj(v).status), rule: asStr(asObj(v).rule) });
    }
    rig.rootMotion = flatStrings(contract.root_motion);
    const axes = asObj(contract.axes);
    rig.axes = Object.fromEntries(
      Object.entries(axes).map(([k, v]) => [k, typeof v === 'string' ? v : Object.entries(asObj(v)).map(([a, b2]) => `${a}: ${asStr(b2)}`).join(', ')]),
    );
    for (const [k, v] of Object.entries(asObj(contract.retarget_maps))) {
      rig.retargetMaps.push({ key: k, status: asStr(asObj(v).status) });
    }
  }
  for (const run of b.runs) {
    for (const f of ctx.files.values()) {
      if (!f.rel.startsWith(`${run.dir}/`) || !/\/deform\/[^/]+-deform\.json$/.test(f.rel)) continue;
      const data = readJson(ctx, f.rel);
      if (!data) continue;
      const sheetRel = f.rel.replace(/-deform\.json$/, '-sheet.png');
      const probe: DeformProbe = {
        label: asStr(data.label) ?? path.posix.basename(f.rel),
        source: asStr(data.source),
        family: asStr(data.family),
        run: run.id,
        report: makeRef(ctx, f.rel, { origin: `run:${run.id}` }),
        sheet: ctx.files.has(sheetRel) ? makeRef(ctx, sheetRel, { origin: `run:${run.id}` }) : undefined,
        tests: asArr(data.tests)
          .filter(isObj)
          .map((t) => ({ test: asStr(t.test) ?? '?', bone: asStr(t.bone), deg: asNum(t.deg), status: asStr(t.status) ?? '?' })),
      };
      rig.deformProbes.push(probe);
    }
    rig.rigReports.push(...run.reports.filter((r) => /inspect|rig/i.test(path.posix.basename(r.path))));
  }
  return rig;
}

export function buildClips(
  ctx: Ctx,
  b: PageBuild,
  clips: J[],
  vocab: Vocabulary,
  manifest: J | undefined,
  summary: J | undefined,
): ClipSection {
  const label = (s: string | undefined) => (s ? vocab.clipStatus[s] ?? s : '—');
  const section: ClipSection = {
    manifest: manifest ? makeRef(ctx, SOURCES.clipManifest, { role: 'clip-manifest' }) : undefined,
    revision: asStr(manifest?.revision),
    notes: strList(manifest?.notes),
    slots: [],
    animationFiles: [],
    validationCases: [],
  };
  for (const c of clips.filter((c) => asStr(c.asset_id) === b.page.id)) {
    const src = asObj(c.source);
    const val = asObj(c.validation);
    const reportRel = asStr(val.report);
    const report = reportRel ? makeRef(ctx, reportRel, { role: 'отчёт validate_clip', origin: 'clip-manifest' }) : undefined;
    const checks =
      report?.exists && reportRel
        ? asArr(readJson(ctx, cleanPath(reportRel))?.checks)
            .filter(isObj)
            .map((ch) => ({
              check: asStr(ch.check) ?? '?',
              status: asStr(ch.status) ?? '?',
              note: asStr(ch.note),
              value: short(ch.value ?? ch.max_deviation ?? ch.moving_bones, 80),
            }))
        : [];
    const ue = asObj(c.ue);
    const dur = asObj(c.duration_s);
    const fps = asObj(c.fps);
    const slot: ClipSlotView = {
      id: asStr(c.id) ?? '?',
      clip: asStr(c.clip) ?? '?',
      role: asStr(c.role) ?? '?',
      requiredMvp: c.required_mvp === true,
      status: asStr(c.status) ?? '?',
      statusLabel: label(asStr(c.status)),
      cue: strList(c.cue),
      sourceType: asStr(src.type) ?? 'none',
      sourceTool: asStr(src.tool),
      sourceReference: asStr(src.reference),
      files: asArr(src.files)
        .filter(isObj)
        .filter((f) => Boolean(asStr(f.path)))
        .map((f) => makeRef(ctx, f.path as string, { sha256: asStr(f.sha256), role: asStr(f.format), origin: 'clip-manifest' })),
      license: isObj(c.license) ? flatStrings(c.license) : undefined,
      fpsTarget: asNum(fps.target),
      fpsMeasured: asNum(fps.measured) ?? null,
      durationTarget: (asNum(dur.target) ?? asStr(dur.target)) as number | string | undefined,
      durationTargetStatus: asStr(dur.target_status),
      durationMeasured: asNum(dur.measured) ?? null,
      loop: typeof c.loop === 'boolean' ? c.loop : undefined,
      rootMotion: asStr(c.root_motion),
      skeleton: asStr(asObj(c.skeleton).contract_key),
      ueTargetPath: asStr(ue.target_path),
      ueStatus: asStr(ue.status),
      ueStatusLabel: asStr(ue.status) ? label(asStr(ue.status)) : undefined,
      ueEvidence: asStr(ue.evidence) ? makeRef(ctx, ue.evidence as string, { role: 'доказательство импорта' }) : undefined,
      validation: {
        result: asStr(val.result) ?? 'not_run',
        report,
        fails: strList(val.fails),
        warnings: strList(val.warnings),
        date: asStr(val.date),
        checks,
      },
      notes: asStr(c.notes),
      acceptanceEvidence: asStr(c.acceptance_evidence) ? makeRef(ctx, c.acceptance_evidence as string) : undefined,
    };
    section.slots.push(slot);
    section.animationFiles.push(...slot.files);
  }
  for (const f of b.files) {
    const base = path.posix.basename(f.rel);
    if (/^AM_/.test(base) && ['fbx', 'glb', 'bvh'].includes(kindFromPath(f.rel))) {
      section.animationFiles.push(makeRef(ctx, f.rel, { origin: 'scan' }));
    }
  }
  for (const run of b.runs) section.animationFiles.push(...run.models.filter((r) => /\/AM_|\.bvh$|fixtures\//.test(r.path)));
  section.animationFiles = dedupeRefs(section.animationFiles).filter((r) => r.exists !== false || r.origin === 'clip-manifest');
  const key = (b.charKey ?? '').toLowerCase();
  for (const cs of asArr(summary?.cases).filter(isObj)) {
    const clip = asStr(cs.clip) ?? '';
    const name = asStr(cs.case) ?? '';
    if (!(clip.includes(`/${b.page.id}/`) || (key && name.toLowerCase().includes(`_${key}_`)))) continue;
    section.validationCases.push({
      case: name,
      clip,
      result: asStr(cs.result) ?? '?',
      expectationMet: typeof cs.expectation_met === 'boolean' ? cs.expectation_met : undefined,
      fails: strList(cs.fails),
      warnings: strList(cs.warnings),
      fps: asNum(cs.fps),
      durationS: asNum(cs.duration_s),
    });
  }
  return section;
}
