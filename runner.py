"""
AgentQ Runner — Generic Config-Driven Graph Builder
====================================================
Baca config.yaml + agents/*/config.yaml + agents/*/prompt.md
Build LangGraph StateGraph dynamically.
Tambah agent/ubah flow/ubah model = edit YAML SAHAJA.
"""

import sys
import os
import re
import yaml
from pathlib import Path
from datetime import datetime
from typing import Any

# Add self to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
import kb_loader

load_dotenv()

# ─────────────────────────────────────
# 1. Load config
# ─────────────────────────────────────

def load_main_config(config_path: str = "config.yaml") -> dict:
    """Load main config.yaml"""
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_agent_config(agent_name: str) -> dict:
    """Load per-agent config.yaml from agents/<name>/config.yaml"""
    cfg_path = Path("agents") / agent_name / "config.yaml"
    if cfg_path.exists():
        with open(cfg_path) as f:
            return yaml.safe_load(f)
    return {}


from state_schema import AgentQState  # Static TypedDict — rarely changes


# ─────────────────────────────────────
# 3. Build Agent Nodes dynamically
# ─────────────────────────────────────

def build_agent_node(agent_name: str, config: dict, main_config: dict):
    """
    Return a callable node function for this agent.
    Agent loads its own prompt.md + KB based on config.
    """
    agent_cfg = load_agent_config(agent_name)
    model_name = agent_cfg.get("model") or main_config.get("default_model", "deepseek/deepseek-v4-flash")

    # Prompt file
    prompt_path = Path("agents") / agent_name / "prompt.md"
    if not prompt_path.exists():
        prompt_path = Path("agents") / agent_name / "system_prompt.md"

    def node_fn(state: dict) -> dict:
        # Read prompt
        with open(prompt_path) as f:
            system_prompt = f.read()

        # Load KB context
        kb_context = kb_loader.kb_context_for_agent(
            main_config.get("kb_root", ""),
            state,
            agent_cfg
        )

        # Build user prompt
        prompt_parts = [f"Task: {state.get('task', 'No task provided')}"]

        if kb_context:
            prompt_parts.append(f"\n--- Knowledge Base ---\n{kb_context}")

        # Include relevant state fields
        if agent_name == "requirement":
            # Check if task references a requirements.txt → auto-convert
            req_match = re.search(r"(requirements\.txt|spec/requirements)", state.get("task", ""))
            if req_match:
                # Try to load requirements.txt from task context or project dir
                task = state.get("task", "")
                # Extract project name
                proj_match = re.search(r"project[s]?/([a-zA-Z0-9_-]+)", task)
                if proj_match:
                    proj_name = proj_match.group(1)
                    req_path = Path("projects") / proj_name / "requirements.txt"
                    if req_path.exists():
                        from spec_generator import parse_requirements
                        spec, missing = parse_requirements(req_path.read_text())
                        if not missing:
                            import yaml
                            spec_yaml = yaml.dump(spec, default_flow_style=False, allow_unicode=True)
                            prompt_parts.append(
                                f"\nRequirements file found. Spec generated:\n{spec_yaml}"
                            )
                        else:
                            prompt_parts.append(
                                f"\nRequirements incomplete. Missing: {', '.join(missing)}"
                            )

            # Load spec template for format reference
            spec_template_path = Path("spec-template.yaml")
            spec_template = ""
            if spec_template_path.exists():
                spec_template = spec_template_path.read_text()
            prompt_parts.append(
                f"\nSpec template yang perlu diisi:\n{spec_template}"
            )
        elif agent_name == "iac":
            prompt_parts.extend([
                f"\nRequirements:\n{state.get('requirements', 'N/A')}",
                f"\nPENTING — Output MESTI dalam format ini SAHAJA. Tiada explanation, tiada markdown, tiada teks lain. HANYA kod Terraform dalam blok:",
                f"\n===FILE: provider.tf===\n[terraform code]\n===END===",
                f"\n===FILE: variables.tf===\n[terraform code]\n===END===",
                f"\n===FILE: vpc.tf===\n[terraform code]\n===END===",
                f"\n===FILE: ec2.tf===\n[terraform code]\n===END===",
                f"\n===FILE: security_groups.tf===\n[terraform code]\n===END===",
                f"\n===FILE: iam.tf===\n[terraform code]\n===END===",
                f"\n===FILE: outputs.tf===\n[terraform code]\n===END===",
                f"\nGuna template dari knowledge base. Tulis kod Terraform yang betul SAHAJA dalam setiap blok."
            ])
        elif agent_name == "security":
            prompt_parts.append(f"\nIaC code to review:\n{state.get('iac_code', 'N/A')}")
        elif agent_name == "debug":
            prompt_parts.append(f"\nIaC code to fix:\n{state.get('iac_code', 'N/A')}")
            prompt_parts.append(f"\nSecurity findings:\n{state.get('security_findings', 'N/A')}")
        elif agent_name == "deployer":
            prompt_parts.append(f"\nIaC code:\n{state.get('iac_code', 'N/A')}")
            prompt_parts.append(f"\nSecurity findings:\n{state.get('security_findings', 'N/A')}")
        elif agent_name == "cost_estimator":
            prompt_parts.append(f"\nIaC code:\n{state.get('iac_code', 'N/A')}")
        elif agent_name == "reporting":
            prompt_parts.extend([
                f"\nRequirements: {state.get('requirements', 'N/A')}",
                f"\nIaC Code: {state.get('iac_code', 'N/A')}",
                f"\nSecurity Findings: {state.get('security_findings', 'N/A')}",
                f"\nDeployment Status: {state.get('deployment_status', 'N/A')}",
                f"\nCost Estimate: {state.get('cost_estimate', 'N/A')}",
            ])
        elif agent_name == "self_improve":
            # Give the self-improve agent the FULL pipeline context
            prompt_parts.extend([
                f"\n=== FULL PIPELINE CONTEXT ===",
                f"\nTask: {state.get('task', 'N/A')}",
                f"\nRequirements: {state.get('requirements', 'N/A')[:500]}",
                f"\nIaC Code (truncated): {state.get('iac_code', 'N/A')[:500]}",
                f"\nSecurity Findings: {state.get('security_findings', 'N/A')[:500]}",
                f"\nDeployment Status: {state.get('deployment_status', 'N/A')[:300]}",
                f"\nCost Estimate: {state.get('cost_estimate', 'N/A')[:300]}",
                f"\nFinal Report: {state.get('final_report', 'N/A')[:500]}",
                f"\nDebug Attempts: {state.get('debug_attempts', 0)}",
            ])

        user_prompt = "\n\n".join(filter(None, prompt_parts))

        # Call LLM
        llm = ChatOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            model=model_name,
        )

        response = llm.invoke([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])

        llm_output = response.content

        # --- Check for real-tool handler ---
        handler_path = Path("agents") / agent_name / "handler.py"
        if handler_path.exists():
            # Dynamically import the handler
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                f"{agent_name}_handler", handler_path
            )
            if spec and spec.loader:
                handler = importlib.util.module_from_spec(spec)
                sys.modules[f"{agent_name}_handler"] = handler
                spec.loader.exec_module(handler)

                if hasattr(handler, "execute"):
                    result = handler.execute(state, llm_output)
                    # Preserve also_returns fields if handler didn't set them
                    for field in agent_cfg.get("also_returns", []):
                        if field == "debug_attempts" and field not in result:
                            result["debug_attempts"] = state.get("debug_attempts", 0) + 1
                    return result

        # Fallback: LLM-only mode (no handler, or handler failed)
        output_field = agent_cfg.get("output_field", f"{agent_name}_output")
        result = {output_field: llm_output}

        # Additional fields (e.g., security returns approved)
        for field in agent_cfg.get("also_returns", []):
            if field == "approved" and agent_name == "security":
                result["approved"] = "BLOCKED" not in response.content.upper()
            elif field == "debug_attempts":
                result["debug_attempts"] = state.get("debug_attempts", 0) + 1

        return result

    return node_fn


