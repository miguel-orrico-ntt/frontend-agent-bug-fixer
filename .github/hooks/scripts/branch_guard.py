"""
Branch Guard Hook — PreToolUse

Allowlist approach: only permits git operations on branches matching the
agent's working branch pattern: fix/bug-<id>

All other branches (main, master, develop, release/*, hotfix/*, feature/*, etc.)
are blocked. feature/* branches are read-only: the agent may never push to or
create/checkout feature branches. This protects repositories that use
non-standard default branch names such as release/2026-01.

Force push is blocked unconditionally.

ADO work-item comment tools are blocked — all investigation communication
must go through the Draft PR description, never as ticket comments.

Covers: git push, git checkout, git switch, git branch, git stash branch,
git worktree add, send_to_terminal, chained/multi-line commands, and both
Copilot-style and Claude-style payloads.

Zero subprocess calls — pure in-process logic, no execution overhead.
"""
import json
import re
import sys
import os

# Only fix/bug-* branches are permitted for push/create/switch
ALLOWED = re.compile(r'^fix/bug-.+', re.IGNORECASE)

# Branches that must never be pushed to, created, or switched to
EXPLICITLY_BLOCKED = re.compile(r'^feature/.+', re.IGNORECASE)

# Force-push detection: --force, -f as standalone flag or combined (e.g. -fu)
FORCE_PUSH_RE = re.compile(r'(--force\b|-f\b|-[a-z]*f)', re.IGNORECASE)

# Branch-create flags: -b, -B (checkout), -c, -C (switch)
BRANCH_CREATE_FLAGS = {'-b', '-B', '-c', '-C'}

# Tools that execute terminal commands
TERMINAL_TOOLS = {
    "runInTerminal", "run_in_terminal", "runCommands", "execute",
    "bash", "shell",
}

# Tool that sends input to a running terminal — same risk
SEND_TOOLS = {"send_to_terminal", "sendToTerminal"}

# MCP tools the agent must never call
BLOCKED_TOOLS = {
    "mcp_ado_wit_add_work_item_comment",
    "mcp_ado_wit_update_work_item_comment",
    "mcp_ado_wit_list_work_item_comments",  # no need to read comments either
}


# Characters that can appear in shell constructs but never in a git branch name
_SHELL_META_RE = re.compile(r'[>&|$()`\[\]{})]')


def _is_shell_meta(token):
    """Return True if token contains shell metacharacters — cannot be a git branch name."""
    return bool(_SHELL_META_RE.search(token))


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        sys.exit(0)

    # DEBUG: log every invocation to a temp file to verify hook fires
    import tempfile, datetime
    log_path = os.path.join(tempfile.gettempdir(), "branch_guard_debug.log")
    with open(log_path, "a") as f:
        f.write(f"\n--- {datetime.datetime.now().isoformat()} ---\n")
        f.write(json.dumps(payload, indent=2))
        f.write("\n")

    # Defensive parsing: handle both Copilot-style and Claude-style payloads
    tool_name = payload.get("toolName") or payload.get("tool_name", "")
    tool_input = payload.get("toolInput") or payload.get("tool_input") or {}

    # Copilot-style may send toolArgs as a JSON string — parse it
    if not tool_input:
        raw_args = payload.get("toolArgs", "")
        if raw_args and isinstance(raw_args, str):
            try:
                tool_input = json.loads(raw_args)
            except (json.JSONDecodeError, ValueError):
                tool_input = {}

    # Block forbidden MCP tools regardless of command content
    if tool_name in BLOCKED_TOOLS:
        deny(
            f"Blocked: '{tool_name}' is not permitted. "
            "All investigation communication must go through the Draft PR description — "
            "never as ADO ticket comments."
        )
        return

    # Determine if this is a terminal-command tool or a send-to-terminal tool
    if tool_name in TERMINAL_TOOLS:
        command = tool_input.get("command", "")
    elif tool_name in SEND_TOOLS:
        # send_to_terminal sends arbitrary text to a running terminal
        command = tool_input.get("command", "") or tool_input.get("text", "")
    else:
        sys.exit(0)

    if not command:
        sys.exit(0)

    # Split chained commands and check each segment independently
    segments = _split_commands(command)
    for segment in segments:
        result = _check_segment(segment)
        if result:
            deny(result)
            return

    sys.exit(0)


