"""Author one compact closed-jaw Wolf recoil on the canonical H2 quadruped."""
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'helpers'))
import author_wolf_lunge_r2 as h2

FPS, LAST, CHEST_ACCENT, HEAD_ACCENT = 24, 10, 4, 5
CHEST = (0, .25, .50, .75, 1, .75, .50, .25, 0, 0, 0)
HEAD = (0, .04, .12, .36, .71, 1, .70, .38, .12, 0, 0)
FRAMES = tuple(step / 4 for step in range(4 * LAST + 1))
CLIP = 'AM_Wolf_HitReact_H2FlowCue'
VIDEO = h2.MAIN / 'art/animation-refs/ASSET-WOLF-001/tabletop-metal/Wolf/h2-preview/HitReact-Flow/A/ref.mp4'
REVIEW = VIDEO.parents[1] / 'review.json'
EXPECTED_VIDEO = '45a3fa617dfb68aab8f57d76fe59305b264a34782e5232c5a98f537cc2bc402f'
# These settings affect only the imported probe helpers in this Blender process.
h2.LAST, h2.ACCENT, h2.SAMPLES = LAST, CHEST_ACCENT, FRAMES
h2.pulse = lambda frame: max(CHEST[int(frame)], HEAD[int(frame)])


class Recoil(h2.Author):
    def matrices_for_frame(self, frame):
        rest = self.rest
        shoulder, muzzle = CHEST[frame], HEAD[frame]
        if shoulder == muzzle == 0:
            return rest
        chest = self.shift(-.12 * shoulder, .472 * shoulder)
        neck = self.shift(-.63 * muzzle, .91 * muzzle)
        head = self.shift(-1.03 * muzzle, 1.21 * muzzle)
        mapped = dict(rest)
        mapped['chest'] = chest @ rest['chest']
        mapped['neck'] = neck @ self.pitch(rest['neck'].translation, 2.1 * muzzle) @ rest['neck']
        mapped['head'] = head @ self.pitch(rest['head'].translation, 4.0 * muzzle) @ rest['head']
        for side in ('L', 'R'):
            upper, lower, paw = (f'fore_{part}.{side}' for part in ('upper', 'lower', 'paw'))
            a, k, p = (rest[name].translation for name in (upper, lower, paw))
            start = chest @ a
            knee = h2.solve_knee(start, p, (k - a).length, (p - k).length, chest @ k)
            mapped[upper], mapped[lower] = h2.aim(rest[upper], start, knee), h2.aim(rest[lower], knee, p)
        return mapped


def check_motion(rows, gauge):
    def descent_then_return(values, accent):
        if not all(b <= a + .0001 for a, b in zip(values[:accent], values[1:accent + 1])):
            raise ValueError('More than one descending impulse')
        if not all(b >= a - .0001 for a, b in zip(values[accent:], values[accent + 1:])):
            raise ValueError('A second drop or overshoot appeared on the return')

    chest_z = [x['chestDisplacementUU'][2] for x in rows]
    muzzle_z = [x['muzzleMedianDisplacementUU'][2] for x in rows]
    descent_then_return(chest_z, CHEST_ACCENT * 4)
    descent_then_return(muzzle_z, HEAD_ACCENT * 4)
    s = gauge.summarize(rows)
    s.update({
        'muzzleAccent': rows[HEAD_ACCENT * 4],
        'maxMuzzleHeightAboveNeutralUU': max(muzzle_z),
        'maxTerminalHoldVertexDriftUU': max(x['maxBodyVertexDisplacementUU'] for x in rows[36:]),
    })
    x, _, z = s['muzzleAccent']['muzzleMedianDisplacementUU']
    if not (x < -.60 and z < -1.0 and chest_z[CHEST_ACCENT * 4] < -.44):
        raise ValueError(f'Recoil is too small or directed the wrong way: muzzle {x,z}')
    if (s['maxMuzzleHeightAboveNeutralUU'] > .0003
            or s['maxTerminalHoldVertexDriftUU'] > .00045
            or max(s['maxPawDriftUU'].values()) > .008
            or s['maxPinnedBoneHeadDriftUU'] > .007
            or s['minDeckClearanceUU'] < -.003
            or s['maxRigidHeadDistanceDeltaUU'] > .0001
            or max(s['maxBodyRadiusUU'], s['staticPedestalRadiusUU']) > h2.RADIUS):
        raise ValueError(json.dumps(s, indent=2))
    return s