# ─────────────────────────────────────
# 4. Decision functions
# ─────────────────────────────────────

def make_decision_function(config: dict):
    """Build decision routing function from config.yaml"""
    max_debug = config.get("debug_settings", {}).get("max_attempts", 2)

    def route_after_security(state):
        attempts = state.get("debug_attempts", 0)
        if state.get("approved"):
            return "approved"
        elif attempts >= max_debug:
            return "force_approve"
        else:
            return "blocked"

    return route_after_security


def make_task_classifier(config: dict):
    """Detect task type to suggest agents (after requirement)"""
    def classify_task(state):
        requirement = state.get("requirements", "")
        if "error" in requirement.lower() or "fail" in requirement.lower():
            return "debug"
        return "iac"
    return classify_task


# ─────────────────────────────────────
# 5. Build Graph from Config
# ─────────────────────────────────────

def build_graph(config_path: str = "config.yaml"):
    """Main: Build and compile StateGraph from config files"""
    config = load_main_config(config_path)

    workflow = StateGraph(AgentQState)

    # Add all agents as nodes (from config registry + auto-discover from folders)
    agent_names = list(config.get("agents", {}).keys())
    
    # Auto-discover: scan agents/ folder for any agent not yet in config
    agents_dir = Path("agents")
    if agents_dir.exists():
        for folder in agents_dir.iterdir():
            if folder.is_dir() and (folder / "config.yaml").exists():
                name = folder.name
                if name not in agent_names:
                    agent_names.append(name)
                    print(f"[Auto-discover] Found new agent: {name}")
    
    agent_names = sorted(agent_names, key=lambda n: config.get("agents", {}).get(n, {}).get("order", 99))
    for agent_name in agent_names:
        node_fn = build_agent_node(agent_name, config, config)
        workflow.add_node(agent_name, node_fn)

    # Set entry point
    workflow.set_entry_point("requirement")

    # Build edges from flow config
    flow = config.get("flow", [])
    prev_node = None

    for item in flow:
        if isinstance(item, str):
            node_name = item
            if prev_node:
                workflow.add_edge(prev_node, node_name)
            prev_node = node_name

        elif isinstance(item, dict) and "decision" in item:
            dec = item["decision"]
            route_fn = make_decision_function(config)

            workflow.add_conditional_edges(
                prev_node,
                route_fn,
                {
                    "approved": dec["pass"][0],          # deployer
                    "blocked": dec["fail"][0],           # debug
                    "force_approve": dec["pass"][0],
                }
            )
            prev_node = None  # handled by conditional

    # Add fallback edges for remaining agents
    if prev_node:
        # Find next agent (if any)
        pass

    # Special edges: debug → security (loop), deployer → cost_estimator
    if "debug" in agent_names and "security" in agent_names:
        workflow.add_edge("debug", "security")

    builder_order = []
    for item in flow:
        if isinstance(item, str):
            builder_order.append(item)
        elif isinstance(item, dict) and "decision" in item:
            # Only add PASS branch nodes to sequential order
            for node in item["decision"]["pass"]:
                if isinstance(node, str) and node != "end":
                    builder_order.append(node)
            # FAIL branch nodes are handled by conditional edge → do NOT add here

    # Add remaining edges between consecutive nodes
    for i in range(len(builder_order) - 1):
        if builder_order[i + 1] != "security":  # skip - security handled by conditional
            try:
                workflow.add_edge(builder_order[i], builder_order[i + 1])
            except:
                pass  # edge may already exist

    # Reporting → END
    if "reporting" in agent_names:
        workflow.add_edge("reporting", "self_improve" if "self_improve" in agent_names else END)
    if "self_improve" in agent_names:
        workflow.add_edge("self_improve", END)

    return workflow.compile(), config


