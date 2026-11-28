#!/usr/bin/env python3
"""Re-embed authored GalaxyUserTool YAML definitions under each step's `run:` key."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WF = os.path.join(ROOT, "quantms.gxwf.yml")
TOOLS = os.path.join(ROOT, "tools")

STEPS = {
    "samplesheet_check": "samplesheet_check",
    "experimental_design": "experimental_design",
    "mzml_stats": "mzml_stats",
    "proteomics_lfq": "proteomics_lfq",
    "qpx": "qpx",
    "pmultiqc": "pmultiqc",
}


def udt_lines(tool):
    path = os.path.join(TOOLS, tool, "galaxy-user-tool.yml")
    with open(path) as fh:
        body = fh.read().rstrip("\n").splitlines()
    return ["      " + line if line.strip() else "" for line in body]


def main():
    with open(WF) as fh:
        lines = fh.read().splitlines()

    for step_id, tool in STEPS.items():
        try:
            start = lines.index("  %s:" % step_id)
        except ValueError:
            sys.exit("step not found: %s" % step_id)
        run_idx = None
        for i in range(start + 1, len(lines)):
            if re.match(r"^  [A-Za-z_0-9]+:$", lines[i]):
                break
            if lines[i] == "    run:":
                run_idx = i
                break
        if run_idx is None:
            sys.exit("no run: key for step %s" % step_id)
        end = run_idx + 1
        while end < len(lines) and (lines[end].startswith("      ") or not lines[end].strip()):
            end += 1
        new = lines[: run_idx + 1] + udt_lines(tool) + lines[end:]
        lines = new

    with open(WF, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("re-embedded: %s" % ", ".join(sorted(STEPS)))


if __name__ == "__main__":
    main()
