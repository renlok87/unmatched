"""Render authored map illustrations and export the lit surroundings from original MapKit assets.

Run with Blender, then run author_mapkit_boards.py and import through the worktree editor.
Use --live-field-only to export runtime terrain without rebuilding the baked illustration.
"""
from math import ceil, cos, sin, pi, radians, exp, hypot
from pathlib import Path
from random import Random
import json
import sys

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / "env_kit")]
import k_blender as kit
from build_mapkit_library import EXPORT as LIBRARY_EXPORT
from mapkit_library_data import FIELD as CC0_FIELD, asset_name as library_asset_name
from mapkit_prop_refinement import export_variant, smooth_oak
from mapkit_scene_data import MAPS, REFINED_PROPS, RUNS, SCENE_ANCHOR, SURFACES, field_name, scene_name

OUT = REPO / "scraped-data/derived/maps"
TEX = REPO / "art/material-library/cc0-raw"
CANDIDATES = REPO / "art/pipeline-candidates"
FIELD_W, FIELD_H = 1337, 866
BASIS = 2 / 3
SLOTS = {key: i for i, key in enumerate(SURFACES)}


def blend_pos(p):
    x, y, z = p
    return Vector((-y/100, -x/100, z/100))


def srgb(hex_code):
    c = [int(hex_code[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v < .04045 else ((v+.055)/1.055)**2.4 for v in c)


class Geometry:
    def __init__(self, name, origin):
        self.mesh = kit.MeshBuilder(name, n_uv=1)
        self.origin = origin

    def face(self, points, key, axis="xy"):
        tiling = SURFACES[key][3]
        axes = {"xy":(0,1), "xz":(0,2), "yz":(1,2)}[axis]
        if key=="forestfloor":
            uv=[((p[0]+1310)/2630,(p[1]+1000)/2000) for p in points]
        else:
            uv=[(p[axes[0]]/tiling,p[axes[1]]/tiling) for p in points]
        base = self.mesh.add_verts(tuple(tuple(p[i]-self.origin[i] for i in range(3)) for p in points))
        self.mesh.add_face(range(base,base+len(points)),uv,SLOTS[key])

    def box(self, key, x0, x1, y0, y1, z0, z1):
        a,b,c,d = (x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0)
        A,B,C,D = (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)
        self.face((A,B,C,D),key)
        self.face((d,c,b,a),key)
        self.face((a,b,B,A),key,"xz")
        self.face((b,c,C,B),key,"yz")
        self.face((c,d,D,C),key,"xz")
        self.face((d,a,A,D),key,"yz")

    def ellipse(self,key,x,y,rx,ry,z,n=48):
        ring = [(x+rx*cos(2*pi*i/n),y+ry*sin(2*pi*i/n),z) for i in range(n)]
        for i,p in enumerate(ring):
            self.face(((x,y,z),p,ring[(i+1)%n]),key)

    def mound(self, x, y, z, rx, ry, height, base, top, seed, segments=11):
        rng = Random(seed)
        rim, shoulder = [], []
        angle = rng.random() * pi
        for i in range(segments):
            a = angle + i*2*pi/segments
            edge = rng.uniform(.79,1.13)
            mid = rng.uniform(.45,.69)
            rim.append((x+rx*cos(a)*edge,y+ry*sin(a)*edge,z))
            shoulder.append((x+rx*cos(a)*mid,y+ry*sin(a)*mid,z+height*rng.uniform(.67,.91)))
        peak = (x+rx*.11,y-ry*.15,z+height)
        for i in range(segments):
            j = (i+1)%segments
            self.face((rim[i],rim[j],shoulder[j]),base)
            self.face((rim[i],shoulder[j],shoulder[i]),base)
            self.face((shoulder[i],shoulder[j],peak),top)

    def arch(self, x, y, spring, radius, width, depth, material):
        for i in range(13):
            a,b = i*pi/13,(i+1)*pi/13
            r = radius+width
            ring = [(x+radius*cos(a),spring+radius*sin(a)),(x+r*cos(a),spring+r*sin(a)),
                    (x+r*cos(b),spring+r*sin(b)),(x+radius*cos(b),spring+radius*sin(b))]
            back = [(a,y,b) for a,b in ring]
            front = [(a,y+depth,b) for a,b in ring]
            self.face(back,material,"xz")
            self.face(front[::-1],material,"xz")
            for j in range(4):
                k=(j+1)%4
                side_axis = "yz" if abs(ring[j][1]-ring[k][1]) > abs(ring[j][0]-ring[k][0]) else "xy"
                self.face((back[j],front[j],front[k],back[k]),material,side_axis)

    def path(self, points, half_width, height, material, thickness=0):
        strips=[]
        for i,(x,y) in enumerate(points):
            before=points[max(0,i-1)]
            after=points[min(len(points)-1,i+1)]
            dx,dy=after[0]-before[0],after[1]-before[1]
            width=half_width/hypot(dx,dy)
            strips.append(((x-dy*width,y+dx*width,height),(x+dy*width,y-dx*width,height)))
        for (a,b),(d,c) in zip(strips,strips[1:]):
            self.face((a,b,c,d),material)
            if thickness:
                self.path_side(b, c, thickness, material)
                self.path_side(d, a, thickness, material)
        if thickness:
            self.path_side(*strips[0], thickness, material)
            self.path_side(*reversed(strips[-1]), thickness, material)

    def path_side(self, a, b, thickness, material):
        x, y, z = a
        xx, yy, zz = b
        axis = "xz" if abs(xx-x) >= abs(yy-y) else "yz"
        self.face(((x, y, z-thickness), (xx, yy, zz-thickness), b, a), material, axis)


def runner(g, x0, x1, y0, y1, z):
    g.box("runnerbinding",x0,x1,y0,y1,z,z+.4)
    g.box("runner",x0+4,x1-4,y0+4,y1-4,z+.4,z+.8)
    for y in (y0+10,y1-12):
        g.box("runnerbinding",x0+4,x1-4,y,y+2,z+.8,z+1)
    w=(x1-x0-22)/6
    for band in (y0+13,y1-20):
        for i in range(6):
            x=x0+11+i*w
            g.face(((x,band,z+1.1),(x+w*.45,band-3,z+1.1),(x+w,band,z+1.1),
                    (x+w*.45,band+3,z+1.1)),"runnerbinding")

def garden_bed(g, x, y, rx, ry, z, seed, clipped_hedge=True):
    if not clipped_hedge:
        g.mound(x,y,z-2,rx,ry,3.5,"court","earth",seed,24)
        return
    g.mound(x,y,z-2,rx,ry,10,"trim","earth",seed)
    rng=Random(seed)
    for i in range(7):
        a=i*2*pi/7
        px=x+rx*.59*cos(a)
        py=y+ry*.59*sin(a)
        g.mound(px,py,z+5,rx*rng.uniform(.28,.43),ry*rng.uniform(.28,.49),
                rng.uniform(13,24),"leaf","fernleaf" if i%3==0 else "leaf",seed+i,8)


def doorway(g, x, y, z, width, height, material):
    jamb=9
    r=width/2
    for sign in (-1,1):
        pier=x+sign*(r+jamb/2)
        g.box(material,pier-jamb/2,pier+jamb/2,y,y+16,z,z+height)
        g.box("trim",pier-8,pier+8,y-2,y+18,z,z+8)
        g.box("trim",pier-6,pier+6,y-3,y+19,z+height-5,z+height+3)
    g.arch(x,y,z+height,r,jamb,16,material)


def drape(g, x, y, z, width, height):
    for i in range(9):
        a=x+i*width/9
        b=x+(i+1)*width/9
        d0=y+6*sin(i*pi*.67)
        d1=y+6*sin((i+1)*pi*.67)
        g.face(((a+width*.19,d0,z),(b+width*.19,d1,z+2*cos(i)),(b,d1,z+height),
                (a,d0,z+height)),"drape","xz")
    g.box("brass",x-3,x+width+3,y-3,y+3,z+height,z+height+3)


def turned_post(g, x, y, low, height, radius):
    profile = ((0, .95), (.12, .92), (.19, .59), (.30, .88), (.39, .48),
               (.67, .43), (.78, .74), (.88, .62), (.96, .84), (1, .87))
    for (a, ra), (b, rb) in zip(profile, profile[1:]):
        for i in range(12):
            p, q = 2*pi*i/12, 2*pi*(i+1)/12
            g.face(tuple((x+cos(angle)*r*radius,y+sin(angle)*r*radius,low+height*h)
                         for angle,r,h in ((p,ra,a),(q,ra,a),(q,rb,b),(p,rb,b))), "oak", "xz")


def stair_hall(g, x, front, width, depth, rise, z, steps, solid_rails=False):
    x0, x1 = x-width/2, x+width/2
    segment = depth/steps
    riser = rise/steps
    for i in range(steps):
        near, far = front-i*segment, front-(i+1)*segment
        top = z+(i+1)*riser
        g.box("oak",x0,x1,far,near,z,top-1)
        g.box("wood",x0-1,x1+1,far,near+1.5,top-1,top)
        g.box("runner",x0+width*.16,x1-width*.16,far,near+1,top,top+.45)
        for side in (-1, 1):
            xx=x+side*(width/2-4)
            for xxr in (-1,1):
                g.box("runnerbinding",x+side*width*.335+xxr*.7,x+side*width*.335+xxr*.7+.5,
                      far,near+1,top+.46,top+.62)
            if i % 2 == 0:
                turned_post(g,xx,(near+far)/2,top,22,2.1)
            rail_top = ((xx-2.4,near,top+21),(xx+2.4,near,top+21),
                        (xx+2.4,far,top+21+riser),(xx-2.4,far,top+21+riser))
            if solid_rails:
                rail_top = rail_top[::-1]
                g.face(rail_top, "oak")
                for a, b in zip(rail_top, rail_top[1:] + rail_top[:1]):
                    g.path_side(a, b, 2.4, "wood")
            else:
                g.face(rail_top, "oak")
                g.face(((xx-2.9,near,top+20.4),(xx+2.9,near,top+20.4),
                        (xx+2.9,far,top+20.4+riser),(xx-2.9,far,top+20.4+riser)),"wood")
    landing = front-depth
    g.box("wood",x0-6,x1+6,landing-43,landing,z,z+rise)
    g.box("runner",x0+width*.16,x1-width*.16,landing-38,landing,z+rise,z+rise+.6)
    for xx in (x0-1,x1+1):
        for yy,zz in ((front,z),(landing,z+rise)):
            g.box("oak",xx-4,xx+4,yy-4,yy+4,zz,zz+26)
            turned_post(g,xx,yy,zz+26,5,5)


def panelled_return(g, start, end, y, z, height):
    g.box("oak",start,end,y-9,y,z,z+height)
    g.box("wood",start-1,end+1,y-11,y+2,z+height-2,z+height+2)
    g.box("trim",start,end,y-11,y+2,z,z+3.5)
    for x in range(start+5,end-25,50):
        g.box("wood",x,x+44,y,y+1.8,z+6,z+height-7)
        g.box("oak",x+4,x+40,y+1.8,y+3,z+10,z+height-11)
        g.box("wood",x+7,x+37,y+3,y+3.5,z+13,z+height-14)


def manor_scene(g, field):
    """Warm rear/right cutaway, cool stone terraces from the side down to the gate."""
    if field:
        g.box("court",-459,459,-300,300,-11,0)
        walk=((-337,-305),(-337,-181),(-356,-64),(-353,89),(-322,171),(-271,225),(-179,240),(70,234),(273,225),(458,217))
        side=((-446,-242),(-343,-230),(-272,-225),(-180,-214),(-115,-190))
        for route,size in ((walk,45),(side,39)):
            g.path(route,size+6,1,"trim")
            g.path(route,size,2,"stone")
        for y in (-120,35,137):
            garden_bed(g,-420,y,32,38,1,300+y,False)
        garden_bed(g,-233,-88,53,43,1,367,False)
        garden_bed(g,-274,16,38,29,1,411,False)
        for offset in (0,1,2,3):
            g.box("trim",-253,-126,163+offset*6,194-offset*3,0,2+offset*3)
        g.ellipse("trim",-289,122,32,29,4,24)
        g.box("wood",-136,455,-294,153,-4,3)
        for material,x0,x1,y0,y1 in (
            ("oak",-132,197,-285,-48),("violet",220,447,-285,-48),
            ("green",50,447,-25,145),("oak",-132,24,-23,143),
        ):
            g.box(material,x0,x1,y0,y1,3,5)
        for x0,x1,y0,y1 in ((-142,-128,-295,153),(-133,203,-297,-283),(219,452,-297,-283),
                             (198,215,-289,-129),(26,38,32,148),(327,447,144,156)):
            g.box("oak",x0,x1,y0,y1,5,34)
            g.box("wood",x0-1,x1+1,y0-1,y1+1,33,37)
        panelled_return(g,-123,25,-40,5,32)
        panelled_return(g,151,448,-40,5,32)
        panelled_return(g,232,437,145,5,24)
        runner(g,-103,37,-206,-83,5)
        runner(g,59,117,-284,-53,5)
        runner(g,255,412,-232,-122,5)
        runner(g,-111,5,12,124,5)
        stair_hall(g,88,124,109,149,35,5,11)
        return
    g.box("ashlar",-1110,1110,-880,824,-190,-52)
    g.box("court",-1100,1100,-857,807,-53,-21)
    g.box("moss",-1110,-730,-860,823,-20,-15)
    g.box("moss",740,1100,-830,809,-20,-14)
    g.box("moss",-740,740,482,810,-20,-15)
    g.box("stone",-760,750,369,508,-24,-16)
    g.box("stone",-681,-491,-476,373,-24,-17)
    g.box("stone",-760,806,-550,-465,-24,-15)
    g.box("stone",-360,-102,327,506,-23,-14)
    for step in range(5):
        y=362-step*18
        g.box("trim",-369+step*9,-74-step*9,y,y+19,-21,-10+step*3)
        g.box("ashlar",-374+step*9,-369+step*9,y,y+19,-11,-5+step*3)
    approach=((-225,472),(-225,377),(-356,351),(-485,325),(-566,237),(-583,49),(-577,-165),(-565,-322))
    g.path(approach,42,-13.2,"trim")
    g.path(approach,38,-12.8,"stone")
    # Raised timber floor open toward the camera.
    g.box("stone",-468,801,-585,-309,-53,-14)
    g.box("wood",-466,797,-582,-312,-15,0)
    g.box("green",472,790,-313,210,-20,0)
    g.box("stone",472,791,208,242,-24,-11)
    g.box("violet",190,447,-493,-321,-.2,1)
    g.box("oak",-424,94,-493,-321,-.2,1)
    g.box("wood",104,183,-582,-314,-1,1)
    runner(g,-274,21,-455,-321,1)
    runner(g,196,406,-455,-325,1)
    runner(g,510,725,-241,1,1)
    # Solid wall segments, inset glass, cap moulding and panel rails.
    g.box("stone",-477,805,-589,-579,-8,31)
    g.box("oak",-475,801,-587,-571,31,146)
    g.box("wood",-477,805,-597,-565,145,160)
    for x in range(-429,762,123):
        g.box("wood",x,x+102,-571,-565,12,56)
        g.box("oak",x+7,x+95,-565,-561,18,47)
        g.box("wood",x-7,x-1,-575,-561,8,146)
    for x in (-337,39,472,676):
        g.box("stone",x-45,x+45,-574,-560,64,140)
        g.box("windows",x-36,x+36,-560,-556,71,133)
        g.box("wood",x-2,x+2,-556,-550,70,136)
        g.box("wood",x-37,x+37,-557,-551,100,104)
        g.arch(x,-558,105,36,8,10,"trim")
        drape(g,x-50,-549,64,24,71)
        drape(g,x+21,-549,70,24,65)
    # Interior jambs and low partition walls keep the three areas legible in cutaway.
    stair_hall(g,96,-321,106,142,69,1,11)
    doorway(g,96,-502,70,63,121,"oak")
    panelled_return(g,-449,31,-503,0,39)
    panelled_return(g,158,446,-504,0,38)
    panelled_return(g,475,624,-327,0,52)
    panelled_return(g,697,776,-327,0,52)
    doorway(g,666,-332,0,69,89,"oak")
    g.box("oak",465,480,-524,-319,0,58)
    g.box("oak",465,482,-273,-123,0,67)
    g.box("trim",462,485,-279,-122,65,71)
    # Library shelving and a short return wall enclosing the parlor.
    g.box("oak",784,801,-572,172,0,115)
    g.box("wood",776,806,-571,181,110,124)
    for y in range(-530,161,93):
        g.box("wood",774,790,y,y+72,20,62)
    # Carved display plinth beside the hall landing.
    for width,z in ((34,0),(31,5),(24,10),(27,54),(30,58)):
        g.box("stone",459-width/2,459+width/2,-507-width/2,-507+width/2,z,
              54 if z==10 else z+5)
    # Low stone garden wall, wrought-iron rail and hedges along the opening.
    for x0,x1 in ((-776,-395),(-66,725)):
        g.box("stone",x0,x1,432,466,-21,-4)
        g.box("iron",x0,x1,445,450,21,24)
        for x in range(x0+12,x1-8,24):
            g.box("iron",x,x+3,445,448,-4,32)
        for x in range(x0,x1-25,110):
            g.box("stone",x,x+15,437,463,-12,34)
    for y in (-452,-312,-101,66,238,348):
        garden_bed(g,-753,y+36,69,52,-16,1100+y)
    for x in (-678,-494,64,242,418,647):
        garden_bed(g,x+42,530,59,42,-16,2400+x)
    for x,y,rx,ry in ((-703,258,48,47),(-663,-304,59,31),(545,266,62,42),(706,186,74,47),(638,346,55,34)):
        garden_bed(g,x,y,rx,ry,-17,1600+x+y)


def manor_live_field(g):
    """Zero-origin cutaway garden and room floors with a stair clear of the movement graph."""
    half_x, half_y = FIELD_W * BASIS / 2, FIELD_H * BASIS / 2
    g.box("court", -half_x, half_x, -half_y, half_y, -11, -2.85)

    # Paving with a contrasting stone border separates the carriage loop and stair approach.
    loop = ((-365, -half_y), (-365, 104), (-338, 149), (-283, 191), (-220, 215), (half_x, 215))
    passage = ((-407, -214), (-278, -214), (-128, -214))
    stair_approach = ((-283, 191), (-216, 186), (-170, 155), (-150, 112), (-150, 65))
    for route, half_width, grade in ((loop, 39, -1.85), (passage, 27, -1.82), (stair_approach, 27, -1.80)):
        g.path(route, half_width + 3, grade - .52, "trim", thickness=1.2)
        g.path(route, half_width, grade, "stone", thickness=1.0)

    # The beds sit between the two west columns and outside the east-west links.
    for y, seed in ((-46, 8433), (47, 9563)):
        g.box("trim", -331, -254, y - 18, y + 18, -3, 3.4)
        g.box("ashlar", -328, -257, y - 19, y + 19, 3.4, 4.5)
        g.mound(-292, y, 4.45, 35, 14, 4, "earth", "moss", seed, 15)

    # The three inset wood finishes leave all movement lines and pieces above the floors.
    g.box("wood", -116, half_x, -half_y, 161, -4, -2.28)
    for material, x0, x1, y0, y1 in (
        ("oak", -113, 45, -half_y, -43),
        ("violet", 126, half_x, -half_y, -43),
        ("green", 126, half_x, -35, 152),
    ):
        g.box(material, x0, x1, y0, y1, -2.29, -2.02)
    g.box("trim", -118, -115, -half_y, 161, -2.9, -1.84)
    g.box("trim", -117, half_x, 159, 164, -2.9, -1.82)
    runner(g, 43, 101, -half_y + 8, 154, -1.88)
    runner(g, 251, 325, -182, -138, -1.88)

    # The narrow stair fits the offset strip between the courtyard and nearest room space.
    stair_hall(g, -150, 65, 50, 130, 34, -2.35, 9, solid_rails=True)
    panelled_return(g, -110, 19, -52, -2.02, 16)
    panelled_return(g, 146, 175, -52, -2.02, 16)
    panelled_return(g, 263, 310, -52, -2.02, 16)


FOREST_FIELD_BASE_Z = -2.65
FOREST_FIELD_GRID_UU = 9.0


def terrain_blend(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def forest_live_height(half_x, half_y, grid_diagonal):
    """Return height in board UU. Reserve the flat, playable core of the preview graph."""
    path = REPO / "backend/prisma/fixtures/boards/sherwood-forest.topology.json"
    topology = json.loads(path.read_text(encoding="utf-8"))
    centres = {space["id"]: (space["layout"]["x"] * BASIS - half_x,
                            space["layout"]["y"] * BASIS - half_y)
               for space in topology["spaces"]}
    marker_radius = topology["spaceRadiusPx"] * BASIS + 8
    links = []
    for a, b in topology["edges"]:
        x, y = centres[a]
        dx, dy = centres[b][0] - x, centres[b][1] - y
        links.append((x, y, dx, dy, 1.0 / (dx * dx + dy * dy)))

    def height(x, y):
        clearance = min(hypot(x - cx, y - cy) for cx, cy in centres.values()) - marker_radius
        for lx, ly, dx, dy, inverse_length_sq in links:
            t = min(1.0, max(0.0, ((x - lx) * dx + (y - ly) * dy) * inverse_length_sq))
            clearance = min(clearance, hypot(x - lx - t * dx, y - ly - t * dy) - 14)
        # The extra grid diagonal keeps entire triangle interiors out of marker and link reserves.
        rise_mask = terrain_blend((clearance - grid_diagonal) / 26)
        edge_mask = terrain_blend(min(half_x - abs(x), half_y - abs(y)) / 30)
        grove = 19 * exp(-((x + 389) / 86) ** 2 - ((y + 40) / 179) ** 2)
        clearing = 15 * exp(-((x + 62) / 108) ** 2 - ((y - 43) / 124) ** 2)
        east_bank = 21 * exp(-((x - 406) / 73) ** 2 - ((y - 18) / 189) ** 2)
        ridge = 16 * exp(-((x + 0.92 * y - 222) / 75) ** 2 - ((y - 35) / 188) ** 2)
        verge = 9 * exp(-((x + 140) / 137) ** 2 - ((y - 253) / 58) ** 2)
        micro = 3 + 1.5 * sin(x / 23 + y / 39) + 1.5 * cos(y / 31 - x / 63)
        return FOREST_FIELD_BASE_Z + (grove + clearing + east_bank + ridge + verge + micro) * rise_mask * edge_mask

    return height


def forest_live_field(g):
    """Continuous mossy forest floor with smooth contours and the existing world-aligned albedo."""
    half_x, half_y = FIELD_W * BASIS / 2, FIELD_H * BASIS / 2
    g.box("earth", -half_x, half_x, -half_y, half_y, -12, -3.2)
    nx, ny = ceil(2 * half_x / FOREST_FIELD_GRID_UU), ceil(2 * half_y / FOREST_FIELD_GRID_UU)
    dx, dy = 2 * half_x / nx, 2 * half_y / ny
    height = forest_live_height(half_x, half_y, hypot(dx, dy))
    positions = [(i * dx - half_x, j * dy - half_y) for j in range(ny + 1) for i in range(nx + 1)]
    uv = [((x + 1310) / 2630, (y + 1000) / 2000) for x, y in positions]
    base = g.mesh.add_verts((x, y, height(x, y)) for x, y in positions)
    stride = nx + 1
    for j in range(ny):
        for i in range(nx):
            a = j * stride + i
            for face in ((a, a + 1, a + stride + 1), (a, a + stride + 1, a + stride)):
                g.mesh.add_face([base + index for index in face],
                                [uv[index] for index in face], SLOTS["forestfloor"])


LIVE_FIELD_BUILDERS = {
    "baskerville-manor": manor_live_field,
    "sherwood-forest": forest_live_field,
}


def export_live_field(key):
    spec = MAPS[key]
    path = OUT / key / f"{field_name(spec)}.fbx"
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    geometry = Geometry(field_name(spec), (0, 0, 0))
    LIVE_FIELD_BUILDERS[key](geometry)
    materials = [kit.flat_material(f"MapKit_{surface}") for surface in SURFACES]
    terrain = geometry.mesh.to_object(materials)
    for polygon in terrain.data.polygons:
        if polygon.material_index == SLOTS["forestfloor"]:
            polygon.use_smooth = True
    kit.export(terrain, path)


def forest_scene(g, field):
    extent_x,extent_y = (470,310) if field else (1280,960)
    step = 24 if field else 36
    columns,rows = int(2*extent_x/step)+1,int(2*extent_y/step)+1
    def height(x,y):
        bump=6*sin(x/106)+5*cos(y/97)+3*sin((x+y)/56)
        if field:
            grove = 12*exp(-((x+335)/125)**2-((y+30)/210)**2)
            shelf = 11*exp(-((x+1.05*y-190)/62)**2-((y+85)/188)**2)
            return 1+bump*.64+grove+shelf
        relief=0.0
        for cx,cy,rx,ry,h in ((-687,-222,154,247,48),(-680,31,148,215,39),(-707,250,142,207,46),
                              (688,89,145,295,43),(567,-200,138,210,37),(428,-556,217,134,46)):
            relief+=h*exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)
        return -23+bump+relief
    for j in range(rows):
        for i in range(columns):
            x,y=-extent_x+i*step,-extent_y+j*step
            a,b,c,d=((u,v,height(u,v)) for u,v in ((x,y),(x+step,y),(x+step,y+step),(x,y+step)))
            g.face((a,b,c),"forestfloor")
            g.face((a,c,d),"forestfloor")
    banks=((-387,-178,30,24),(-314,154,25,19),(325,105,39,21),(348,-192,35,23)) if field else (
        (-677,-214,114,80),(-603,-131,52,32),(-603,243,88,68),(-692,283,63,47),
        (660,161,64,57),(595,186,46,29),(581,-273,52,39),(426,-490,111,79),
        (416,359,43,31),(-298,467,86,43),(-510,397,46,23))
    for i,(x,y,rx,ry) in enumerate(banks):
        z=height(x,y)-ry*.25-13
        g.mound(x,y,z,rx,ry,ry*.37+9,"forestfloor","forestfloor",4400+i,23)
    if field:
        return
    g.box("earth",-1285,1290,-967,970,-150,-37)


def simple_material(key):
    motif, tint, rough, _ = SURFACES[key]
    m=kit.flat_material(f"MapKit_{key}",tint,rough,.65 if key=="brass" else 0)
    nt=m.node_tree
    if key=="forestfloor":
        bsdf=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
        tex=nt.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(OUT/"sherwood-forest/forest-albedo.png"),check_existing=True)
        nt.links.new(tex.outputs["Color"],bsdf.inputs["Base Color"])
        return m
    if not motif:
        return m
    principled=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
    for suffix,target in (("Color","Base Color"),("NormalGL","Normal")):
        f=TEX/motif/f"{motif}_2K-JPG_{suffix}.jpg"
        tex=nt.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(f),check_existing=True)
        if suffix=="Color":
            mix=nt.nodes.new("ShaderNodeMixRGB")
            mix.blend_type="MULTIPLY"; mix.inputs[0].default_value=1
            mix.inputs[2].default_value=(*tint,1)
            nt.links.new(tex.outputs["Color"],mix.inputs[1])
            nt.links.new(mix.outputs[0],principled.inputs[target])
        else:
            tex.image.colorspace_settings.name="Non-Color"
            normal=nt.nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value=.7
            nt.links.new(tex.outputs["Color"],normal.inputs["Color"])
            nt.links.new(normal.outputs[0],principled.inputs[target])
    return m


