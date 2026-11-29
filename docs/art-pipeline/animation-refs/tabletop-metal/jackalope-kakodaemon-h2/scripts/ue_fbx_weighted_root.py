"""Keep the real weighted Root bone in frozen Jackalope UE preview FBXs."""


def read_sealed_preview(path, load):
    # A UE FBX Model with the Root tag can be either a container or a skinned
    # bone. Blender always treats it as a container. Preserve it as a bone
    # only when this frozen export has a real raw root skin cluster.
    from io_scene_fbx import import_fbx, parse_fbx

    parsed, version = parse_fbx.parse(str(path))
    objects = {obj.props[0]: obj for obj in next(e for e in parsed.elems if e.id == b"Objects").elems}
    root_id, = [uid for uid, obj in objects.items() if obj.id == b"Model"
                and obj.props[1:] == [b"root\x00\x01Model", b"Root"]]
    links = next(e for e in parsed.elems if e.id == b"Connections").elems
    cluster, = [objects[link.props[2]] for link in links if link.props[0:2] == [b"OO", root_id]
                and link.props[2] in objects and objects[link.props[2]].id == b"Deformer"
                and objects[link.props[2]].props[2] == b"Cluster"]
    indices = next(e.props[0] for e in cluster.elems if e.id == b"Indexes")
    source_weights = next(e.props[0] for e in cluster.elems if e.id == b"Weights")
    if version != 7300 or len(indices) != len(source_weights) or len(indices) != 3096:
        raise ValueError("Unexpected sealed root cluster")
    default_ctor = import_fbx.FbxImportHelperNode.__init__

    def treat_weighted_root_as_bone(node, fbx_elem, data, transforms, is_bone):
        if fbx_elem and fbx_elem.id == b"Model" and fbx_elem.props[0] == root_id:
            is_bone = True
        default_ctor(node, fbx_elem, data, transforms, is_bone)

    import_fbx.FbxImportHelperNode.__init__ = treat_weighted_root_as_bone
    try:
        mesh, rig = load(path, True)
    finally:
        import_fbx.FbxImportHelperNode.__init__ = default_ctor

    root_group = mesh.vertex_groups.get("root")
    if root_group is None or "root" not in rig.pose.bones:
        raise ValueError("Expected imported UE Root to retain its real deform weights")
    imported_weights = {
        vertex.index: item.weight for vertex in mesh.data.vertices for item in vertex.groups
        if item.group == root_group.index
    }
    if imported_weights.keys() != set(indices):
        raise ValueError("Blender vertex IDs differ from exact FBX root influence indices")
    max_quantization = max(abs(imported_weights[index] - weight)
                           for index, weight in zip(indices, source_weights, strict=True))
    if max_quantization > 1e-7:
        raise ValueError(f"Replicated Root weights differ from the sealed FBX: {max_quantization}")
    return mesh, rig, {"fbxVersion": version, "rootInfluenceCount": len(indices),
                      "maximumWeightDifference": max_quantization}
