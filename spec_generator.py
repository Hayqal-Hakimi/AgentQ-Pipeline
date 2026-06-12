"""
spec_generator.py — Read simple requirements.txt → generate spec.yaml
Used by AgentQ to auto-create specs from client-friendly format.
"""

import re
import yaml
from pathlib import Path
from typing import Optional


def parse_requirements(req_text: str) -> dict:
    """
    Parse simple requirements.txt format into spec dict.
    Format: KEYWORD: value

    Recognized keywords:
      client, project, env, ec2, app, port, disk,
      database, db-size, db-storage,
      domain, ssl, ssh-ip, budget, notes
    """
    spec = {
        "project_name": "",
        "client_name": "",
        "environment": "production",
        "region": "ap-southeast-1",
        "budget_monthly": 50,
        "compute": {
            "enabled": True,
            "instance_type": "t3.nano",
            "os": "ubuntu",
            "disk_gb": 20,
            "application": "nodejs",
            "app_version": "20",
            "ports": [80, 443, 5000],
            "ssh_enabled": True,
            "ssh_cidr": "0.0.0.0/0",
        },
        "database": {"enabled": False},
        "cdn": {"enabled": False},
        "dns": {"enabled": False},
        "storage": {"enabled": False},
        "monitoring": {"enabled": True, "cpu_alarm": True, "disk_alarm": True},
        "backup": {"enabled": False},
        "notes": "",
    }

    lines = req_text.strip().split("\n")
    missing = []

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("─"):
            continue

        # Remove inline comments (text after # that's not inside quotes)
        if "#" in line and '"' not in line:
            line = line.split("#")[0].strip()

        if ":" not in line:
            continue

        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()

        if not value:
            continue

        # ─── PARSER ───
        if key == "client":
            spec["client_name"] = value
        elif key == "project":
            spec["project_name"] = value.lower().replace(" ", "-")
        elif key == "env":
            spec["environment"] = value
        elif key == "ec2":
            spec["compute"]["instance_type"] = value
        elif key == "app":
            spec["compute"]["application"] = value
        elif key == "port":
            try:
                port = int(value)
                spec["compute"]["ports"] = [80, 443, port]
            except ValueError:
                pass
        elif key == "disk":
            try:
                spec["compute"]["disk_gb"] = int(value)
            except ValueError:
                pass
        elif key == "database":
            db_type = value.lower()
            if db_type in ("postgres", "mysql", "postgresql"):
                spec["database"] = {
                    "enabled": True,
                    "type": "rds",
                    "engine": "postgres" if "postgres" in db_type else "mysql",
                    "version": "16" if "postgres" in db_type else "8.0",
                    "instance": "db.t4g.micro",
                    "storage_gb": 20,
                    "backup_days": 7,
                    "multi_az": False,
                }
            elif db_type in ("dynamodb", "nosql"):
                spec["database"] = {
                    "enabled": True,
                    "type": "dynamodb",
                }
        elif key == "db-size":
            if spec["database"].get("enabled"):
                spec["database"]["instance"] = value
        elif key == "db-storage":
            if spec["database"].get("enabled"):
                try:
                    spec["database"]["storage_gb"] = int(value)
                except ValueError:
                    pass
        elif key == "domain":
            domain = value.lower().strip()
            if domain:
                spec["cdn"]["enabled"] = True
                spec["cdn"]["domain"] = domain
                spec["cdn"]["ssl"] = True
                spec["dns"]["enabled"] = True
                spec["dns"]["domain"] = domain
                spec["dns"]["records"] = ["@", "api", "www"]
        elif key == "ssl":
            spec["cdn"]["ssl"] = value.lower() in ("yes", "true", "ya")
        elif key == "ssh-ip":
            spec["compute"]["ssh_cidr"] = value
        elif key == "budget":
            try:
                spec["budget_monthly"] = int(value)
            except ValueError:
                pass
        elif key == "notes":
            spec["notes"] = value

    # Validate minimum
    if not spec["project_name"]:
        missing.append("project: (nama project)")
    if not spec["client_name"]:
        missing.append("client: (nama client)")

    return spec, missing


def requirements_to_spec(requirements_path: str, output_dir: str = None) -> tuple[bool, str, Optional[dict]]:
    """
    Read requirements.txt, generate spec.yaml.
    Returns: (success, message, spec_dict)
    """
    req_file = Path(requirements_path)
    if not req_file.exists():
        return False, f"File tidak dijumpai: {requirements_path}", None

    req_text = req_file.read_text()
    spec, missing = parse_requirements(req_text)

    if missing:
        msg = "Field wajib belum diisi:\n" + "\n".join(f"  - {m}" for m in missing)
        return False, msg, spec

    # Determine output path
    if output_dir:
        out_dir = Path(output_dir)
    else:
        out_dir = req_file.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    spec_path = out_dir / "spec.yaml"
    with open(spec_path, "w") as f:
        yaml.dump(spec, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    return True, f"spec.yaml dijana: {spec_path}", spec


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python spec_generator.py requirements.txt [output_dir]")
        sys.exit(1)

    req_path = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else None
    ok, msg, _ = requirements_to_spec(req_path, out_dir)
    print(msg)
    sys.exit(0 if ok else 1)
