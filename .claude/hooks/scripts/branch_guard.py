"""
Branch Guard Hook — PreToolUse
Blocks git push to main/master branches.
Blocks git checkout main/master (accidental switch).
"""
import json
import sys


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        # Cannot parse → allow (fail open for non-git commands)
        sys.exit(0)

    # Extract the command being executed
    tool_name = payload.get("toolName", "")
    tool_input = payload.get("toolInput", {})

    # Only check terminal/execute tools
    if tool_name not in ("runInTerminal", "run_in_terminal", "runCommands", "execute"):
        sys.exit(0)

    command = tool_input.get("command", "")
    if not command:
        sys.exit(0)

    # Normalize command for checking
    cmd_lower = command.lower().strip()

    # Block: git push to main/master
    protected_branches = ["main", "master", "develop"]

    if "git push" in cmd_lower:
        for branch in protected_branches:
            # Patterns: "git push origin main", "git push --force origin main"
            if branch in cmd_lower.split():
                deny(f"Blocked: cannot push directly to '{branch}'. Use a feature branch.")
                return

        # Also block if pushing current branch and current branch is protected
        # (git push without specifying branch pushes current)
        if cmd_lower.strip() in ("git push", "git push origin"):
            deny("Blocked: bare 'git push' without explicit branch name. "
                 "Please specify the branch: git push origin <branch-name>")
            return

    # Block: git push --force (anywhere — dangerous)
    if "git push" in cmd_lower and ("--force" in cmd_lower or "-f " in cmd_lower):
        deny("Blocked: force push is not allowed. Use --force-with-lease if absolutely necessary.")
        return

    # Warn: git checkout to protected branch
    if "git checkout" in cmd_lower or "git switch" in cmd_lower:
        for branch in protected_branches:
            parts = cmd_lower.split()
            if branch in parts:
                # Allow checkout -b (creating new branch from main)
                if "-b" in parts:
                    sys.exit(0)
                deny(f"Blocked: switching to '{branch}' is not allowed during bug fix workflow. "
                     f"Stay on your feature branch.")
                return

    # Allow everything else
    sys.exit(0)


def deny(reason):
    """Output a deny decision and exit."""
    decision = {
        "decision": "deny",
        "reason": reason
    }
    print(json.dumps(decision))
    sys.exit(0)


if __name__ == "__main__":
    main()
