"""
debug_agent/handler.py — Real verification after fix.
Runs AFTER LLM generates fixed IaC code.
Executes: tofu validate to verify fix compiles, not just "trust LLM".
Returns: fixed iac_code (if valid) or original (if fix broken).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tool_executor import save_iac_to_temp, run_tofu_validate, cleanup_temp


def execute(state: dict, llm_output: str) -> dict:
    """
    Called after LLM generates fixed IaC code.
    Verifies fix compiles via tofu validate.
    If fix is valid, returns it. If broken, keeps original and reports error.
    """
    original_code = state.get("iac_code", "")
    security_findings = state.get("security_findings", "")
    attempt = state.get("debug_attempts", 0) + 1

    # The LLM output IS the fixed code
    fixed_code = llm_output

    if not fixed_code or fixed_code.strip() == "":
        return {
            "iac_code": original_code,
            "debug_attempts": attempt,
            "security_findings": security_findings + "\n[DEBUG] No fix generated — keeping original code."
        }

    temp_dir = None
    result_parts = [f"=== DEBUG ATTEMPT {attempt} ===\n"]

    try:
        # 1. Save FIXED code to temp
        temp_dir = save_iac_to_temp(fixed_code)
        result_parts.append(f"Testing fixed code in: {temp_dir}")

        # 2. Verify fix compiles
        result_parts.append("\n--- Verification (tofu validate) ---")
        tofu_result = run_tofu_validate(temp_dir)

        if tofu_result["ok"]:
            result_parts.append("✓ tofu validate: SUCCESS — fix compiles correctly")
            result_parts.append(f"\nFix verified. Code will be re-checked by security agent.")
            verified_code = fixed_code
            fix_ok = True
        else:
            result_parts.append(f"✗ tofu validate: FAILED")
            result_parts.append(f"Error: {tofu_result.get('error', 'Unknown')[:500]}")
            result_parts.append(f"\nFix is BROKEN. Security agent will receive original code + error details.")
            verified_code = f"{original_code}\n\n# === DEBUG ATTEMPT {attempt} FAILED ===\n# Validation error: {tofu_result.get('error', '')[:200]}\n# Original code preserved below:\n{fixed_code}"
            fix_ok = False

    finally:
        if temp_dir:
            cleanup_temp(temp_dir)

    return {
        "iac_code": verified_code,
        "debug_attempts": attempt,
        "security_findings": security_findings + "\n" + "\n".join(result_parts)
    }