def main():
    for path, expected in ((h2.SOURCE, h2.SOURCE_SHA), (h2.BASE, h2.BASE_SHA), (VIDEO, EXPECTED_VIDEO)):
        if h2.digest(path) != expected:
            raise ValueError(f'Frozen input changed: {path}')
    decision = json.loads(REVIEW.read_bytes())
    cue = decision['boundedConcept']
    if decision['decision'] != 'retake' or cue['variant'] != 'A' or cue['sha256'] != EXPECTED_VIDEO:
        raise ValueError('Flow decision has changed')
    if cue['motionCues'][0]['frames'] != [16, 28]:
        raise ValueError('Use only the reviewed recoil interval')

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    body, rig = h2.load(h2.SOURCE)
    pedestal, _ = h2.load(h2.BASE)
    scene.render.fps, scene.render.fps_base = FPS, 1
    scene.frame_start, scene.frame_end = 0, LAST
    scene.frame_set(0)
    if len(rig.pose.bones) != 18 or any('jaw' in bone.name.lower() for bone in rig.pose.bones):
        raise ValueError('Expected the approved 18-bone Wolf with integrated closed jaw')
    author = Recoil(rig)
    gauge = h2.Gauge(body, pedestal, rig)
    previous = {}
    for frame in range(LAST + 1):
        author.apply(author.matrices_for_frame(frame), frame, previous)
    action = rig.animation_data.action
    action.name = CLIP
    for curve in action.layers[0].strips[0].channelbag(rig.animation_data.action_slot).fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'

    authored, native = [], []
    for frame in FRAMES:
        h2.set_frame(scene, frame)
        pose = h2.world_pose(rig)
        coordinates = h2.points(body) * h2.TO_UU
        authored.append((pose, coordinates))
        native.append(gauge.sample(frame, coordinates, pose))
    native_summary = check_motion(native, gauge)
    fbx = ROOT / (CLIP + '.fbx')
    preset = json.loads((h2.MAIN / 'blender/_tools/presets/UM_FBX_v1.json').read_bytes())
    scale = rig.scale.copy()
    rig.scale *= 100
    bpy.context.view_layer.update()
    h2.export_clip(rig, [], fbx, preset)
    rig.scale = scale
    bpy.context.view_layer.update()
    decoded, exchange = h2.read_fbx(scene, fbx, author, gauge, authored)
    offline_summary = check_motion(decoded, gauge)
    report = {
        'status':'pass','scope':'Offline H2 hit reaction after reviewed Flow cue',
        'productionEligibility':False,
        'sourceReview':{'path':REVIEW.relative_to(h2.MAIN).as_posix(),'sha256':h2.digest(REVIEW),'packetId':decision['packetId']},
        'sourceClip':{'path':VIDEO.relative_to(h2.MAIN).as_posix(),'sha256':EXPECTED_VIDEO,'variant':'A','frames':[16,28],'fullPairDecision':'retake'},
        'bodySHA256':h2.SOURCE_SHA,'pedestalSHA256':h2.BASE_SHA,
        'referenceScale':h2.FIGURE['scale'],'animationFbx':fbx.name,'animationFbxSHA256':h2.digest(fbx),
        'fps':FPS,'intervals':LAST,'quarterPoses':len(FRAMES),
        'chestAccentFrame':CHEST_ACCENT,'muzzleAccentFrame':HEAD_ACCENT,'neutralHoldFirstFrame':9,
        'native':native_summary,'reimported':offline_summary,'fbxExchange':exchange,
        'nativeSampleMetrics':native,'reimportedSampleMetrics':decoded,'boardRuns':0,
    }
    (ROOT/'wolf-hitreact-offline.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('WOLF_HITREACT_H2_PASS', json.dumps(offline_summary, separators=(',',':')), flush=True)


if __name__ == "__main__":
    main()
