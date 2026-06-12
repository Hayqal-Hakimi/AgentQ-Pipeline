"""
kb_loader.py — Shared knowledge base loading module.
Digunakan oleh semua agents. Read index first, then load relevant files only.
"""

import os
from pathlib import Path


def load_kb_for_task(kb_root: str, task_text: str, folders: list[str], max_per_file: int = 3000) -> str:
    """
    Load knowledge base context relevant to this task.

    Args:
        kb_root: Path to knowledge-base/ root folder
        task_text: Task description / requirements text to match keywords
        folders: List of subfolder paths (e.g., ['aws/notion-aws-master-template', 'opentofu'])
        max_per_file: Max characters per file (cap to avoid context overflow)

    Returns:
        Concatenated context string
    """
    context_parts = []
    task_lower = task_text.lower()

    for folder in folders:
        folder_path = Path(kb_root) / folder
        if not folder_path.exists():
            continue

        # Read index first
        index_file = folder_path / "index.md"
        if index_file.exists():
            with open(index_file) as f:
                context_parts.append(f"\n=== INDEX: {folder} ===\n{f.read()}")

        # Read relevant content files
        for file in sorted(folder_path.iterdir()):
            if not file.suffix == ".md" or file.name == "index.md":
                continue

            # Match: filename keywords against task keywords
            file_lower = file.name.lower()
            task_keywords = [w for w in task_lower.replace(",", " ").split() if len(w) > 2]
            is_relevant = any(kw in file_lower for kw in task_keywords)

            # Also load if no specific match (load top 5 files)
            if is_relevant or len(context_parts) <= 5:
                with open(file) as f:
                    content = f.read()
                    context_parts.append(
                        f"\n=== {file.name} ===\n{content[:max_per_file]}"
                    )

    return "\n".join(context_parts)


def kb_context_for_agent(kb_root: str, state: dict, agent_config: dict) -> str:
    """
    Convenience: load KB context for a specific agent based on its config.
    """
    folders = agent_config.get("kb_folders", [])
    if not folders:
        return ""

    task_text = state.get("requirements", "") or state.get("task", "")
    return load_kb_for_task(kb_root, task_text, folders)
