#!/usr/bin/env python3
"""
AgentQ CLI — Run deployment pipeline from command line.
Usage: python run.py "deploy EC2 untuk client testabc dengan Node.js"
"""

import sys
import os
import argparse
from pathlib import Path

# Ensure we run from agentq/ directory
script_dir = Path(__file__).parent.resolve()
os.chdir(script_dir)

sys.path.insert(0, str(script_dir))
from runner import build_graph, save_project_files, extract_client_name


def run_pipeline(task: str) -> dict:
    """Run AgentQ pipeline and return final state + generated files."""
    app, config = build_graph()

    client_name = extract_client_name(task)
    print(f"[AgentQ] Task: {task}")
    print(f"[AgentQ] Client: {client_name}")
    print(f"[AgentQ] Agents: {[n for n in app.nodes if not n.startswith('__')]}\n")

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

    final_state = {}
    try:
        for step in app.stream(initial_state):
            node_name = list(step.keys())[0]
            node_output = step[node_name]
            if node_output:
                final_state.update(node_output)
            fields = ", ".join(node_output.keys()) if node_output else "(none)"
            status = ""
            if node_name == "security":
                status = "PASS ✓" if node_output.get("approved") else "BLOCKED ✗"
            elif node_name == "deployer":
                status = "OK" if "FAILED" not in str(node_output.get("deployment_status", "")) else "FAILED"
            print(f"  [{node_name.upper()}] {status} -> {fields}")
    except Exception as e:
        print(f"\n[AgentQ] ERROR: {e}")
        return {"error": str(e), "files": []}

    # Save files
    project_dir = save_project_files(final_state, client_name)

    # Report summary
    print(f"\n== RESULT ==")
    print(f"  Approved: {final_state.get('approved', 'N/A')}")
    print(f"  Debug:    {final_state.get('debug_attempts', 0)} attempts")
    print(f"  Files:    {project_dir}")

    return {
        "success": True,
        "approved": final_state.get("approved", False),
        "debug_attempts": final_state.get("debug_attempts", 0),
        "project_dir": str(project_dir),
        "report": final_state.get("final_report", "")[:2000],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AgentQ Deployment Pipeline")
    parser.add_argument("task", nargs="*", help="Task description (e.g. 'deploy EC2 untuk client X')")
    parser.add_argument("--client", "-c", help="Client name (auto-detected if not provided)")
    args = parser.parse_args()

    task = " ".join(args.task) if args.task else sys.stdin.read().strip()
    if not task:
        print("Usage: python run.py 'task description'")
        print("   or: echo 'task description' | python run.py")
        sys.exit(1)

    result = run_pipeline(task)
    sys.exit(0 if result.get("success") else 1)
