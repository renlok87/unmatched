// Pure Ancient Leshen Modular Hero Contract & Combat State Logic (ES Module).
// Used by formal explicit-state verification (verify/leshen-contract-check.mjs) and live JSON/export checks.

export const LESHEN_PARTS = ['SkullAntlers', 'Claws', 'MossWraps', 'ShoulderBranches', 'RitualFetishes', 'BlightMantle', 'FrostCrystals'];
export const LESHEN_PROPS = ['CrowShoulder', 'CrowForearmR', 'CrowForearmL'];

export const LESHEN_SKINS = {
  classic: {
    id: 'classic',
    hiddenParts: ['RitualFetishes', 'BlightMantle', 'FrostCrystals'],
    hiddenProps: [],
  },
  frostwood: {
    id: 'frostwood',
    hiddenParts: ['RitualFetishes', 'BlightMantle'],
    hiddenProps: [],
  },
  ashen_blight: {
    id: 'ashen_blight',
    hiddenParts: ['MossWraps', 'ShoulderBranches', 'FrostCrystals'],
    hiddenProps: [],
  },
};

export const VALID_CLIPS = ['Idle', 'Walk', 'LungeAttack', 'HitReact', 'DefenseBlock', 'Victory', 'DeathSettle'];
export const VALID_EVENTS = ['MoveStart', 'MoveEnd', 'Attack', 'Blocked', 'Damaged', 'Victory', 'ClipFinished', 'Defeated'];

export function computeModularScale(budgetUU, figureTopUU, boundsTopUU) {
  if (!Number.isFinite(budgetUU) || budgetUU <= 0) throw new Error('budgetUU must be positive');
  if (!Number.isFinite(figureTopUU) || figureTopUU <= 0) throw new Error('figureTopUU must be positive');
  if (!Number.isFinite(boundsTopUU) || boundsTopUU < figureTopUU) throw new Error('boundsTopUU must be >= figureTopUU');
  const scale = Math.max(0.25, Math.min(2.0, budgetUU / figureTopUU));
  const antlerRatio = boundsTopUU / figureTopUU;
  return {
    scale: Math.round(scale * 10000) / 10000,
    antlerRatio: Math.round(antlerRatio * 10000) / 10000,
    inHeroBand: scale >= 0.35 && scale <= 0.55,
  };
}

export function validateSocketReadback(errCm) {
  if (!Number.isFinite(errCm) || errCm < 0 || errCm > 0.05) {
    throw new Error('socket readback error out of [0, 0.05] cm');
  }
  return true;
}

export function validateClipTiming(fps, idleFrames, lungeContactFrame) {
  if (!Number.isInteger(fps) || fps !== 24) throw new Error('fps must be 24');
  if (!Number.isInteger(idleFrames) || idleFrames !== 56) throw new Error('idleFrames must be 56');
  if (!Number.isInteger(lungeContactFrame) || lungeContactFrame !== 8) throw new Error('lungeContactFrame must be 8');
  return {
    idleSeconds: Math.round((idleFrames / fps) * 10000) / 10000,
    contactSeconds: Math.round((lungeContactFrame / fps) * 10000) / 10000,
  };
}

export function initialHeroState() {
  return {
    skinId: 'classic',
    visibleParts: LESHEN_PARTS.length - LESHEN_SKINS.classic.hiddenParts.length,
    visibleProps: LESHEN_PROPS.length - LESHEN_SKINS.classic.hiddenProps.length,
    clip: 'Idle',
    hitTintActive: false,
    dissolveProgress: 0,
  };
}

export function switchSkin(state, skinId) {
  if (typeof skinId !== 'string' || !Object.prototype.hasOwnProperty.call(LESHEN_SKINS, skinId)) {
    throw new Error(`unknown skinId: ${String(skinId)}`);
  }
  if (state.clip === 'DeathSettle' && state.dissolveProgress >= 1) {
    throw new Error('cannot switch skin once dissolved');
  }
  const spec = LESHEN_SKINS[skinId];
  return {
    ...state,
    skinId: spec.id,
    visibleParts: LESHEN_PARTS.length - spec.hiddenParts.length,
    visibleProps: LESHEN_PROPS.length - spec.hiddenProps.length,
  };
}

export function stepCombatClip(state, event) {
  if (typeof event !== 'string' || !VALID_EVENTS.includes(event)) {
    throw new Error(`invalid combat event: ${String(event)}`);
  }
  if (state.clip === 'DeathSettle') {
    throw new Error('DeathSettle is terminal');
  }
  let clip = state.clip;
  let hitTintActive = false;
  if (event === 'Defeated') {
    clip = 'DeathSettle';
  } else if (event === 'Damaged') {
    clip = 'HitReact';
    hitTintActive = true;
  } else if (event === 'Attack') {
    clip = 'LungeAttack';
  } else if (event === 'Blocked') {
    clip = 'DefenseBlock';
  } else if (event === 'Victory') {
    clip = 'Victory';
  } else if (event === 'MoveStart') {
    clip = 'Walk';
  } else if (event === 'MoveEnd') {
    if (state.clip !== 'Walk') throw new Error('MoveEnd only valid during Walk');
    clip = 'Idle';
  } else if (event === 'ClipFinished') {
    if (!['LungeAttack', 'HitReact', 'DefenseBlock', 'Victory'].includes(state.clip)) {
      throw new Error('ClipFinished only valid for one-shot clips');
    }
    clip = 'Idle';
  }
  return { ...state, clip, hitTintActive };
}

export function advanceDissolve(state, step) {
  if (state.clip !== 'DeathSettle') throw new Error('dissolve requires DeathSettle');
  if (!Number.isInteger(step) || step < 1 || step > 2) throw new Error('dissolve step must be 1 or 2');
  if (state.dissolveProgress >= 2) throw new Error('already fully dissolved');
  const next = Math.min(2, state.dissolveProgress + step);
  return { ...state, dissolveProgress: next, hitTintActive: false };
}
