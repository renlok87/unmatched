import bpy, sys
for o in bpy.data.objects:
    info = [o.name, o.type, o.parent.name if o.parent else None, [c.name for c in o.users_collection]]
    if o.type == "MESH":
        me = o.data
        info += [len(me.vertices), len(me.polygons), [u.name for u in me.uv_layers], [m.name if m else None for m in me.materials],
                 [m.type for m in o.modifiers], len(o.vertex_groups), tuple(round(x, 3) for x in o.dimensions)]
    print("OBJ", info)
for c in bpy.data.collections:
    print("COL", c.name, [o.name for o in c.objects], [ch.name for ch in c.children])
for m in bpy.data.materials:
    print("MAT", m.name, m.users)
print("SCENE", bpy.context.scene.name, [c.name for c in bpy.context.scene.collection.children])
