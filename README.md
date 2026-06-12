# AgentQ — Multi-Agent Deployment Pipeline

**Status:** Production ✅ | **Agents:** 7 specialists | **Driven by:** YAML config

AI-powered infrastructure deployment pipeline. Config-driven, self-improving. 7 specialist agents working together: requirement → IaC → security → deployer → cost → reporting → self_improve.

## Architecture

```
requirements.txt (10 lines of plain English)
    ↓
requirement agent    → spec.yaml
    ↓
iac agent            → Terraform files (provider.tf, s3.tf, ...)
    ↓
security agent       → Checkov + Trivy scan
    ├── PASS ✅       → deployer → cost_estimator → reporting
    └── FAIL ❌       → debug agent → loop back (max 2 attempts)
    ↓
reporting agent      → client_report.md
    ↓
self_improve agent   → auto-save new patterns to Nexus KB
```

## Agents

| # | Agent | Role | Tools |
|---|-------|------|-------|
| 1 | `requirement` | Convert plain requirements → structured spec | LLM |
| 2 | `iac` | Generate infrastructure code | LLM |
| 3 | `security` | Audit IaC + runtime security | Checkov, Trivy |
| 4 | `deployer` | Validate & deploy | OpenTofu |
| 5 | `cost_estimator` | Estimate monthly AWS cost | LLM |
| 6 | `reporting` | Compile client-facing report | LLM |
| 7 | `debug` | Fix security failures | LLM |
| 8 | `self_improve` | Save new knowledge | File I/O |

## Quick Start

```bash
# Set up
python3 -m venv venv
source venv/bin/activate
pip install langgraph langchain-openai pyyaml python-dotenv checkov

# Configure
cp .env.example .env  # Add your OPENROUTER_API_KEY

# Run
python3 run.py "Deploy EC2 + RDS untuk client test"
```

## Config-Driven

Everything controlled via `config.yaml`. Change model, flow, agents — zero Python edits:

```yaml
flow:
  - requirement
  - iac
  - security
  - decision:
      field: approved
      pass: [deployer, cost_estimator, reporting, self_improve, end]
      fail: [debug, goto: security]
```

## Add New Agent

1. Create folder: `agents/my_agent/`
2. Add `prompt.md` + `config.yaml`
3. Done. Agent auto-discovered by runner.

## File Structure

```
├── config.yaml             # Single source of truth
├── runner.py               # LangGraph graph builder
├── state_schema.py         # Agent state definition
├── kb_loader.py            # Knowledge base loader
├── tool_executor.py        # Real tool execution (Checkov, Trivy, Tofu)
├── spec_generator.py       # requirements.txt → spec.yaml
├── run.py                  # CLI entry point
├── agents/
│   ├── requirement/        # prompt.md + config.yaml
│   ├── iac/
│   ├── security/           # + handler.py (Checkov + Trivy)
│   ├── deployer/           # + handler.py (Tofu validate)
│   ├── cost_estimator/
│   ├── reporting/
│   ├── debug/              # + handler.py (fix + verify)
│   └── self_improve/       # + handler.py (save KB)
├── spec-template.yaml
├── requirements-template.txt
├── test_e2e.py
└── WORKFLOW.md
```

## Example Output

Client: `warung-kita` (restaurant ordering platform)
Requirements: 10 lines → 13 Terraform files + security report + cost estimate + client report

## Related

- **Nexus:** Knowledge center with 53+ patterns
- **MCP Portfolio:** Deployed using AgentQ — https://d141pc5b2k1ejd.cloudfront.net

## Author

**Hayqal** — Cloud & DevOps Architect | AWS/GCP | Agentic OS | Automation
