#!/usr/bin/env python3
"""
harness_heartbeat.py — Agent framework heartbeat update script

Functions:
1. Update the status field in heartbeat.md
2. Append execution records to progress.md
3. Record exception information
4. Git commit and auto-push progress (Anthropic pattern)

Usage:
    # Mark start of execution
    python3 harness_heartbeat.py /path/to/workspace start

    # Mark execution completion (with summary, auto-commit and push)
    python3 harness_heartbeat.py /path/to/workspace done --step "Step 2" --summary "Data collection completed"

    # Mark execution completion for a specific feature
    python3 harness_heartbeat.py /path/to/workspace done --step "Step 2" --feature "F001" --summary "Feature completed"

    # Mark execution failure
    python3 harness_heartbeat.py /path/to/workspace fail --step "Step 1" --error "Webpage inaccessible"

    # Mark overall mission completion
    python3 harness_heartbeat.py /path/to/workspace mission_complete

    # Mark manual intervention required
    python3 harness_heartbeat.py /path/to/workspace blocked --reason "User API key required"

Git Integration (Anthropic Pattern):
    By default, 'done' and 'mission_complete' commands will:
    1. Stage all changes (git add .)
    2. Create a commit with descriptive message
    3. Push to remote (if configured)

    Use --no-push to skip auto-push.
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def update_field(content: str, field_name: str, new_value: str) -> str:
    """Update field value in Markdown table"""
    pattern = rf"(\| {re.escape(field_name)} \| )`[^`]*`"
    replacement = rf"\1`{new_value}`"
    return re.sub(pattern, replacement, content)


def read_file(filepath: Path, required: bool = True) -> str:
    """Safely read file"""
    if not filepath.exists():
        if required:
            print(f"[ERROR] File does not exist: {filepath}")
            sys.exit(1)
        return ""
    return filepath.read_text(encoding="utf-8")


def write_file(filepath: Path, content: str):
    """Safely write file"""
    filepath.write_text(content, encoding="utf-8")
    print(f"[OK] Updated: {filepath}")


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def run_git_command(args: list, cwd: Path, check: bool = False) -> subprocess.CompletedProcess:
    """Run a git command in the specified directory"""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False
    )
    return result


def git_commit_and_push(workspace: Path, message: str, push: bool = True) -> dict:
    """Git add, commit, and optionally push"""
    results = {"actions": [], "success": True}

    git_dir = workspace / ".git"
    if not git_dir.exists():
        results["actions"].append("No git repository found, skipping commit")
        return results

    try:
        # Stage all changes
        add_result = run_git_command(["add", "."], cwd=workspace)
        if add_result.returncode != 0:
            results["actions"].append(f"Git add failed: {add_result.stderr}")
            results["success"] = False
            return results
        results["actions"].append("Staged all changes")

        # Create commit
        commit_result = run_git_command(["commit", "-m", message], cwd=workspace)
        if commit_result.returncode != 0:
            # Might be nothing to commit
            if "nothing to commit" in commit_result.stdout:
                results["actions"].append("No changes to commit")
            else:
                results["actions"].append(f"Git commit failed: {commit_result.stderr}")
                results["success"] = False
            return results
        results["actions"].append(f"Committed: {message[:50]}...")

        # Push to remote
        if push:
            # Check if remote exists
            remote_result = run_git_command(["remote"], cwd=workspace)
            if remote_result.stdout.strip():
                push_result = run_git_command(["push"], cwd=workspace)
                if push_result.returncode != 0:
                    results["actions"].append(f"Git push failed: {push_result.stderr}")
                else:
                    results["actions"].append("Pushed to remote")
            else:
                results["actions"].append("No remote configured, skipping push")

    except Exception as e:
        results["actions"].append(f"Git operation error: {e}")
        results["success"] = False

    return results


def update_feature_status(workspace: Path, feature_id: str, passes: bool) -> dict:
    """Update the passes field for a feature in feature_list.json"""
    results = {"success": False, "message": ""}

    feature_list_path = workspace / "feature_list.json"
    if not feature_list_path.exists():
        results["message"] = "feature_list.json not found"
        return results

    try:
        with open(feature_list_path, "r", encoding="utf-8") as f:
            feature_list = json.load(f)

        # Find and update the feature
        found = False
        for feature in feature_list.get("features", []):
            if feature.get("id") == feature_id:
                feature["passes"] = passes
                feature["last_tested"] = now_str()
                found = True
                break

        if not found:
            results["message"] = f"Feature {feature_id} not found"
            return results

        # Update statistics
        total = len(feature_list.get("features", []))
        passed = sum(1 for f in feature_list.get("features", []) if f.get("passes"))
        feature_list["statistics"] = {
            "total_features": total,
            "passed": passed,
            "failed": total - passed,
            "progress_percentage": round(passed / total * 100, 1) if total > 0 else 0
        }

        # Save
        with open(feature_list_path, "w", encoding="utf-8") as f:
            json.dump(feature_list, f, indent=2, ensure_ascii=False)

        results["success"] = True
        results["message"] = f"Feature {feature_id} marked as passes={passes}"

    except Exception as e:
        results["message"] = f"Error updating feature: {e}"

    return results


def cmd_start(workspace: Path, args):
    """Mark start of execution"""
    hb_path = workspace / "heartbeat.md"
    if not hb_path.exists():
        print(f"[WARN] heartbeat.md does not exist at {hb_path}, please confirm Agent has written it to the workspace: {workspace}")
        sys.exit(1)
    content = read_file(hb_path)

    content = update_field(content, "Current Status", "running")
    content = update_field(content, "Last Execution Time", now_str())

    # Increment total execution count
    total_match = re.search(r"\| Total Executions \| `(\d+)`", content)
    if total_match:
        new_total = int(total_match.group(1)) + 1
        content = update_field(content, "Total Executions", str(new_total))

    write_file(hb_path, content)
    print(f"[HEARTBEAT] Status → running | Time: {now_str()}")


def cmd_done(workspace: Path, args):
    """Mark execution completion"""
    hb_path = workspace / "heartbeat.md"
    content = read_file(hb_path)

    content = update_field(content, "Current Status", "completed")
    content = update_field(content, "Last Execution Result", "Success")
    content = update_field(content, "Consecutive Failures", "0")

    if args.step:
        content = update_field(content, "Current Step", args.step)
    if args.summary:
        # Update current execution summary
        content = re.sub(
            r"(## Current Execution Summary\n\n<!-- .+? -->\n\n)```\n.+?\n```",
            rf"\1```\n{now_str()} | {args.summary}\n```",
            content,
            flags=re.DOTALL,
        )

    write_file(hb_path, content)

    # Append to progress.md
    if args.summary:
        append_progress(workspace, "Success", args.step or "N/A", args.summary)

    # Update feature status if --feature provided
    if args.feature:
        feature_result = update_feature_status(workspace, args.feature, passes=True)
        if feature_result["success"]:
            print(f"[FEATURE] {feature_result['message']}")
        else:
            print(f"[WARN] {feature_result['message']}")

    # Git commit and push
    commit_msg = f"Progress: {args.summary or 'Task completed'}"
    if args.feature:
        commit_msg = f"Complete {args.feature}: {args.summary or 'Feature done'}"

    git_result = git_commit_and_push(workspace, commit_msg, push=not args.no_push)
    for action in git_result.get("actions", []):
        print(f"[GIT] {action}")

    print(f"[HEARTBEAT] Status → completed | Step: {args.step} | Time: {now_str()}")


def cmd_fail(workspace: Path, args):
    """Mark execution failure"""
    hb_path = workspace / "heartbeat.md"
    content = read_file(hb_path)

    content = update_field(content, "Current Status", "failed")
    content = update_field(content, "Last Execution Result", "Failed")

    # Increment consecutive failure count
    fail_match = re.search(r"\| Consecutive Failures \| `(\d+)`", content)
    if fail_match:
        new_fails = int(fail_match.group(1)) + 1
        content = update_field(content, "Consecutive Failures", str(new_fails))

    # Record exception
    if args.error and args.step:
        error_row = f"| {now_str()} | {args.step} | {args.error} | Auto-recorded |"
        content = content.replace(
            "| - | - | No exceptions | - |",
            error_row,
        )
        # If there are already exception records, append new row
        if "No exceptions" not in content:
            # Append at the end of exception records table
            content = re.sub(
                r"(## Exception Records\n\n<!-- .+? -->\n\n\|.+?\|.+?\|.+?\|.+?\|\n\|[-| ]+\|\n)((?:\|.+?\|\n)*)",
                rf"\1\2{error_row}\n",
                content,
                flags=re.DOTALL,
            )

    write_file(hb_path, content)

    # Append to progress.md
    append_progress(workspace, "Failed", args.step or "N/A", args.error or "Unknown error")

    print(f"[HEARTBEAT] Status → failed | Error: {args.error} | Time: {now_str()}")


def cmd_mission_complete(workspace: Path, args):
    """Mark overall mission completion"""
    hb_path = workspace / "heartbeat.md"
    content = read_file(hb_path)

    content = update_field(content, "Current Status", "mission_complete")
    content = update_field(content, "Last Execution Result", "Mission Completed")

    write_file(hb_path, content)

    # Git commit and push
    commit_msg = f"🎉 Mission Complete - {now_str()}"
    git_result = git_commit_and_push(workspace, commit_msg, push=not args.no_push)
    for action in git_result.get("actions", []):
        print(f"[GIT] {action}")

    print(f"[HEARTBEAT] 🎉 Mission completed! Time: {now_str()}")


def cmd_blocked(workspace: Path, args):
    """Mark manual intervention required"""
    hb_path = workspace / "heartbeat.md"
    content = read_file(hb_path)

    content = update_field(content, "Current Status", "blocked")
    content = update_field(content, "Block Reason", args.reason or "Not specified")

    write_file(hb_path, content)
    print(f"[HEARTBEAT] 🚨 Task blocked! Reason: {args.reason} | Time: {now_str()}")


def append_progress(workspace: Path, result: str, step: str, note: str):
    """Append execution record to progress.md"""
    prog_path = workspace / "progress.md"
    if not prog_path.exists():
        print(f"[WARN] progress.md does not exist at {prog_path}, skipping progress record. Please confirm Agent has written it to the workspace: {workspace}")
        return

    content = read_file(prog_path)

    # Calculate Run number
    run_count = len(re.findall(r"### Run #\d+", content))
    new_run = run_count + 1

    record = f"""