def prop_material(mesh, export):
    material=kit.flat_material("Field_"+mesh,(.55,.55,.55),.76)
    nt=material.node_tree
    bsdf=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
    for suffix,target in (("BC","Base Color"),("ORM","Roughness")):
        tex=nt.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(export/f"T_Env_{mesh}_{suffix}.png"),check_existing=True)
        if suffix=="BC":
            nt.links.new(tex.outputs["Color"],bsdf.inputs[target])
        else:
            tex.image.colorspace_settings.name="Non-Color"
            channels=nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tex.outputs["Color"],channels.inputs["Color"])
            nt.links.new(channels.outputs["Green"],bsdf.inputs["Roughness"])
            nt.links.new(channels.outputs["Blue"],bsdf.inputs["Metallic"])
            normal_tex=nt.nodes.new("ShaderNodeTexImage")
            normal_tex.image=bpy.data.images.load(str(export/f"T_Env_{mesh}_N.png"),check_existing=True)
            normal_tex.image.colorspace_settings.name="Non-Color"
            sep=nt.nodes.new("ShaderNodeSeparateColor"); rgb=nt.nodes.new("ShaderNodeCombineColor")
            inv=nt.nodes.new("ShaderNodeMath"); inv.operation="SUBTRACT"; inv.inputs[0].default_value=1
            nt.links.new(normal_tex.outputs["Color"],sep.inputs["Color"])
            nt.links.new(sep.outputs["Red"],rgb.inputs["Red"])
            nt.links.new(sep.outputs["Green"],inv.inputs[1]); nt.links.new(inv.outputs[0],rgb.inputs["Green"])
            nt.links.new(sep.outputs["Blue"],rgb.inputs["Blue"])
            nor=nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(rgb.outputs["Color"],nor.inputs["Color"])
            nt.links.new(nor.outputs[0],bsdf.inputs["Normal"])
    return material


