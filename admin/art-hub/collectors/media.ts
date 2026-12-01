import fs from 'node:fs';
import path from 'node:path';
import { audioForCharacter } from '../audio';
import { AUDIO_EXTS, kindFromPath, mdListAfterHeading, mdTableAfterHeading, shouldSkipDir, stripMd } from '../fs-utils';
import type { AudioOverview, ClipSlotView, FileKind, FileRef, SoundSection, V2MSection, V2MSlot, V2MStage, Vocabulary } from '../types';
import {
  SOUND_SCAN_MAX,
  SOUND_SCAN_ROOTS,
  SOURCES,
  STANDARD_CLIPS,
  asArr,
  asObj,
  dedupeRefs,
  escapeRe,
  makeRef,
  refFromObj,
  type Ctx,
  type PageBuild,
} from './context';
import { buildVideoRefs, suitabilityLine } from './video-refs';

export { buildVideoRefs };

export function findAudio(repoRoot: string, rel: string, out: string[], depth: number): void {
  if (depth > 12 || out.length >= SOUND_SCAN_MAX) return;
  let entries: fs.Dirent[];
  try {
    entries = fs.readdirSync(path.join(repoRoot, ...rel.split('/')), { withFileTypes: true });
  } catch {
    return;
  }
  for (const e of entries) {
    if (e.isSymbolicLink()) continue;
    const child = `${rel}/${e.name}`;
    if (e.isDirectory()) {
      if (!shouldSkipDir(e.name)) findAudio(repoRoot, child, out, depth + 1);
    } else if (e.isFile()) {
      const lower = e.name.toLowerCase();
      if (AUDIO_EXTS.some((x) => lower.endsWith(x))) out.push(child);
      else if (lower.endsWith('.uasset') && /^(sw|sc|ms|sfx|a)_/.test(lower) && /\/(audio|sound|sounds|sfx)\//i.test(child)) out.push(child);
    }
  }
}

export function buildModels(ctx: Ctx, b: PageBuild): void {
  const m = b.page.models;
  const si = b.entries.flatMap((e) => {
    const s = asObj(e.raw.sourceImages);
    return [
      ...asArr(s.recommended).map((o) => refFromObj(ctx, o, `registry:${e.id}`)),
      ...asArr(s.excludedCandidates).map((o) => {
        const r = refFromObj(ctx, o, `registry:${e.id}`);
        return r ? { ...r, role: `${r.role ?? ''} (исключён)`.trim() } : undefined;
      }),
    ];
  });
  m.sourceImages = dedupeRefs(si.filter((r): r is FileRef => Boolean(r) && r!.kind === 'image'));

  const models: FileRef[] = [];
  const previews: FileRef[] = [];
  const textures: FileRef[] = [];
  const isModel = (k: FileKind) => k === 'glb' || k === 'gltf' || k === 'fbx' || k === 'bvh';
  const sourceImagePaths = new Set(m.sourceImages.map((r) => r.path));

  for (const po of b.pathObjs) {
    if (po.where.startsWith('sourceImages')) continue;
    const r = refFromObj(ctx, po.obj, `registry:${po.entryId}`);
    if (!r) continue;
    if (isModel(r.kind) && !/\/AM_[^/]+$/.test(r.path)) models.push(r);
    else if (r.kind === 'image' && !sourceImagePaths.has(r.path)) {
      if (/(^|\/)textures\//.test(r.path) || /\/T_[^/]+$/.test(r.path)) textures.push(r);
      else previews.push(r);
    }
  }
  for (const f of b.files) {
    if (!f.rel.startsWith('blender/')) continue;
    const k = kindFromPath(f.rel);
    const base = path.posix.basename(f.rel);
    if (isModel(k) && !/^AM_/.test(base)) models.push(makeRef(ctx, f.rel, { origin: 'scan' }));
    else if (k === 'image') {
      if (/\/textures\//.test(f.rel) || /^T_/.test(base)) textures.push(makeRef(ctx, f.rel, { origin: 'scan' }));
      else previews.push(makeRef(ctx, f.rel, { origin: 'scan' }));
    }
  }
  for (const run of b.runs) {
    models.push(
      ...run.models
        .filter((r) => !/\/AM_[^/]+$/.test(r.path) && r.kind !== 'bvh')
        .map((r) => ({ ...r, role: r.role ? `${run.id}: ${r.role}` : run.id })),
    );
    previews.push(...run.previews.filter((r) => !/\/deform\//.test(r.path)));
    textures.push(...run.textures);
  }
  m.models = dedupeRefs(models);
  m.previews = dedupeRefs(previews).sort((a, b2) => (b2.mtime ?? '').localeCompare(a.mtime ?? ''));
  m.textures = dedupeRefs(textures);
  m.runs = b.runs.sort((a, b2) => (b2.lastModified ?? '').localeCompare(a.lastModified ?? ''));

  const servable = m.models.filter((r) => r.servable);
  const glbs = servable.filter((r) => r.kind === 'glb' && (r.bytes ?? 0) < 24 * 1024 * 1024);
  const pick =
    glbs.find((r) => /вход/i.test(r.role ?? '')) ??
    glbs.filter((r) => /retopo/i.test(r.path)).sort((a, b2) => (a.bytes ?? 0) - (b2.bytes ?? 0))[0] ??
    glbs.sort((a, b2) => (a.bytes ?? 0) - (b2.bytes ?? 0))[0] ??
    servable.find((r) => r.kind === 'fbx');
  if (pick) m.defaultModel = pick.path;
}

export function buildV2M(ctx: Ctx, b: PageBuild, doc: string | undefined, vocab: Vocabulary): V2MSection {
  const section: V2MSection = { dependencies: [], recommendation: [], slots: [] };
  if (doc) {
    section.doc = makeRef(ctx, SOURCES.videoToMotion, { role: 'VIDEO-TO-MOTION.md' });
    const table = mdTableAfterHeading(doc, /^##\s*6\b/);
    for (const row of table.slice(1)) {
      section.dependencies.push({
        dependency: stripMd(row[0] ?? ''),
        neededFor: stripMd(row[1] ?? ''),
        status: stripMd(row[2] ?? ''),
        who: stripMd(row[3] ?? ''),
      });
    }
    section.recommendation = mdListAfterHeading(doc, /^##\s*5\b/).map((s) => (s.length > 260 ? `${s.slice(0, 259)}…` : s));
    const harpy = doc.split(/\r?\n/).find((l) => /Harpy/.test(l) && /не применим/.test(l));
    if (harpy) section.harpyNote = stripMd(harpy);
  }
  const isHarpy = /HARPY/i.test(b.page.id) || /harpy/i.test(b.charKey ?? '');
  const cuePrefix = b.page.cuePrefix;
  const slots = b.page.clips?.slots.filter((s) => s.role === 'production') ?? [];
  const tests = b.page.clips?.slots.filter((s) => s.role === 'test') ?? [];
  const slotList: { cue: string; clip: string; slot?: ClipSlotView }[] = slots.length
    ? slots.map((s) => ({ cue: s.id, clip: s.clip, slot: s }))
    : cuePrefix
      ? STANDARD_CLIPS.map((c) => ({ cue: `${cuePrefix}-${c}`, clip: c }))
      : [];
  const openDeps = section.dependencies.filter((d) => /не |нет|отложено/i.test(d.status));
  for (const { cue, clip, slot } of slotList) {
    const vc = b.page.videoRefs?.cues.find((c) => c.cue === cue);
    const takesWithVideo = vc?.takes.filter((t) => t.video) ?? [];
    const stages: V2MStage[] = [];
    stages.push({
      key: 'reference',
      label: 'Видео-референс',
      state: takesWithVideo.length ? 'done' : vc?.takes.length ? 'partial' : 'not-started',
      detail: takesWithVideo.length
        ? `${takesWithVideo.length} ролик(ов): ${takesWithVideo.map((t) => `${t.take}${t.selected ? ' (выбран)' : ''}${t.model ? ` — ${t.model}` : ''}`).join('; ')}. ${suitabilityLine(vc!)}`
        : vc?.takes.length
          ? 'есть только промпт/материалы без ролика'
          : 'ролика нет',
    });
    const srcType = slot?.sourceType ?? 'none';
    const srcFilesOk = (slot?.files ?? []).some((f) => f.exists);
    const testClip = tests.find((t) => t.clip === clip);
    let extraction: V2MStage;
    if (isHarpy && srcType === 'none') {
      extraction = { key: 'extraction', label: 'Извлечение движения', state: 'n/a', detail: section.harpyNote ?? 'video-to-motion для крыльев не применим; клипы вручную' };
    } else if (srcType !== 'none') {
      extraction = {
        key: 'extraction',
        label: 'Извлечение движения',
        state: srcFilesOk ? 'done' : 'partial',
        detail: `источник: ${srcType}${slot?.sourceTool ? ` (${slot.sourceTool})` : ''}${srcFilesOk ? '' : ' — файл не найден'}`,
      };
    } else {
      extraction = {
        key: 'extraction',
        label: 'Извлечение движения',
        state: 'not-started',
        detail: `не начато (source.type = none)${testClip ? `; есть только тестовый клип ${testClip.id} (${testClip.statusLabel}, ${testClip.sourceType}) — не из видео` : ''}`,
      };
    }
    stages.push(extraction);
    const manualHarpy = isHarpy && srcType === 'none';
    const retargetDone = Boolean(slot?.skeleton) && srcFilesOk && (slot?.sourceType === 'blender_keyframed' || Boolean(slot?.validation.result === 'pass'));
    stages.push(
      manualHarpy
        ? { key: 'retarget', label: 'Ретаргет на скелет', state: 'n/a', detail: 'не нужен: клипы Harpy авторятся вручную прямо на скелете контракта' }
        : {
            key: 'retarget',
            label: 'Ретаргет на скелет',
            state: retargetDone ? 'done' : 'not-started',
            detail: retargetDone ? `скелет ${slot?.skeleton}` : `не выполнен (цель: ${slot?.skeleton ?? 'UM_HUMANOID_17_v1'})`,
          },
    );
    const vr = slot?.validation.result ?? 'not_run';
    stages.push({
      key: 'validation',
      label: 'Валидация validate_clip',
      state: vr === 'pass' ? 'done' : vr === 'fail' ? 'partial' : 'not-started',
      detail: vr === 'not_run' ? 'не запускалась' : `${vr}${slot?.validation.warnings.length ? `, предупреждения: ${slot.validation.warnings.join(', ')}` : ''}`,
    });
    const ueDone = slot?.ueStatus === 'technically_imported' || slot?.ueStatus === 'artistically_accepted';
    stages.push({
      key: 'ue',
      label: 'Импорт в UE',
      state: ueDone ? 'done' : 'not-started',
      detail: slot?.ueStatus ? `${vocab.clipStatus[slot.ueStatus] ?? slot.ueStatus}${slot.ueTargetPath ? ` → ${slot.ueTargetPath}` : ''}` : 'нет данных',
    });
    const current = stages.find((s) => s.state !== 'done' && s.state !== 'n/a');
    let blocker = 'Технические этапы пройдены; художественная приёмка — только актом.';
    if (manualHarpy) {
      blocker = `${section.harpyNote ?? 'Harpy: video-to-motion не применим, клипы вручную.'} Ручного клипа в слоте нет (source.type = none).`;
    } else if (current) {
      if (current.key === 'reference') blocker = `Нет видео-референса для ${cue}.`;
      else if (current.key === 'extraction')
        blocker = `Инструмент video-to-motion не выбран/не установлен${openDeps.length ? `: ${openDeps.map((d) => `${d.dependency} — ${d.status} (решает: ${d.who})`).slice(0, 3).join('; ')}` : ''}. Источник: VIDEO-TO-MOTION.md §5–6.`;
      else if (current.key === 'retarget') blocker = 'Ретаргет на скелет контракта не выполнен (VIDEO-TO-MOTION.md §4).';
      else if (current.key === 'validation') blocker = 'validate_clip.py для слота не запускался или дал fail.';
      else blocker = 'Импорт клипа в UE не выполнен.';
    } else if (stages.some((s) => s.state === 'n/a') && isHarpy) {
      blocker = section.harpyNote ?? 'Harpy: клипы вручную.';
    }
    section.slots.push({
      cue,
      clip,
      requiredMvp: slot?.requiredMvp ?? true,
      slotStatus: slot?.status,
      slotStatusLabel: slot?.statusLabel,
      stages,
      currentStage: manualHarpy ? 'Ручная анимация (не начата)' : current?.label ?? 'все технические этапы',
      blocker,
    } satisfies V2MSlot);
  }
  return section;
}

export function buildSounds(
  ctx: Ctx,
  b: PageBuild,
  soundFiles: string[],
  cueRows: Record<string, string>[],
  audio: AudioOverview,
): SoundSection {
  const id = b.page.id.toLowerCase();
  const idSlug = id.replace(/^asset-/, '').replace(/-\d+$/, '');
  const idCompact = idSlug.replace(/[^a-z0-9]+/g, '');
  const shortCompact = b.page.shortName.toLowerCase().replace(/[^a-z0-9]+/g, '');
  const key = (b.charKey ?? b.page.shortName).toLowerCase();
  const prefix = b.page.cuePrefix ? `${b.page.cuePrefix.toLowerCase()}-` : undefined;
  const matchTokens = new Set([id, key, shortCompact, idCompact].filter((t) => t.length >= 4));
  const files = soundFiles
    .filter((f) => {
      const l = f.toLowerCase();
      for (const tok of matchTokens) {
        if (l.includes(tok)) return true;
      }
      return prefix !== undefined && path.posix.basename(l).startsWith(prefix);
    })
    .map((f) => makeRef(ctx, f, { role: 'звук', origin: 'scan' }));
  const slotCues = new Set((b.page.clips?.slots ?? []).flatMap((s) => s.cue).filter((c) => /^CUE-/.test(c)));
  const cues = cueRows
    .filter(
      (r) =>
        r.cueId &&
        (slotCues.has(r.cueId) ||
          new RegExp(`\\b${escapeRe(b.charKey ?? b.page.shortName)}\\b`, 'i').test(
            `${r.triggerCondition} ${r.object} ${r.animation} ${r.vfx}`,
          )),
    )
    .map((r) => ({
      cueId: r.cueId!,
      event: r.event ?? '',
      sound: r.sound ?? '',
      durationMs: r.durationMs,
      object: r.object,
      via: slotCues.has(r.cueId!) ? 'слот клипа' : 'упоминание персонажа',
    }));
  return {
    status: files.length ? null : 'не начато',
    files,
    cues,
    cueSource: makeRef(ctx, SOURCES.cueTable, { role: 'таблица CUE 07' }),
    searchedRoots: SOUND_SCAN_ROOTS,
    ...audioForCharacter(audio, b.charKey ?? b.page.shortName, [b.page.shortName, b.page.id]),
  };
}
