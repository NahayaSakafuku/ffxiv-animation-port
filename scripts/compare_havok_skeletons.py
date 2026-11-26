"""Compare reference skeletons in XAT Havok tagfile XML. Never edits inputs."""

import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET


def member(element, name):
    result = next((x for x in element if x.get("name") == name), None)
    if result is None:
        raise ValueError(f"Missing XML member: {name}")
    return result


def vector(element):
    text = " ".join(element.itertext())
    encoded = re.findall(r"\bx([0-9a-fA-F]{8})\b", text)
    if encoded:
        values = [struct.unpack(">f", bytes.fromhex(x))[0] for x in encoded]
    else:
        values = [float(x) for x in re.findall(
            r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", text)]
    if len(values) != 12 or not all(math.isfinite(x) for x in values):
        raise ValueError("Expected one finite vec12 reference-pose entry")
    return {"translation": values[:3], "quaternion_xyzw": values[4:8],
            "scale": values[8:11]}


def read_skeleton(path, index):
    display_path = Path(path).name
    document = ET.parse(path).getroot()
    skeletons = [x for x in document.iter("object") if x.get("type") == "hkaSkeleton"]
    if not skeletons:
        raise ValueError(f"{display_path}: no hkaSkeleton in XAT tagfile XML; convert HKX to XML first")
    if index is None and len(skeletons) != 1:
        raise ValueError(f"{display_path}: {len(skeletons)} skeletons; select --skeleton-index")
    selected = 0 if index is None else index
    if not 0 <= selected < len(skeletons):
        raise ValueError(f"{display_path}: skeleton index out of range")
    skeleton = skeletons[selected]
    names = [(member(x, "name").text or "") for x in member(skeleton, "bones")]
    parents = [int(x) for x in (member(skeleton, "parentIndices").text or "").split()]
    poses = [vector(x) for x in member(skeleton, "referencePose")]
    if not names or len(names) != len(parents) or len(names) != len(poses):
        raise ValueError(f"{display_path}: mismatched or empty bones, parents, referencePose")
    if any(not n for n in names) or len(set(names)) != len(names):
        raise ValueError(f"{display_path}: empty or duplicate bone names")
    for i, parent in enumerate(parents):
        if parent < -1 or parent >= len(names) or parent == i:
            raise ValueError(f"{display_path}: invalid parent for {names[i]}")
        seen = {i}
        cursor = parent
        while cursor != -1:
            if cursor in seen:
                raise ValueError(f"{display_path}: cyclic parent hierarchy")
            if not 0 <= cursor < len(parents):
                raise ValueError(f"{display_path}: parent index out of range")
            seen.add(cursor)
            cursor = parents[cursor]
    for name, pose in zip(names, poses):
        norm = math.sqrt(sum(x*x for x in pose["quaternion_xyzw"]))
        if norm < 1e-10:
            raise ValueError(f"{display_path}: zero quaternion for {name}")
    return {"path": Path(path).name, "skeleton_index": selected,
            "names": names, "parents": parents, "poses": poses}


def compare(reference, candidate, allow_extra=False, tolerance=1e-5):
    a, b = reference, candidate
    lookup = {n: i for i, n in enumerate(b["names"])}
    missing = [n for n in a["names"] if n not in lookup]
    added = [n for n in b["names"] if n not in set(a["names"])]
    order_pass = (b["names"][:len(a["names"])] == a["names"]
                  and (allow_extra or len(a["names"]) == len(b["names"])))
    index_changes, hierarchy_changes, changes = [], [], []
    maxima = {"translation": 0.0, "quaternion_component": 0.0, "scale": 0.0}
    for i, name in enumerate(a["names"]):
        if name not in lookup:
            continue
        j = lookup[name]
        if i != j:
            index_changes.append({"name": name, "reference": i, "candidate": j})
        pa = a["names"][a["parents"][i]] if a["parents"][i] != -1 else None
        pb = b["names"][b["parents"][j]] if b["parents"][j] != -1 else None
        if pa != pb:
            hierarchy_changes.append({"name": name, "reference": pa, "candidate": pb})
        x, y = a["poses"][i], b["poses"][j]
        qa, qb = x["quaternion_xyzw"], y["quaternion_xyzw"]
        dot = sum(u*v for u, v in zip(qa, qb))
        qb_aligned = [-v for v in qb] if dot < 0 else qb
        errors = {
            "translation": max(abs(u-v) for u, v in zip(x["translation"], y["translation"])),
            "quaternion_component": max(abs(u-v) for u, v in zip(qa, qb_aligned)),
            "scale": max(abs(u-v) for u, v in zip(x["scale"], y["scale"]))}
        for key, error in errors.items():
            maxima[key] = max(maxima[key], error)
        if any(v > tolerance for v in errors.values()):
            norm_product = math.sqrt(sum(v*v for v in qa) * sum(v*v for v in qb))
            angle = 2*math.acos(min(1.0, abs(dot)/norm_product))
            changes.append({"name": name, "max_abs_errors": errors,
                            "rotation_error_degrees": math.degrees(angle),
                            "reference": x, "candidate": y})
    hierarchy_pass = not missing and not hierarchy_changes
    pose_pass = not missing and not changes
    return {
        "reference": a["path"], "candidate": b["path"], "allow_extra": allow_extra,
        "tolerance": tolerance, "reference_bones": len(a["names"]),
        "candidate_bones": len(b["names"]), "missing_bones": missing, "added_bones": added,
        "index_changes": index_changes, "hierarchy_changes": hierarchy_changes,
        "reference_pose_changes": changes, "max_abs_errors": maxima,
        "name_order_pass": order_pass, "hierarchy_pass": hierarchy_pass,
        "reference_pose_pass": pose_pass,
        "pass": order_pass and hierarchy_pass and pose_pass,
        "scope": "Local reference T/Q/S, names, order and parents only; not mesh, animation or game validation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("candidate")
    parser.add_argument("--skeleton-index", type=int)
    parser.add_argument("--allow-extra", action="store_true",
                        help="Allow new bones appended after the unchanged reference prefix")
    parser.add_argument("--tolerance", type=float, default=1e-5,
                        help="Absolute component tolerance in the XML's existing units (default 1e-5)")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.tolerance < 0 or not math.isfinite(args.tolerance):
        parser.error("--tolerance must be finite and non-negative")
    try:
        report = compare(read_skeleton(args.reference, args.skeleton_index),
                         read_skeleton(args.candidate, args.skeleton_index),
                         args.allow_extra, args.tolerance)
        if args.output:
            if args.output.resolve() in {Path(args.reference).resolve(), Path(args.candidate).resolve()}:
                raise ValueError("Output must not overwrite either input")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: report[k] for k in ("pass", "name_order_pass", "hierarchy_pass",
                         "reference_pose_pass", "max_abs_errors", "missing_bones", "added_bones")},
                         ensure_ascii=True, indent=2))
        return 0 if report["pass"] else 1
    except OSError as error:
        filename = Path(error.filename).name if error.filename else "input file"
        print(f"ERROR: Could not read or write {filename} ({type(error).__name__}).", file=sys.stderr)
        return 2
    except (ValueError, ET.ParseError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