def field_assets(key, spec):
    cache={}
    cc0_assets = CC0_FIELD[key]
    replaced = {placement[0] for placement in cc0_assets}
    for ident,run,name,at,yaw,scale in spec["field"]:
        if ident in replaced:
            continue
        if name not in cache:
            export=CANDIDATES/RUNS[run]/"export"
            old=set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(export/f"SM_Env_{name}.fbx"))
            objects=[o for o in set(bpy.data.objects)-old if o.type=="MESH"]
            if len(objects)!=1:
                raise ValueError(f"{name}: expected one mesh, found {len(objects)}")
            src=objects[0]
            mesh=src.data.copy()
            mesh.transform(src.matrix_world)
            if name == "SherwoodOakTree":
                smooth_oak(mesh)
            mesh.materials.clear()
            mesh.materials.append(prop_material(name,export))
            for polygon in mesh.polygons:
                polygon.material_index=0
            cache[name]=mesh
            bpy.data.objects.remove(src,do_unlink=True)
        o=bpy.data.objects.new(ident,cache[name])
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world=(Matrix.Translation(blend_pos(at)) @ Matrix.Rotation(radians(-90-yaw),4,"Z")
                        @ Matrix.Scale(scale,4))
    for ident, variant, at, yaw, scale in cc0_assets:
        if variant not in cache:
            name = library_asset_name(variant)
            with bpy.data.libraries.load(str(LIBRARY_EXPORT / f"{name}.blend")) as (_, target):
                target.meshes = [name]
            cache[variant], = target.meshes
        obj = bpy.data.objects.new(ident, cache[variant])
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world = (Matrix.Translation(blend_pos(at)) @ Matrix.Rotation(radians(-90-yaw), 4, "Z")
                            @ Matrix.Scale(scale, 4))