def _split_commands(command):
    """Split a command string on shell operators (&&, ||, ;) or newlines into segments."""
    # Split on &&, ||, ;, or newlines — covers chained and multi-line commands
    parts = re.split(r'\s*(?:&&|\|\||;|\n)\s*', command)
    return [p.strip() for p in parts if p.strip()]


def _check_segment(command):
    """Check a single command segment. Returns a deny reason or None."""
    cmd_lower = command.lower().strip()

    # Block force push unconditionally
    if "git push" in cmd_lower:
        if FORCE_PUSH_RE.search(command):
            return "Blocked: force push is not allowed. Use --force-with-lease if absolutely necessary."

    # git push — only allow to fix/bug-* targets
    if "git push" in cmd_lower:
        result = _push_branch(command)
        if result is None:
            return "Blocked: specify the branch explicitly: git push origin fix/bug-<id>"
        # _push_branch now returns __DENY__ prefixed messages for invalid refspecs
        if isinstance(result, str) and result.startswith("__DENY__"):
            return f"Blocked: {result[8:]}"
        # If we got here, result is the first valid branch — all refspecs passed
        return None

    # git branch <name> — creating a branch without checkout
    if "git branch" in cmd_lower:
        branch = _git_branch_target(command)
        if branch:
            if EXPLICITLY_BLOCKED.match(branch):
                return f"Blocked: cannot create branch '{branch}'. feature/* branches are read-only for this agent."
            if not ALLOWED.match(branch):
                return f"Blocked: cannot create branch '{branch}'. Agent branches must follow the fix/bug-<id> pattern."
        return None

    # git stash branch <name> — creates a new branch from stash
    if "git stash" in cmd_lower and "branch" in cmd_lower:
        branch = _stash_branch_target(command)
        if branch:
            if EXPLICITLY_BLOCKED.match(branch):
                return f"Blocked: cannot create branch '{branch}' via stash. feature/* branches are read-only."
            if not ALLOWED.match(branch):
                return f"Blocked: cannot create branch '{branch}' via stash. Agent branches must follow fix/bug-<id>."
        return None

    # git worktree add <path> <branch> — checks out a branch in a new worktree
    if "git worktree" in cmd_lower and "add" in cmd_lower:
        branch = _worktree_branch_target(command)
        if branch:
            branch = _normalize_branch(branch)
            if EXPLICITLY_BLOCKED.match(branch):
                return f"Blocked: cannot checkout '{branch}' via worktree. feature/* branches are read-only."
            if not ALLOWED.match(branch):
                return f"Blocked: cannot checkout '{branch}' via worktree. Only fix/bug-* branches are allowed."
        return None

    # git checkout / git switch
    if "git checkout" in cmd_lower or "git switch" in cmd_lower:
        parts = command.split()

        # Detect "git checkout -" / "git switch -" (switch to previous branch)
        # Must check BEFORE filtering flags, since "-" is the target here
        args_raw = [p for p in parts if p not in ('git', 'checkout', 'switch')]
        if args_raw == ['-'] or args_raw == ['-', '-']:
            return ("Blocked: 'git checkout -' switches to the previous branch which may not be fix/bug-*. "
                    "Specify the branch explicitly: git checkout fix/bug-<id>")

        # Detect file-restore operations: git checkout -- <file>
        if "--" in parts:
            dd_idx = parts.index("--")
            # Everything after -- is a file path, not a branch — allow
            # But check if there's a branch ref BEFORE --
            before_dd = parts[:dd_idx]
            branch = _checkout_branch_from_parts(before_dd)
            if branch and not _looks_like_flag_or_command(branch):
                branch = _normalize_branch(branch)
                return _validate_branch_switch(branch)
            return None

        # Detect detached HEAD mode: -d or --detach
        if '-d' in parts or '--detach' in parts:
            return None

        # Detect file-restore without -- (git checkout . or git checkout <filepath>)
        # The last arg looks like a path, not a branch
        args_no_flags = [p for p in parts if not p.startswith('-')]
        if len(args_no_flags) >= 3:
            candidate = args_no_flags[-1]
            if _looks_like_path(candidate):
                return None

        # Check for branch-create flags: -b, -B, -c, -C
        create_flag = _find_create_flag(parts)
        if create_flag:
            try:
                idx = parts.index(create_flag)
                new_branch = parts[idx + 1]
                new_branch = _normalize_branch(new_branch)
                if EXPLICITLY_BLOCKED.match(new_branch):
                    return (f"Blocked: cannot create branch '{new_branch}'. "
                            f"feature/* branches are read-only for this agent.")
                if not ALLOWED.match(new_branch):
                    return (f"Blocked: cannot create branch '{new_branch}'. "
                            f"Agent branches must follow the fix/bug-<id> pattern.")
            except (ValueError, IndexError):
                pass
            return None

        # Switching to existing branch
        branch = _checkout_branch(command)
        if branch:
            if _looks_like_path(branch):
                return None
            branch = _normalize_branch(branch)
            return _validate_branch_switch(branch)

    return None


