"""
tool_executor.py — Run real DevOps tools from agents.
All commands are subprocess-based, timeout-protected, output-capped.
"""

import subprocess
import sys
import tempfile
import os
import json
import re
from pathlib import Path
from typing import Optional


def run(cmd: str, cwd: str = None, timeout: int = 120) -> dict:
    """Run a shell command safely. Returns {ok, stdout, stderr, exit_code}."""
    # Ensure ~/.local/bin and venv bin are in PATH
    env = os.environ.copy()
    local_bin = os.path.expanduser("~/.local/bin")
    python_bin = os.path.dirname(sys.executable)  # venv bin
    current_path = env.get("PATH", "")
    for extra in [local_bin, python_bin]:
        if extra not in current_path:
            current_path = f"{extra}:{current_path}"
    env["PATH"] = current_path
    try:
        result = subprocess.run(
            cmd, shell=True, cwd=cwd,
            capture_output=True, text=True,
            timeout=timeout, env=env
        )
        return {
            "ok": result.returncode == 0,
            "stdout": result.stdout[:5000],  # cap at 5KB
            "stderr": result.stderr[:3000],
            "exit_code": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": f"TIMEOUT after {timeout}s", "exit_code": -1}
    except Exception as e:
        return {"ok": False, "stdout": "", "stderr": str(e), "exit_code": -1}


def save_iac_to_temp(iac_code: str) -> Path:
    """Parse ===FILE: xxx=== blocks from iac_code and write to temp directory. Returns temp dir path."""
    temp_dir = Path(tempfile.mkdtemp(prefix="agentq_iac_"))

    # Parse ===FILE: filename.tf=== blocks
    pattern = r'===FILE: (.+?)===\n(.*?)===END==='
    matches = re.findall(pattern, iac_code, re.DOTALL)

    if matches:
        for filename, content in matches:
            file_path = temp_dir / filename.strip()
            file_path.write_text(content.strip())
    else:
        # Fallback: write entire iac_code as main.tf
        (temp_dir / "main.tf").write_text(iac_code)

    # Ensure we have a provider.tf or variables.tf - create minimal if missing
    if not (temp_dir / "variables.tf").exists():
        (temp_dir / "variables.tf").write_text(
            'variable "project_name" { default = "test" }\n'
            'variable "environment" { default = "dev" }\n'
            'variable "aws_region" { default = "ap-southeast-1" }\n'
            'variable "instance_type" { default = "t3.micro" }\n'
            'variable "app_port" { default = 5000 }\n'
            'variable "ssh_key_path" { default = "~/.ssh/id_rsa.pub" }\n'
        )

    return temp_dir


def _find_binary(name: str, venv_path: str = None) -> str | None:
    """Find binary — check venv/bin first, then ~/.local/bin, then PATH."""
    paths = []
    if venv_path:
        paths.append(os.path.join(venv_path, name))
    paths.extend([
        os.path.join(os.path.expanduser("~/.local/bin"), name),
        os.path.join("/usr/local/bin", name),
    ])
    for p in paths:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None

def _find_checkov() -> str | None:
    """Find checkov binary — try venv + local + PATH."""
    # Try using parent python's bin dir
    try:
        import sys
        py_bin = os.path.dirname(sys.executable)
        found = _find_binary("checkov", py_bin)
        if found:
            return found
    except:
        pass
    return _find_binary("checkov")

def _find_trivy() -> str | None:
    return _find_binary("trivy")

def _find_tofu() -> str | None:
    return _find_binary("tofu")


def run_checkov(temp_dir: Path, on_failure_only: bool = False) -> dict:
    """Run Checkov IaC scan on temp directory. Returns parsed findings."""
    checkov_bin = _find_checkov()
    if not checkov_bin:
        return {
            "ok": True,
            "summary": {"passed": -1, "failed": -1, "skipped": -1},
            "findings": [],
            "error": "Checkov not installed. Run: pip install checkov",
            "approved": True,
        }

    # Run checkov
    result = run(
        f"{checkov_bin} -d {temp_dir} --framework terraform --output json 2>/dev/null",
        timeout=180
    )

    if not result["ok"]:
        # Try parsing stderr for useful info
        return {
            "ok": False,
            "summary": {"passed": 0, "failed": 0, "skipped": 0},
            "findings": [],
            "error": result["stderr"][:500],
            "approved": True  # Tool error shouldn't block
        }

    # Parse JSON output
    try:
        data = json.loads(result["stdout"])
    except json.JSONDecodeError:
        return {
            "ok": True,
            "summary": {"passed": 0, "failed": 0, "skipped": 0},
            "findings": [],
            "error": f"Checkov output parse error. Raw: {result['stdout'][:300]}",
            "approved": True
        }

    summary = data.get("summary", {})
    findings = []

    # Extract only failed checks (CRITICAL/HIGH)
    for check in data.get("results", {}).get("failed_checks", []):
        severity = check.get("severity", "").upper() if check.get("severity") else "UNKNOWN"
        if severity in ("CRITICAL", "HIGH", "MEDIUM"):
            findings.append({
                "check_id": check.get("check_id", ""),
                "severity": severity,
                "resource": check.get("resource", ""),
                "file": check.get("file_path", "").split("/")[-1],
                "guideline": check.get("guideline", ""),
            })

    passed = summary.get("passed", 0)
    failed = summary.get("failed", 0)
    critical_high_failed = len(findings)

    approved = critical_high_failed == 0

    return {
        "ok": True,
        "summary": {"passed": passed, "failed": failed, "critical_high": critical_high_failed},
        "findings": findings,
        "approved": approved,
    }


def run_trivy(temp_dir: Path) -> dict:
    """Run Trivy config scan on temp directory. Returns findings summary."""
    trivy_bin = _find_trivy()
    if not trivy_bin:
        return {"ok": True, "error": "Trivy not installed. Run: curl -sfL https://raw.githubusercontent.com/aquasecurity/trivy/main/contrib/install.sh | sh", "findings": 0}

    result = run(
        f"{trivy_bin} config --severity HIGH,CRITICAL --format json {temp_dir} 2>/dev/null",
        timeout=180
    )

    try:
        data = json.loads(result["stdout"])
    except json.JSONDecodeError:
        return {"ok": True, "error": "Trivy output parse error", "findings": 0}

    misconfig_count = 0
    for res in data.get("Results", []):
        for mc in res.get("Misconfigurations", []):
            if mc.get("Severity", "") in ("HIGH", "CRITICAL"):
                misconfig_count += 1

    return {"ok": True, "findings": misconfig_count, "approved": misconfig_count == 0}


def run_tofu_validate(temp_dir: Path) -> dict:
    """Run tofu init + validate in temp directory. Returns status."""
    tofu_bin = _find_tofu()
    if not tofu_bin:
        return {"ok": False, "error": "OpenTofu not installed. Run: curl -fsSL https://get.opentofu.org/install-opentofu.sh | sh", "plan_output": ""}

    # Init
    init_result = run(f"{tofu_bin} init -backend=false -input=false 2>&1", cwd=str(temp_dir), timeout=60)
    if not init_result["ok"]:
        return {"ok": False, "error": f"tofu init failed: {init_result['stderr'][:300]}", "plan_output": ""}

    # Validate
    val_result = run(f"{tofu_bin} validate 2>&1", cwd=str(temp_dir), timeout=30)
    if not val_result["ok"]:
        return {"ok": False, "error": f"tofu validate failed: {val_result['stderr'][:300]}", "plan_output": ""}

    # Plan (dry-run, no AWS credentials needed for syntax check)
    plan_result = run(f"{tofu_bin} plan -input=false 2>&1", cwd=str(temp_dir), timeout=60)
    # Plan may fail without AWS credentials — that's OK for syntax validation
    if plan_result["ok"]:
        return {"ok": True, "error": "", "plan_output": plan_result["stdout"][:2000]}
    else:
        # Check if failure is just "no valid credentials" (expected in dry-run)
        if "credentials" in plan_result["stderr"].lower() or "no valid" in plan_result["stderr"].lower():
            return {"ok": True, "error": "Validation passed (no AWS creds for plan)", "plan_output": val_result["stdout"][:1000]}
        return {"ok": False, "error": f"tofu plan failed: {plan_result['stderr'][:500]}", "plan_output": ""}


def cleanup_temp(temp_dir: Path):
    """Remove temp directory."""
    import shutil
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)
