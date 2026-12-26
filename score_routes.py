"""Score external proposals on the frozen synthetic grid pilot, without writing results."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from evaluate import bitset_distance, valid_path

REFERENCE = Path(__file__).resolve().parent / "results" / "scenes.jsonl"
REFERENCE_SHA256 = "9000fc57949d8a5a326500c3cdff7191eb1130f6a57b280598ed6c96cab170eb"
PROTOCOL = "procedural-spatial-route-proposals-v1"
SPLITS = ("dev", "test", "all")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_jsonl(data, label):
    """Use a single byte snapshot for both decoding and provenance."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"{label}: expected UTF-8") from error
    result = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            raise ValueError(f"{label} line {number}: empty line")
        try:
            row = json.loads(line, object_pairs_hook=unique_object)
            if not isinstance(row, dict):
                raise ValueError("Expected a JSON object")
        except ValueError as error:
            raise ValueError(f"{label} line {number}: {error}") from error
        result.append(row)
    return result


def load_reference(data, split):
    if split not in SPLITS:
        raise ValueError(f"Unknown split: {split}")
    if sha256(data) != REFERENCE_SHA256:
        raise ValueError("Reference SHA-256 differs from the frozen scene archive")
    rows = load_jsonl(data, "reference")
    return [row for row in rows if split == "all" or row["split"] == split]


def load_predictions(data, scene_ids):
    rows = load_jsonl(data, "predictions")
    expected = set(scene_ids)
    predictions = {}
    for row in rows:
        if set(row) != {"scene_id", "route"}:
            raise ValueError("Each prediction must contain exactly scene_id and route")
        scene_id = row["scene_id"]
        if not isinstance(scene_id, str) or scene_id not in expected:
            raise ValueError(f"Unexpected scene_id for selected split: {scene_id!r}")
        if scene_id in predictions:
            raise ValueError(f"Duplicate prediction: {scene_id}")
        route = row["route"]
        if route is not None:
            if not isinstance(route, list):
                raise ValueError(f"{scene_id}: route must be null or an array")
            for p in route:
                if not isinstance(p, list) or len(p) != 2 or any(type(v) is not int for v in p):
                    raise ValueError(f"{scene_id}: expected integer [row,column] pairs")
            route = [tuple(p) for p in route]
        predictions[scene_id] = route
    missing = expected - predictions.keys()
    if missing:
        raise ValueError(f"Missing {len(missing)} prediction(s); first: {min(missing)}")
    return predictions


def classify(scene, route):
    grid = scene["grid"]
    start, goal = tuple(scene["start"]), tuple(scene["goal"])
    oracle = bitset_distance(grid, start, goal)
    valid = valid_path(grid, start, goal, route)
    length = len(route) - 1 if route else None
    reachable = oracle is not None
    if route is None:
        status = "no_route_reachable" if reachable else "no_route_disconnected"
    else:
        status = "valid_route" if valid else "invalid_route"
    return {
        "scene_id": scene["scene_id"],
        "split": scene["split"],
        "family": scene["family"],
        "variant": scene["variant"],
        "density_regime": scene["density_regime"],
        "oracle_distance": oracle,
        "reachable": reachable,
        "route_returned": route is not None,
        "valid_route": valid,
        "route_length": length,
        "optimal": valid and reachable and length == oracle,
        "detour_ratio": length / oracle if valid and oracle else None,
        "status": status,
    }


def summarize(rows):
    reachable = [r for r in rows if r["reachable"]]
    disconnected = [r for r in rows if not r["reachable"]]
    valid = [r for r in reachable if r["valid_route"]]
    ratios = [r["detour_ratio"] for r in valid if r["detour_ratio"] is not None]
    return {
        "n": len(rows),
        "reachable": len(reachable),
        "disconnected": len(disconnected),
        "valid_routes_reachable": len(valid),
        "reachable_success_rate": len(valid) / len(reachable) if reachable else None,
        "invalid_returned_routes": sum(r["status"] == "invalid_route" for r in rows),
        "no_route_on_reachable": sum(r["status"] == "no_route_reachable" for r in rows),
        "no_route_on_disconnected": sum(r["status"] == "no_route_disconnected" for r in rows),
        "optimal_routes": sum(r["optimal"] for r in valid),
        "mean_detour_ratio_conditional_success": mean(ratios) if ratios else None,
    }


def score(reference_bytes, prediction_bytes, split):
    scenes = load_reference(reference_bytes, split)
    predictions = load_predictions(prediction_bytes, [s["scene_id"] for s in scenes])
    # Report rows in reference order, regardless of submission ordering.
    rows = [classify(scene, predictions[scene["scene_id"]]) for scene in scenes]
    groups = {"selected": summarize(rows)}
    if split == "all":
        groups.update({s: summarize([r for r in rows if r["split"] == s])
                       for s in ("dev", "test")})
    return {
        "protocol": PROTOCOL,
        "reference_sha256": sha256(reference_bytes),
        "predictions_sha256": sha256(prediction_bytes),
        "split": split,
        "groups": groups,
        "records": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path, help="UTF-8 JSONL, exact coverage of selected split")
    parser.add_argument("--split", choices=SPLITS, required=True)
    args = parser.parse_args(argv)
    try:
        result = score(REFERENCE.read_bytes(), args.predictions.read_bytes(), args.split)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot score predictions: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