### Run #{new_run:03d} — {now_str()}

| Field | Value |
|------|-----|
| Start Time | `{now_str()}` |
| End Time | `{now_str()}` |
| Execution Step | `{step}` |
| Execution Result | `{result}` |
| Notes | `{note}` |

---
"""

    # Append after the comment "Subsequent execution records appended here"
    marker = "<!-- Subsequent execution records appended here -->"
    if marker in content:
        content = content.replace(marker, marker + "\n" + record)
    else:
        content += "\n" + record

    # Update statistics
    total_match = re.search(r"\| Total Executions \| `(\d+)`", content)
    if total_match:
        content = update_field(content, "Total Executions", str(new_run))

    success_match = re.search(r"\| Success Count \| `(\d+)`", content)
    fail_match = re.search(r"\| Failure Count \| `(\d+)`", content)
    if result == "Success" and success_match:
        content = update_field(content, "Success Count", str(int(success_match.group(1)) + 1))
    elif result == "Failed" and fail_match:
        content = update_field(content, "Failure Count", str(int(fail_match.group(1)) + 1))

    write_file(prog_path, content)


def main():
    parser = argparse.ArgumentParser(description="Agent framework heartbeat update")
    parser.add_argument("workspace", help="Workspace directory path")
    subparsers = parser.add_subparsers(dest="command", help="Operation commands")

    # start
    subparsers.add_parser("start", help="Mark start of execution")

    # done
    p_done = subparsers.add_parser("done", help="Mark execution completion (auto-commits and pushes)")
    p_done.add_argument("--step", help="Current completed step")
    p_done.add_argument("--summary", help="Execution summary")
    p_done.add_argument("--feature", help="Feature ID to mark as passing (e.g., F001)")
    p_done.add_argument("--no-push", action="store_true", help="Skip git push")

    # fail
    p_fail = subparsers.add_parser("fail", help="Mark execution failure")
    p_fail.add_argument("--step", help="Failed step")
    p_fail.add_argument("--error", help="Error description")

    # mission_complete
    p_complete = subparsers.add_parser("mission_complete", help="Mark overall mission completion")
    p_complete.add_argument("--no-push", action="store_true", help="Skip git push")

    # blocked
    p_blocked = subparsers.add_parser("blocked", help="Mark manual intervention required")
    p_blocked.add_argument("--reason", help="Block reason")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    workspace = Path(args.workspace).resolve()

    commands = {
        "start": cmd_start,
        "done": cmd_done,
        "fail": cmd_fail,
        "mission_complete": cmd_mission_complete,
        "blocked": cmd_blocked,
    }

    commands[args.command](workspace, args)


if __name__ == "__main__":
    main()
