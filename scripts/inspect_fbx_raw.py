"""Run with Blender --background --python this.py -- --input file.fbx --output report.json.

Read binary FBX without importing a scene. Reports properties, NOT evaluated transforms.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import bpy
from io_scene_fbx import parse_fbx


def child(element, key):
    return next((x for x in element.elems if x.id == key), None)


def decoded(value):
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value


def properties(element):
    block = child(element, b"Properties70")
    if block is None:
        return {}
    result = {}
    for p in block.elems:
        if p.id == b"P" and len(p.props) >= 5:
            result[decoded(p.props[0])] = [decoded(v) for v in p.props[4:]]
    return result


def array_property(element, key):
    prop = child(element, key)
    return list(prop.props[0]) if prop is not None and prop.props else None


def inspect(path):
    root, version = parse_fbx.parse(str(path))
    settings = child(root, b"GlobalSettings")
    objects = child(root, b"Objects")
    connections = child(root, b"Connections")
    if objects is None:
        raise ValueError("FBX has no Objects section")
    by_id = {int(x.props[0]): x for x in objects.elems if x.props and isinstance(x.props[0], int)}
    models = {k: x for k, x in by_id.items() if x.id == b"Model"}
    model_names = {k: decoded(x.props[1].split(b"\x00")[0]) for k, x in models.items()}
    edges = [list(x.props) for x in connections.elems if x.id == b"C"] if connections else []
    model_parents = {int(x[1]): int(x[2]) for x in edges
                     if len(x) >= 3 and x[0] == b"OO" and int(x[1]) in models
                     and (int(x[2]) in models or int(x[2]) == 0)}

    def full_path(key):
        parts, seen = [], set()
        while key in models:
            if key in seen:
                raise ValueError("Cyclic FBX Model hierarchy")
            seen.add(key)
            parts.append(model_names[key])
            key = model_parents.get(key)
        return "/".join(reversed(parts))

    paths = {key: full_path(key) for key in models}
    transform_names = ("Lcl Translation", "Lcl Rotation", "Lcl Scaling", "PreRotation", "PostRotation",
                       "RotationOrder", "RotationActive", "InheritType", "RotationPivot", "RotationOffset",
                       "ScalingPivot", "ScalingOffset", "GeometricTranslation", "GeometricRotation",
                       "GeometricScaling")
    nodes = []
    for key, element in models.items():
        props = properties(element)
        nodes.append({"id": key, "name": model_names[key], "path": paths[key],
                      "type": decoded(element.props[2]), "parent_id": model_parents.get(key),
                      "parent_path": paths.get(model_parents.get(key)),
                      "transform_properties": {n: props[n] for n in transform_names if n in props}})
    bindings = []
    for key, element in by_id.items():
        if element.id != b"Deformer" or len(element.props) < 3 or element.props[2] != b"Cluster":
            continue
        linked = [int(e[1]) for e in edges if len(e) >= 3 and e[0] == b"OO"
                  and int(e[2]) == key and int(e[1]) in models]
        indices = array_property(element, b"Indexes") or []
        weights = array_property(element, b"Weights") or []
        bindings.append({"id": key, "linked_models": [paths[x] for x in linked],
                         "skin_parent_ids": [int(e[2]) for e in edges if len(e) >= 3
                                             and e[0] == b"OO" and int(e[1]) == key],
                         "index_count": len(indices), "weight_count": len(weights),
                         "weight_range": [min(weights), max(weights)] if weights else None,
                         "Transform_raw": array_property(element, b"Transform"),
                         "TransformLink_raw": array_property(element, b"TransformLink"),
                         "TransformAssociateModel_raw": array_property(element, b"TransformAssociateModel")})
    curve_nodes = {k for k, v in by_id.items() if v.id == b"AnimationCurveNode"}
    animations = []
    for edge in edges:
        if len(edge) >= 4 and edge[0] == b"OP" and int(edge[1]) in curve_nodes:
            node_id, target_id = int(edge[1]), int(edge[2])
            curves = []
            for link in edges:
                if len(link) < 4 or link[0] != b"OP" or int(link[2]) != node_id:
                    continue
                curve = by_id.get(int(link[1]))
                if curve is None or curve.id != b"AnimationCurve":
                    continue
                times = array_property(curve, b"KeyTime") or []
                curves.append({"axis": decoded(link[3]), "keys": len(times),
                               "time_ticks": [min(times), max(times)] if times else None})
            animations.append({"target_id": target_id, "target_path": paths.get(target_id),
                               "property": decoded(edge[3]), "curves": curves})
    meshes = []
    for key, element in by_id.items():
        if element.id == b"Geometry" and len(element.props) > 2 and element.props[2] == b"Mesh":
            verts = array_property(element, b"Vertices") or []
            bounds = [[min(verts[i::3]), max(verts[i::3])] for i in range(3)] if verts else None
            meshes.append({"id": key, "name": decoded(element.props[1].split(b"\x00")[0]),
                           "vertex_count": len(verts)//3, "raw_geometry_bounds_xyz": bounds})
    duplicates = [n for n, count in Counter(model_names.values()).items() if count > 1]
    return {"input": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "fbx_version": version, "blender_version": bpy.app.version_string,
            "global_settings": properties(settings) if settings else {},
            "model_count": len(nodes), "duplicate_model_names": duplicates,
            "object_type_counts": dict(Counter(decoded(x.id) for x in objects.elems)),
            "models": nodes, "skin_clusters": bindings, "animation_bindings": animations,
            "meshes": meshes,
            "limits": ["Raw properties only: no FBX SDK pivot/pre-post/inheritance evaluation",
                       "No scene import, unit conversion, or axis normalization was performed",
                       "Raw cluster arrays retain FBX storage order; do not assume matrix convention",
                       "Does not establish XAT bone selection/order, final SKLB values or game correctness"]}


def main():
    arguments = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(arguments)
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError("Output must not overwrite input FBX")
        report = inspect(args.input)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"output": args.output.name, "models": report["model_count"],
                          "skin_clusters": len(report["skin_clusters"]),
                          "animation_bindings": len(report["animation_bindings"])}, ensure_ascii=True))
        return 0
    except OSError as error:
        filename = Path(error.filename).name if error.filename else args.input.name
        print(f"ERROR: Could not read or write {filename} ({type(error).__name__}).", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"ERROR: Could not inspect {args.input.name} ({type(error).__name__}).", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
