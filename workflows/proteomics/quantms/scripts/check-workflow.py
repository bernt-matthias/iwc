#!/usr/bin/env python3
"""Static checks for the quantms Galaxy workflow.

Galaxy warnings users hit on import ("No value found for '<param>'. Using
default: ...") come from `visit_input_values`, which reports every wrapper
input that is *absent* from the step's tool_state. This script reproduces that
check offline, plus three other classes of problem that are invisible to
`gxwf validate`:

  1. tool_state completeness  -- keys missing from a tool step's tool_state
                                 (=> "No value found" import warnings)
  2. unknown tool_state keys  -- keys the wrapper does not declare
  3. unconnected inputs       -- workflow inputs no step consumes
  4. canvas layout            -- steps outside every frame, frames whose
                                 `contains_steps` disagree with the geometry,
                                 overlapping step positions, dangling `in:`
                                 targets

It also reports (informational, not a failure) every select parameter whose
value differs from the wrapper's own default. Every such line should be a
deliberate, source-derived override: a typo or an auto-filled wrong option
changes tool behaviour silently -- auto-completing the state of the Comet step
once set `adv_opts.second_enzyme` to the first option (Asp-N), which added a
second digest enzyme and made ProteomicsLFQ's peptide-to-protein mapping fail.

Run it after `gxwf validate`, which downloads and caches the tool schemas this
script reads:

    npx --yes --package @galaxy-tool-util/cli@1.15.0 \
        gxwf validate quantms.gxwf.yml --cache-dir /tmp/gxwf-cache
    uvx --from pyyaml python scripts/check-workflow.py quantms.gxwf.yml \
        --cache-dir /tmp/gxwf-cache

Exit status is 0 when no problems are found.
"""
import argparse
import glob
import json
import os
import sys

import yaml

NESTED = ("section", "conditional")


def load_schemas(cache_dir):
    schemas = {}
    for path in glob.glob(os.path.join(cache_dir, "*.json")):
        if path.endswith("index.json"):
            continue
        with open(path) as fh:
            data = json.load(fh)
        schemas.setdefault(data["id"], data)
    return schemas


def walk_schema(params, state, path, connected, missing, unknown, out, deviations):
    """Mirror galaxy.tools.parameters.visit_input_values key lookups."""
    for param in params:
        name = param["name"]
        here = f"{path}{name}"
        if here in connected:
            continue
        kind = param.get("type")
        if not isinstance(state, dict) or name not in state:
            missing.append((here, param.get("label") or name, kind))
            continue
        value = state[name]
        extra = set()
        if kind == "section":
            walk_schema(param.get("parameters", []), value, f"{here}|", connected, missing, unknown, out, deviations)
        elif kind == "conditional":
            test = param["test_parameter"]["name"]
            cases = param.get("whens", [])
            if not isinstance(value, dict):
                missing.append((f"{here}|{test}", param["test_parameter"].get("label") or test, "select"))
                continue
            if test not in value:
                missing.append((f"{here}|{test}", param["test_parameter"].get("label") or test, "select"))
                continue
            chosen = value.get(test)
            case = next((c for c in cases if c.get("discriminator") == chosen), None)
            if case is None:
                out.append(f"{here}|{test}: value {chosen!r} matches no case")
                continue
            walk_schema(case.get("parameters", []), value, f"{here}|", connected, missing, unknown, out, deviations)
            extra = set(value) - {test, "__current_case__"} - {
                c["name"] for c in case.get("parameters", [])
            }
        else:
            extra = set()
            # data-table backed selects carry "options": null in the schema cache
            options = [o["value"] for o in (param.get("options") or [])]
            if kind == "select" and options and not param.get("is_dynamic"):
                picked = value if isinstance(value, list) else [value]
                for item in picked:
                    if item is not None and item not in options:
                        out.append(f"{here}: value {item!r} is not one of {options}")
                defaults = [o["value"] for o in (param.get("options") or []) if o.get("selected")]
                if param.get("multiple"):
                    deviation = sorted(value or []) != sorted(defaults)
                else:
                    deviation = value != (defaults[0] if defaults else None)
                if deviation:
                    deviations.append(
                        f"{here}: {value!r} is not the wrapper default ({defaults or 'none selected'})"
                    )
        for key in extra:
            unknown.append(f"{here}|{key}" if path or kind in NESTED else key)
    return missing


def check_tool_step(step_id, step, schemas, report):
    tool_id = step["tool_id"]
    if tool_id.startswith("__"):
        return
    tool_name = tool_id.split("/")[-2] if "/" in tool_id else tool_id
    schema = schemas.get(tool_name)
    state = step.get("tool_state") or {}
    connected = set((step.get("in") or {}).keys())
    if schema is None:
        report["notes"].append(
            f"{step_id}: no cached schema for {tool_name} (run gxwf validate with --cache-dir)"
        )
        return
    missing, unknown = [], []
    bad_values, deviations = [], []
    walk_schema(schema["inputs"], state, "", connected, missing, unknown, bad_values, deviations)
    declared = set()

    def collect(params):
        for param in params:
            declared.add(param["name"])
            if "parameters" in param:
                collect(param["parameters"])
            for case in param.get("cases", []):
                collect(case.get("parameters", []))
            if param.get("type") == "conditional":
                for case in param.get("whens", []):
                    declared.add(param["test_parameter"]["name"])
                    collect(case.get("parameters", []))

    collect(schema["inputs"])
    top_unknown = [k for k in state if k not in declared]
    if missing:
        for path, label, kind in missing:
            report["missing"].append(f"{step_id}: {path} ({label!r}, {kind})")
    for key in top_unknown:
        report["unknown"].append(f"{step_id}: {key}")
    for msg in bad_values:
        report["values"].append(f"{step_id}: {msg}")
    for msg in deviations:
        report["deviations"].append(f"{step_id}: {msg}")


