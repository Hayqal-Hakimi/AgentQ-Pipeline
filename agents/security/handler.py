"""
security_agent/handler.py — Real tool execution.
Runs AFTER LLM generates the security report.
Executes: checkov + trivy on the IaC code.
Returns: security_findings with REAL scan results + approved status.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tool_executor import save_iac_to_temp, run_checkov, run_trivy, cleanup_temp


def execute(state: dict, llm_output: str) -> dict:
    """
    Called after LLM generates initial security report.
    Runs real security tools and merges findings.
    """
    iac_code = state.get("iac_code", "")
    if not iac_code or iac_code.strip() == "":
        return {
            "security_findings": "No IaC code to scan.",
            "approved": False
        }

    temp_dir = None
    findings_report = []

    try:
        # 1. Save IaC to temp directory
        temp_dir = save_iac_to_temp(iac_code)
        findings_report.append(f"=== SECURITY SCAN RESULTS ===\nInfrastructure files parsed to: {temp_dir}\n")

        # 2. Run Checkov
        findings_report.append("\n--- Checkov IaC Scan ---")
        checkov_result = run_checkov(temp_dir)

        if checkov_result.get("error"):
            findings_report.append(f"Checkov: {checkov_result['error']}")
        else:
            summary = checkov_result["summary"]
            critical = summary.get("critical_high", summary.get("failed", 0))
            findings_report.append(
                f"Checkov: {summary.get('passed',0)} passed, "
                f"{summary.get('failed',0)} failed, "
                f"{critical} CRITICAL/HIGH"
            )
            if checkov_result["findings"]:
                findings_report.append("\nCRITICAL/HIGH Issues Found:")
                for f in checkov_result["findings"]:
                    findings_report.append(
                        f"  [{f['severity']}] {f['check_id']} — {f['resource']} ({f['file']})"
                    )

        # 3. Run Trivy
        findings_report.append("\n--- Trivy Config Scan ---")
        trivy_result = run_trivy(temp_dir)

        if trivy_result.get("error"):
            findings_report.append(f"Trivy: {trivy_result['error']}")
        else:
            findings_report.append(f"Trivy: {trivy_result['findings']} HIGH/CRITICAL misconfigurations")

        # 4. Determine approval
        checkov_approved = checkov_result.get("approved", True)
        trivy_approved = trivy_result.get("approved", True)
        approved = checkov_approved and trivy_approved

        findings_report.append(
            f"\n--- VERDICT ---\n"
            f"Checkov: {'PASS' if checkov_approved else 'BLOCKED'}\n"
            f"Trivy: {'PASS' if trivy_approved else 'BLOCKED'}\n"
            f"Overall: {'APPROVED' if approved else 'BLOCKED — see issues above'}"
        )

        # 5. Include LLM's analysis as supplement
        if llm_output and llm_output.strip():
            findings_report.append(f"\n\n--- LLM Additional Analysis ---\n{llm_output[:2000]}")

    finally:
        if temp_dir:
            cleanup_temp(temp_dir)

    return {
        "security_findings": "\n".join(findings_report),
        "approved": approved
    }
