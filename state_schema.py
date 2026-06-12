"""
State Schema — rarely changes. If you add a new field to config.yaml, add it here too.
"""

from typing import TypedDict


class AgentQState(TypedDict):
    task: str
    requirements: str
    iac_code: str
    security_findings: str
    approved: bool
    deployment_status: str
    cost_estimate: str
    final_report: str
    debug_attempts: int