def light(name, kind, at, energy, color, target=None, size=3):
    data=bpy.data.lights.new(name,kind)
    data.energy, data.color=energy,color
    if kind=="AREA":
        data.shape="DISK"; data.size=size
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=blend_pos(at)
    if target:
        obj.rotation_euler=(blend_pos(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def render_field(key, spec, out, manor):
    field_assets(key, spec)
    sc=bpy.context.scene
    sc.render.engine="CYCLES"
    sc.cycles.samples=44
    sc.cycles.use_denoising=True
    try:
        prefs=bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type="OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use=device.type=="OPTIX"
        if any(device.use for device in prefs.devices):
            sc.cycles.device="GPU"
    except (KeyError,TypeError,RuntimeError):
        pass
    sc.world=bpy.data.worlds.new("MapKitSky")
    sc.world.use_nodes=True
    ambient=sc.world.node_tree.nodes.get("Background")
    ambient.inputs[0].default_value=(*srgb("B1C5E4"),1)
    ambient.inputs[1].default_value=.46 if manor else .48
    light("Key","AREA",(-300,-310,580),1750 if manor else 1930,srgb("D4DFFF" if manor else "ECF0DB"),(45,35,0),3.5)
    if manor:
        light("Library","AREA",(34,-178,245),1170,srgb("FFD198"),(54,-115,0),3)
        light("Dining","AREA",(330,-159,230),960,srgb("FFD8AC"),(310,-119,0),3.25)
        light("Stair landing","AREA",(79,-25,225),385,srgb("E9C8A9"),(88,45,0),2.5)
        light("Garden","AREA",(-428,201,240),690,srgb("91B9EF"),(-257,132,0),4)
    else:
        light("Canopy","AREA",(288,-181,490),1230,srgb("F8EAC8"),(84,-72,0),3)
        light("Clearing","AREA",(-238,201,308),610,srgb("D0DBA9"),(-100,135,0),2.8)
    cam=bpy.data.cameras.new("MapOrtho")
    cam.type="ORTHO"
    cam.ortho_scale=FIELD_W*BASIS/100
    camera=bpy.data.objects.new("MapOrtho",cam)
    sc.collection.objects.link(camera)
    rotation = Matrix.Rotation(-pi/2, 3, "Z") @ Matrix.Rotation(radians(12 if manor else 7), 3, "X")
    camera.location = rotation @ blend_pos((0, 0, 1400))
    camera.rotation_euler = rotation.to_euler()
    sc.camera=camera
    sc.render.resolution_x=FIELD_W*2
    sc.render.resolution_y=FIELD_H*2
    sc.render.resolution_percentage=100
    sc.view_settings.exposure=-1.6 if manor else -1.2
    sc.view_settings.view_transform="AgX"
    sc.view_settings.look="AgX - Medium High Contrast"
    sc.render.image_settings.file_format="PNG"
    sc.render.image_settings.color_mode="RGB"
    sc.render.filepath=str(out/"scene-field.png")
    bpy.ops.render.render(write_still=True)


def run():
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    selected = [key for key in args if key not in {"--field-only", "--live-field-only"}]
    if "--live-field-only" in args:
        for key in selected or LIVE_FIELD_BUILDERS:
            if key not in LIVE_FIELD_BUILDERS:
                raise ValueError(f"{key}: no live field has been authored")
            export_live_field(key)
        return
    field_only="--field-only" in args
    for key in selected or MAPS:
        spec=MAPS[key]
        manor=key=="baskerville-manor"
        shape=manor_scene if manor else forest_scene
        out=OUT/key
        out.mkdir(parents=True,exist_ok=True)
        if not field_only:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            g=Geometry(scene_name(spec),SCENE_ANCHOR)
            shape(g,False)
            materials=[kit.flat_material(f"MapKit_{key}") for key in SURFACES]
            kit.export(g.mesh.to_object(materials),out/f"{scene_name(spec)}.fbx")
            bpy.ops.wm.read_factory_settings(use_empty=True)
            run_key, source, variant = REFINED_PROPS[key]
            export_variant(kit,source,variant,CANDIDATES/RUNS[run_key]/"export",out,manor)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        g=Geometry(spec["name"]+"Field",(0,0,0))
        shape(g,True)
        g.mesh.to_object([simple_material(key) for key in SURFACES])
        render_field(key,spec,out,manor)


if __name__=="__main__":
    run()
