"""
Quick end-to-end test — bypass input(), run full AgentQ pipeline.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from runner import build_graph, save_project_files, extract_client_name

app, config = build_graph()

task = "Deploy EC2 instance untuk client testabc dengan Node.js backend, security group port 5000, region ap-southeast-1"
client_name = extract_client_name(task)

print(f"=== AgentQ End-to-End Test ===")
print(f"Task: {task}")
print(f"Client: {client_name}")
print(f"Agents: {[n for n in app.nodes if not n.startswith('__')]}\n")

initial_state = {
    "task": task,
    "requirements": "",
    "iac_code": "",
    "security_findings": "",
    "approved": False,
    "deployment_status": "",
    "cost_estimate": "",
    "final_report": "",
    "debug_attempts": 0,
}

print("Running pipeline...\n")

# Pre-check: verify tool detection
from tool_executor import run
for tool, name in [("checkov", "Checkov"), ("trivy", "Trivy"), ("tofu", "Tofu")]:
    r = run(f"which {tool} 2>/dev/null && echo OK", timeout=5)
    found = r["stdout"].strip().endswith("OK")
    print(f"  {name}: {'FOUND' if found else 'NOT FOUND'}")

print()
print("-" * 50)

final_state = {}
for step in app.stream(initial_state):
    node_name = list(step.keys())[0]
    node_output = step[node_name]
    if node_output:
        final_state.update(node_output)
    fields = ", ".join(node_output.keys()) if node_output else "(no output)"
    print(f"\n[{'='*8} {node_name.upper()} {'='*8}]")
    print(f"Output fields: {fields}")
    # Show first 300 chars of main output
    for k, v in node_output.items():
        if isinstance(v, str) and len(v) > 50:
            print(f"  {k}: {v[:300]}...")
        else:
            print(f"  {k}: {v}")

print("\n" + "-" * 50)
print(f"\n=== PIPELINE RESULT ===")
print(f"Approved: {final_state.get('approved', 'N/A')}")
print(f"Debug attempts: {final_state.get('debug_attempts', 0)}")
print(f"Files generated: {'iac_code' in final_state}")

# Save
save_project_files(final_state, client_name)