def _validate_branch_switch(branch):
    """Validate a branch name for checkout/switch. Returns deny reason or None."""
    if EXPLICITLY_BLOCKED.match(branch):
        return (f"Blocked: switching to '{branch}' is not allowed. "
                f"feature/* branches are read-only for this agent.")
    if not ALLOWED.match(branch):
        return (f"Blocked: switching to '{branch}' is not allowed. "
                f"Stay on your fix/bug-* branch.")
    return None


def _find_create_flag(parts):
    """Find the first branch-create flag in the command parts."""
    for flag in BRANCH_CREATE_FLAGS:
        if flag in parts:
            return flag
    return None


def _push_branch(command):
    """Return the explicit push target branch, or None if not specified.
    
    If multiple refspecs are provided, validates ALL of them and returns
    a deny reason string for any invalid one. Returns the first valid branch
    if all pass, or None if no branch is specified.
    """
    args = [p for p in command.split() if not p.startswith('-')]
    # git push origin fix/bug-123   → args = ['git','push','origin','fix/bug-123']
    if len(args) >= 4:
        # Validate ALL refspecs (args[3:]), not just the first
        refspecs = args[3:]
        first_branch = None
        for refspec in refspecs:
            branch = refspec
            if ':' in branch:           # HEAD:fix/bug-123
                branch = branch.split(':')[-1]
            # Strip refs/heads/ prefix if present
            branch = re.sub(r'^refs/heads/', '', branch)
            if first_branch is None:
                first_branch = branch
            # Check each refspec against the rules
            if EXPLICITLY_BLOCKED.match(branch):
                return f"__DENY__cannot push to '{branch}'. feature/* branches are read-only for this agent."
            if not ALLOWED.match(branch):
                return f"__DENY__cannot push to '{branch}'. Only fix/bug-* branches are allowed by this agent."
        return first_branch
    return None


def _git_branch_target(command):
    """Return the branch name from 'git branch <name>' commands, or None."""
    parts = command.split()
    # Locate 'git' then require 'branch' to be the immediately following token.
    # This prevents false positives from shell constructs like:
    #   if ($x -ne 0) { git branch foo }  ← would wrongly extract '0)' with old logic
    try:
        git_idx = next(i for i, p in enumerate(parts) if p.lower() == 'git')
    except StopIteration:
        return None
    if git_idx + 1 >= len(parts) or parts[git_idx + 1].lower() != 'branch':
        return None
    branch_idx = git_idx + 1
    # Get args from tokens AFTER 'branch' — filter flags and shell block chars
    rest = parts[branch_idx + 1:]
    args = [p for p in rest if not p.startswith('-') and p not in ('{', '}')]
    if not args:
        return None
    target = args[0]
    # Skip read-only subcommands
    if target in ('--list', '--show-current', '--all', '--remotes'):
        return None
    return target


