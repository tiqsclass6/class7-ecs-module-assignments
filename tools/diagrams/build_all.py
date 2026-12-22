"""Regenerate every animated SVG diagram in this repo.

Run from anywhere: python3 tools/diagrams/build_all.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import specs_a, specs_b, specs_c, specs_root
REPO = os.path.dirname(os.path.dirname(HERE)).replace("\\", "/")
G = lambda g: REPO + "/project04_gate_%s/diagrams/" % g
JOBS = [
 (specs_a.a1_components, [(G("a1"), "a1-component-diagram.svg"), (G("a2"), "a1-component-diagram.svg"), (G("a3"), "a1-component-diagram.svg"), (G("a4"), "a1-component-diagram.svg")]),
 (specs_a.a1_sequence,   [(G("a1"), "a1-request-sequence.svg"), (G("a2"), "a1-request-sequence.svg"), (G("a3"), "a1-request-sequence.svg"), (G("a4"), "a1-request-sequence.svg")]),
 (specs_b.a4_traffic,    [(G("a4"), "a4-traffic-trust-boundaries.svg")]),
 (specs_b.b2_trust,      [(G("b2"), "b2-trust-boundary-view.svg")]),
 (specs_c.c1_deploy,     [(G("c1"), "c1-deployment-communication.svg")]),
 (specs_c.c1_state,      [(G("c1"), "c1-incident-state-machine.svg")]),
 (specs_c.c1_trust,      [(G("c1"), "c1-trust-boundaries.svg")]),
 (specs_c.d1_pipeline,   [(G("d1"), "d1-evidence-pipeline.svg")]),
 (specs_b.d3_design,     [(G("d3"), "d3-adversarial-investigation.svg")]),
 (specs_b.d3_failure,    [(G("d3"), "d3-failure-behavior-workflow.svg")]),
 (specs_b.d4_claims,     [(G("d4"), "d4-claims-boundary.svg")]),
 (specs_root.root_network,  [(REPO + "/diagrams/", "network-diagram.svg")]),
 (specs_root.root_workflow, [(REPO + "/diagrams/", "workflow-chart.svg")]),
]
n = 0
for fn, dests in JOBS:
    svg = fn().render()
    for folder, name in dests:
        os.makedirs(folder, exist_ok=True)
        with open(folder + name, "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        n += 1
print("wrote", n, "files")
