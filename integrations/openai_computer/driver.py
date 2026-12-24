"""Opt-in Windows driver for OpenAI's Computer Use SDK."""
from __future__ import annotations

import argparse
import asyncio
import base64
import ctypes
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone


def log_event(event: str, **fields: object) -> None:
    """Write metadata only. Never record screenshots, prompts or API keys."""
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local" / "state")))
    folder = root / "Contrived" / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    record = {"time": datetime.now(timezone.utc).isoformat(), "event": event, **fields}
    with (folder / "openai-computer.jsonl").open("a", encoding="utf-8") as output:
        output.write(json.dumps(record, ensure_ascii=True) + "\n")


def is_allowed(action: object, allow_clicks: bool) -> bool:
    kind = getattr(action, "type", None)
    if kind == "screenshot":
        return True
    return (
        allow_clicks
        and kind == "click"
        and getattr(action, "button", None) == "left"
        and not getattr(action, "keys", None)
    )


def displays() -> list[dict[str, int]]:
    import mss
    with mss.mss() as capture:
        return [dict(m) for m in capture.monitors[1:]]


def enable_dpi_awareness() -> None:
    # Keep capture and pointer coordinates in physical pixels on mixed-DPI systems.
    if sys.platform != "win32":
        raise RuntimeError("This driver requires Windows.")
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        raise RuntimeError("Per-monitor DPI awareness requires a supported Windows version.")


class WindowsDriver:
    def __init__(self, display: int, allow_clicks: bool):
        self.display = display
        self.allow_clicks = allow_clicks
        current = displays()
        if display < 1 or display > len(current):
            raise ValueError("Display index is not available. Use --list-displays.")
        self.bounds = current[display - 1]

    def checked_bounds(self) -> dict[str, int]:
        current = displays()
        if self.display > len(current) or current[self.display - 1] != self.bounds:
            raise RuntimeError("Display layout changed. Restart the session.")
        return self.bounds

    async def allowed(self, action: object) -> bool:
        permitted = is_allowed(action, self.allow_clicks)
        log_event("action_requested", action=str(getattr(action, "type", "unknown")),
                  allowed=permitted)
        return permitted

    async def screenshot(self) -> dict[str, str]:
        import mss
        from mss.tools import to_png
        bounds = self.checked_bounds()
        with mss.mss() as capture:
            image = capture.grab(bounds)
            png = to_png(image.rgb, image.size)
        log_event("screenshot_captured", display=self.display)
        return {"type": "computer_screenshot",
                "image_url": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}

    async def click(self, action: object) -> None:
        if not is_allowed(action, self.allow_clicks):
            raise RuntimeError("Click is disabled or has unsupported modifiers.")
        bounds = self.checked_bounds()
        x, y = getattr(action, "x", -1), getattr(action, "y", -1)
        if not isinstance(x, int) or not isinstance(y, int) or not (
            0 <= x < bounds["width"] and 0 <= y < bounds["height"]
        ):
            raise ValueError("Click is outside the selected display.")
        if not sys.stdin.isatty():
            raise RuntimeError("Click approval requires an interactive terminal.")
        answer = await asyncio.to_thread(
            input, f"Approve left click on display {self.display} at ({x}, {y})? Type CLICK: "
        )
        if answer.strip() != "CLICK":
            log_event("click_declined", x=x, y=y)
            raise RuntimeError("User declined the click.")
        bounds = self.checked_bounds()
        user32 = ctypes.windll.user32
        if not user32.SetCursorPos(bounds["left"] + x, bounds["top"] + y):
            raise RuntimeError("Windows refused to move the pointer.")
        user32.mouse_event(0x0002, 0, 0, 0, 0)
        try:
            pass
        finally:
            user32.mouse_event(0x0004, 0, 0, 0, 0)
        log_event("click_executed", display=self.display, x=x, y=y)

    async def refuse(self, action: object) -> None:
        raise RuntimeError(f"Unsupported action: {getattr(action, 'type', 'unknown')}")

    double_click = drag = keypress = move = scroll = type = wait = refuse


async def run(args: argparse.Namespace) -> None:
    from openai import AsyncComputerToolset, AsyncOpenAI

    driver = WindowsDriver(args.display, args.allow_clicks)
    tools = AsyncComputerToolset(driver)
    log_event("session_started", display=args.display, clicks_enabled=args.allow_clicks,
              model=args.model)
    try:
        async with AsyncOpenAI(timeout=60, max_retries=0) as client:
            response = await tools.run(
                client,
                {"model": args.model, "store": False, "input": args.task},
                before_action=driver.allowed,
                max_steps=args.max_steps,
            )
            print(response.output_text)
        log_event("session_completed")
    except Exception as exc:
        log_event("session_failed", error_type=type(exc).__name__)
        raise
    finally:
        tools.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list-displays", action="store_true")
    parser.add_argument("--send-screen-to-openai", action="store_true",
                        help="Allow selected display screenshots to be sent to OpenAI.")
    parser.add_argument("--display", type=int, help="1-based index from --list-displays")
    parser.add_argument("--allow-clicks", action="store_true",
                        help="Permit left clicks after interactive terminal approval.")
    parser.add_argument("--model", default="gpt-6.2-sol")
    parser.add_argument("--max-steps", type=int, default=6)
    parser.add_argument("--task", help="Task to send to the OpenAI API")
    args = parser.parse_args()
    if not args.list_displays and (
        not args.send_screen_to_openai or args.display is None or not args.task
    ):
        parser.error("A task, --display and --send-screen-to-openai are required.")
    if not 1 <= args.max_steps <= 12:
        parser.error("--max-steps must be between 1 and 12.")
    try:
        enable_dpi_awareness()
        if args.list_displays:
            for index, bounds in enumerate(displays(), 1):
                print(index, json.dumps(bounds))
            return 0
        if not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError("Set OPENAI_API_KEY in your environment first.")
        asyncio.run(run(args))
        return 0
    except Exception as exc:
        print(f"Computer use stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