def check_udt_step(step_id, step, report):
    run = step["run"]
    declared = [i["name"] for i in run.get("inputs", [])]
    state = step.get("tool_state")
    if state is None:
        state = step.get("state") or {}
    connected = set((step.get("in") or {}).keys())
    for name in declared:
        if name not in state and name not in connected:
            report["missing"].append(f"{step_id}: {name} (UDT input, no state value)")
    for key in state:
        if key not in declared:
            report["unknown"].append(f"{step_id}: {key} is not a UDT input")


def step_id(key, step):
    """gxformat2 identifies a step by its label, falling back to the mapping key."""
    return step.get("label") or key


def check_inputs(workflow, report):
    wired = set()
    ids = {step_id(key, step) for key, step in workflow["steps"].items()}
    for key, step in workflow["steps"].items():
        for target in (step.get("in") or {}).values():
            if target in workflow["inputs"]:
                wired.add(target)
            elif "/" in target:
                if target.split("/")[0] not in ids:
                    report["dangling"].append(f"{step_id(key, step)}: {target!r} sources an unknown step")
            elif target not in ids:
                report["dangling"].append(f"{step_id(key, step)}: {target!r} is not an input or step")
    for name in workflow["inputs"]:
        if name not in wired:
            report["unconnected"].append(name)


def box(step):
    pos = step.get("position") or {}
    return pos.get("left", 0), pos.get("top", 0), pos.get("left", 0) + 200, pos.get("top", 0) + 60


def check_canvas(workflow, report):
    frames = [c for c in workflow.get("comments") or [] if c.get("type") == "frame"]
    steps = {step_id(key, step): step for key, step in workflow["steps"].items()}
    inside = {}
    for frame in frames:
        fx, fy = frame["position"]
        fw, fh = frame["size"]
        members = []
        for sid, step in steps.items():
            pos = step.get("position")
            if not pos:
                report["layout"].append(f"{sid}: no position")
                continue
            x, y = pos.get("left", 0), pos.get("top", 0)
            if fx <= x <= fx + fw and fy <= y <= fy + fh:
                members.append(sid)
                inside[sid] = frame.get("title")
        declared = set(frame.get("contains_steps") or [])
        if declared:
            if declared != set(members):
                report["layout"].append(
                    f"frame {frame.get('title')!r}: contains_steps {sorted(declared)} "
                    f"!= geometric members {sorted(members)}"
                )
    for sid in steps:
        if sid not in inside and frames:
            report["layout"].append(f"{sid}: not inside any frame")
    seen = {}
    for sid, step in steps.items():
        pos = step.get("position")
        if not pos:
            continue
        key = (pos.get("left"), pos.get("top"))
        if key in seen:
            report["layout"].append(f"{sid} and {seen[key]} share position {key}")
        seen[key] = sid


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workflow")
    parser.add_argument("--cache-dir", default="/tmp/gxwf-cache")
    parser.add_argument("--json", action="store_true", help="machine readable output")
    args = parser.parse_args()

    with open(args.workflow) as fh:
        workflow = yaml.safe_load(fh)

    report = {
        k: []
        for k in ("missing", "unknown", "values", "unconnected", "dangling", "layout", "deviations", "notes")
    }
    schemas = load_schemas(args.cache_dir) if os.path.isdir(args.cache_dir) else {}

    for key, step in workflow["steps"].items():
        # gxformat2 uses the step label as the step id in every cross reference.
        sid = step_id(key, step)
        if "tool_id" in step:
            check_tool_step(sid, step, schemas, report)
        elif "run" in step:
            check_udt_step(sid, step, report)
    check_inputs(workflow, report)
    check_canvas(workflow, report)

    failures = sum(len(report[k]) for k in ("missing", "unknown", "values", "unconnected", "dangling", "layout"))
    if args.json:
        print(json.dumps({"failures": failures, **report}, indent=2))
    else:
        titles = {
            "missing": "tool_state keys missing (Galaxy will warn on import)",
            "unknown": "tool_state keys the tool does not declare",
            "values": "tool_state values the tool does not accept",
            "unconnected": "workflow inputs no step consumes",
            "dangling": "connections that point at nothing",
            "layout": "canvas layout problems",
            "deviations": "non-default select values (informational; each should be a deliberate override)",
            "notes": "notes",
        }
        for key, title in titles.items():
            print(f"== {title}: {len(report[key])}")
            for line in report[key]:
                print(f"   - {line}")
        print(f"\n{'FAIL' if failures else 'OK'}: {failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