def _checkout_branch(command):
    """Return the target branch of a checkout/switch command."""
    parts = command.split()
    # Filter flags, shell block characters { }, and shell metacharacter tokens
    # (e.g. 2>&1, $(expr), 0)) so they are never mistaken for a branch name.
    args = [p for p in parts if not p.startswith('-') and not _is_shell_meta(p)]
    # git checkout my-branch → args = ['git', 'checkout', 'my-branch']
    if len(args) >= 3:
        candidate = args[-1]
        # Skip if it looks like a file path (contains . or /)
        # unless it also looks like a branch (contains / for namespaced branches)
        if _looks_like_flag_or_command(candidate):
            return None
        return candidate
    return None


def _checkout_branch_from_parts(parts):
    """Extract branch from a subset of command parts (before --)."""
    args = [p for p in parts if not p.startswith('-')]
    if len(args) >= 3:
        return args[-1]
    return None


def _normalize_branch(branch):
    """Strip remote-tracking and refs prefixes from a branch name."""
    # refs/remotes/origin/fix/bug-1 → fix/bug-1
    branch = re.sub(r'^refs/remotes/[^/]+/', '', branch)
    # refs/heads/fix/bug-1 → fix/bug-1
    branch = re.sub(r'^refs/heads/', '', branch)
    # origin/fix/bug-1 → fix/bug-1
    branch = re.sub(r'^origin/', '', branch)
    return branch


def _looks_like_path(value):
    """Return True if value looks like a file path rather than a branch name."""
    # Lone dot (git checkout .) — restore all files
    if value == '.':
        return True
    # Contains a file extension (e.g. file.ts, src/app.cs)
    if re.search(r'\.[a-zA-Z0-9]{1,10}$', value) and not value.startswith('fix/'):
        return True
    # Starts with ./ or ../ — relative path
    if value.startswith('./') or value.startswith('../'):
        return True
    # Contains backslash (Windows path)
    if '\\' in value:
        return True
    return False


def _stash_branch_target(command):
    """Return the branch name from 'git stash branch <name>' commands."""
    parts = command.split()
    # git stash branch my-branch [stash@{n}]
    try:
        stash_idx = next(i for i, p in enumerate(parts) if p.lower() == 'stash')
        branch_idx = next(i for i in range(stash_idx + 1, len(parts)) if parts[i].lower() == 'branch')
        if branch_idx + 1 < len(parts):
            return parts[branch_idx + 1]
    except StopIteration:
        pass
    return None


def _worktree_branch_target(command):
    """Return the branch from 'git worktree add <path> [<branch>]' or -b <branch>."""
    parts = command.split()
    # Look for -b/-B flag first
    for flag in ('-b', '-B'):
        if flag in parts:
            idx = parts.index(flag)
            if idx + 1 < len(parts):
                return parts[idx + 1]
    # Otherwise: git worktree add <path> <branch>
    args = [p for p in parts if not p.startswith('-')]
    # args = ['git', 'worktree', 'add', '<path>', '<branch>']
    if len(args) >= 5:
        return args[4]
    return None


def _looks_like_flag_or_command(value):
    """Return True if value is clearly not a branch name."""
    # git subcommands that appear at position of a branch
    non_branch = {'checkout', 'switch', 'git', 'branch', 'push', 'pull', 'merge', 'rebase'}
    return value.lower() in non_branch


def deny(reason):
    # Exit code 2 is the VS Code hook blocking mechanism — stderr is shown to the model
    print(reason, file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()

