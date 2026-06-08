import subprocess
import json


def run_claude(prompt: str, claude_path: str = "/opt/homebrew/bin/claude", timeout: int = 300) -> str:
    """Run claude CLI non-interactively and return the assistant text response."""
    try:
        result = subprocess.run(
            [claude_path, "--print", "--output-format", "json"],
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )

        if result.returncode != 0:
            stderr = result.stderr.strip()
            raise RuntimeError(
                f"Claude exited with code {result.returncode}.\n{stderr or 'No error detail.'}"
            )

        stdout = result.stdout.strip()
        if not stdout:
            raise RuntimeError("Claude returned an empty response.")

        try:
            outer = json.loads(stdout)
            if outer.get("is_error"):
                raise RuntimeError(f"Claude error: {outer.get('result', 'unknown error')}")
            return outer.get("result", stdout)
        except json.JSONDecodeError:
            # Older claude versions may return raw text
            return stdout

    except subprocess.TimeoutExpired:
        raise RuntimeError(
            f"Claude timed out after {timeout}s.\n"
            "Try a shorter topic or fewer cards."
        )
    except FileNotFoundError:
        raise RuntimeError(
            f"Claude CLI not found at:\n  {claude_path}\n\n"
            "Update the path in Settings."
        )