# ─────────────────────────────────────
# 6. Helper: extract client name
# ─────────────────────────────────────

def extract_client_name(task: str) -> str:
    patterns = [
        r"untuk client\s+(\w+)",
        r"untuk\s+(\w+)",
        r"client\s+(\w+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, task, re.IGNORECASE)
        if match:
            return match.group(1).lower()
    return "unknown-client"


def save_project_files(state: dict, client_name: str = "unknown"):
    """Auto-save output files"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    project_dir = Path.home() / "Documents" / "projects" / f"client-{client_name}" / "infrastructure"
    project_dir.mkdir(parents=True, exist_ok=True)

    # Parse Terraform files
    if state.get("iac_code"):
        pattern = r'===FILE: (.+?)===\n(.*?)===END==='
        matches = re.findall(pattern, state["iac_code"], re.DOTALL)
        if matches:
            for filename, content in matches:
                (project_dir / filename.strip()).write_text(content.strip())
                print(f"[Save] {filename.strip()} -> {project_dir}")
        else:
            (project_dir / "main.tf").write_text(state["iac_code"])

    # Save reports
    for field, filename in [
        ("security_findings", "security_report.md"),
        ("cost_estimate", "cost_estimate.md"),
        ("final_report", f"client_report_{timestamp}.md"),
    ]:
        if state.get(field):
            (project_dir / filename).write_text(f"# {filename}\n\n{state[field]}")
            print(f"[Save] {filename} -> {project_dir}")

    print(f"\n[Save] All files: {project_dir}")


# ─────────────────────────────────────
# 7. Main entry point
# ─────────────────────────────────────

if __name__ == "__main__":
    print("=== AgentQ (Config-Driven) ===\n")

    app, config = build_graph()

    task = input("Task untuk client: ")
    client_name = extract_client_name(task)
    print(f"[AgentQ] Client: {client_name}")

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

    print("\n[AgentQ] Memula workflow...\n")

    final_state = {}
    for step in app.stream(initial_state):
        node_name = list(step.keys())[0]
        node_output = step[node_name]
        if node_output:
            final_state.update(node_output)
        fields = ", ".join(node_output.keys()) if node_output else "(no output)"
        print(f"  [{node_name.upper()}] -> {fields}")

    # Save results
    save_project_files(final_state, client_name)

    print("\n=== SELESAI ===")
