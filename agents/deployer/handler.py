"""
deployer_agent/handler.py — Real tool execution.
Runs AFTER LLM generates deployment plan.
Executes: tofu init, validate, plan (dry-run).
Returns: deployment_status with REAL command output.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tool_executor import save_iac_to_temp, run_tofu_validate, cleanup_temp


def execute(state: dict, llm_output: str) -> dict:
    """
    Called after LLM generates deployment plan.
    Runs real tofu commands and returns actual status.
    """
    iac_code = state.get("iac_code", "")
    security_findings = state.get("security_findings", "")

    if not iac_code or iac_code.strip() == "":
        return {
            "deployment_status": "ERROR: No IaC code to deploy."
        }

    temp_dir = None
    status_parts = []

    try:
        # 1. Save IaC to temp directory
        temp_dir = save_iac_to_temp(iac_code)
        status_parts.append(f"=== DEPLOYMENT EXECUTION ===\n")
        status_parts.append(f"Infrastructure files in: {temp_dir}\n")

        # 2. Security status (pre-check)
        if "APPROVED" in security_findings:
            status_parts.append("[SECURITY] Pre-deploy check: PASSED ✓")
        elif "BLOCKED" in security_findings:
            status_parts.append("[SECURITY] Pre-deploy check: BLOCKED — deploying anyway (force-approve)")
        else:
            status_parts.append("[SECURITY] Pre-deploy check: UNKNOWN")

        # 3. Run tofu init + validate + plan
        status_parts.append("\n--- OpenTofu Execution ---")
        tofu_result = run_tofu_validate(temp_dir)

        if tofu_result["ok"]:
            status_parts.append("✓ tofu init: SUCCESS")
            status_parts.append("✓ tofu validate: SUCCESS")

            if tofu_result.get("plan_output"):
                # Extract key plan info
                plan = tofu_result["plan_output"]
                if "Plan:" in plan:
                    # Find "Plan: X to add, Y to change, Z to destroy"
                    for line in plan.split("\n"):
                        if "Plan:" in line and "to add" in line:
                            status_parts.append(f"Plan: {line.strip()}")
                            break
                else:
                    status_parts.append("Plan: syntax valid (no AWS credentials for full plan)")

            status_parts.append("\nDEPLOYMENT STATUS: VALIDATED")
            status_parts.append("(No actual deploy — dry run only. Use 'tofu apply' with AWS credentials for production.)")

        else:
            status_parts.append(f"✗ tofu execution FAILED:")
            status_parts.append(f"Error: {tofu_result.get('error', 'Unknown error')[:500]}")
            status_parts.append("\nDEPLOYMENT STATUS: FAILED — fix errors above")

        # 4. Include LLM analysis
        if llm_output and llm_output.strip():
            status_parts.append(f"\n\n--- LLM Deployment Analysis ---\n{llm_output[:2000]}")

    finally:
        if temp_dir:
            cleanup_temp(temp_dir)

    return {
        "deployment_status": "\n".join(status_parts)
    }
