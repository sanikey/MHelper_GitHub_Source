from __future__ import annotations

import random
import threading
import time
from typing import Optional

from pynput import keyboard, mouse


SPECIAL_KEYS = {
    "space": keyboard.Key.space,
    "enter": keyboard.Key.enter,
    "tab": keyboard.Key.tab,
    "esc": keyboard.Key.esc,
    "escape": keyboard.Key.esc,
    "shift": keyboard.Key.shift,
    "ctrl": keyboard.Key.ctrl,
    "alt": keyboard.Key.alt,
    "up": keyboard.Key.up,
    "down": keyboard.Key.down,
    "left": keyboard.Key.left,
    "right": keyboard.Key.right,
    "backspace": keyboard.Key.backspace,
    "delete": keyboard.Key.delete,
    "caps": keyboard.Key.caps_lock,
}

MOUSE_BUTTONS = {
    "left": mouse.Button.left,
    "right": mouse.Button.right,
    "middle": mouse.Button.middle,
}

FEATURES = (
    "mouse",
    "keyboard",
    "bunnyhop",
    "snap",
    "strafe",
    "rapidfire",
    "crouch",
    "anti_afk",
    "sequence",
)


class AutomationEngine:
    """Runs global input automation loops and hotkey handling."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._listener: Optional[keyboard.Listener] = None
        self._threads: list[threading.Thread] = []
        self._last_hotkey_ts: dict[str, float] = {}

        self._mouse_controller = mouse.Controller()
        self._keyboard_controller = keyboard.Controller()

        self.mouse_enabled = False
        self.mouse_button = "left"
        self.mouse_cps = 12
        self.mouse_jitter = True
        self.mouse_clicks_per_cycle = 1
        self.mouse_variation_pct = 18

        self.keyboard_enabled = False
        self.keyboard_key = "e"
        self.keyboard_interval_ms = 120
        self.keyboard_hold_ms = 0
        self.keyboard_double_tap = False

        self.bunnyhop_enabled = False
        self.bunnyhop_key = "space"
        self.bunnyhop_interval_ms = 60
        self.bunnyhop_burst_count = 1

        self.snap_enabled = False
        self.snap_key = "q"
        self.snap_burst_count = 4
        self.snap_cycle_ms = 500
        self.snap_tap_interval_ms = 20

        self.strafe_enabled = False
        self.strafe_left_key = "a"
        self.strafe_right_key = "d"
        self.strafe_interval_ms = 80
        self.strafe_hold_ms = 0

        self.rapidfire_enabled = False
        self.rapidfire_button = "left"
        self.rapidfire_interval_ms = 45
        self.rapidfire_shots_per_cycle = 2

        self.crouch_enabled = False
        self.crouch_key = "ctrl"
        self.crouch_interval_ms = 100

        self.anti_afk_enabled = False
        self.anti_afk_pattern = "w,a,s,d,space"
        self.anti_afk_step_ms = 800
        self.anti_afk_hold_ms = 60

        self.sequence_enabled = False
        self.sequence_text = "q,e,r"
        self.sequence_step_ms = 140
        self.sequence_hold_ms = 0

        self.mouse_hotkey = "f6"
        self.keyboard_hotkey = "f7"
        self.bunnyhop_hotkey = "f8"
        self.snap_hotkey = "f9"
        self.strafe_hotkey = "f10"
        self.rapidfire_hotkey = "f11"
        self.crouch_hotkey = "f12"
        self.anti_afk_hotkey = "f13"
        self.sequence_hotkey = "f14"

    def start(self) -> None:
        with self._lock:
            if self._threads:
                return
            self._stop_event.clear()

        self._listener = keyboard.Listener(on_press=self._on_listener_press)
        self._listener.daemon = True
        self._listener.start()

        workers = [
            ("mouse-loop", self._mouse_loop),
            ("keyboard-loop", self._keyboard_loop),
            ("bunnyhop-loop", self._bunnyhop_loop),
            ("snap-loop", self._snap_loop),
            ("strafe-loop", self._strafe_loop),
            ("rapidfire-loop", self._rapidfire_loop),
            ("crouch-loop", self._crouch_loop),
            ("anti-afk-loop", self._anti_afk_loop),
            ("sequence-loop", self._sequence_loop),
        ]

        threads: list[threading.Thread] = []
        for name, target in workers:
            thread = threading.Thread(target=target, name=name, daemon=True)
            thread.start()
            threads.append(thread)

        with self._lock:
            self._threads = threads

    def stop(self) -> None:
        self._stop_event.set()

        listener = self._listener
        if listener is not None:
            listener.stop()
            self._listener = None

        with self._lock:
            threads = self._threads
            self._threads = []

        for thread in threads:
            thread.join(timeout=0.5)

    def update_mouse_settings(
        self,
        button: str,
        cps: int,
        jitter: bool,
        clicks_per_cycle: int,
        variation_pct: int,
    ) -> None:
        with self._lock:
            self.mouse_button = button if button in MOUSE_BUTTONS else "left"
            self.mouse_cps = max(1, min(120, int(cps)))
            self.mouse_jitter = bool(jitter)
            self.mouse_clicks_per_cycle = max(1, min(8, int(clicks_per_cycle)))
            self.mouse_variation_pct = max(0, min(45, int(variation_pct)))

    def update_keyboard_settings(
        self,
        key_name: str,
        interval_ms: int,
        hold_ms: int,
        double_tap: bool,
    ) -> None:
        with self._lock:
            self.keyboard_key = self._normalize_action_key(key_name, fallback="e")
            self.keyboard_interval_ms = max(10, min(5000, int(interval_ms)))
            self.keyboard_hold_ms = max(0, min(1000, int(hold_ms)))
            self.keyboard_double_tap = bool(double_tap)

    def update_bunnyhop_settings(self, key_name: str, interval_ms: int, burst_count: int) -> None:
        with self._lock:
            self.bunnyhop_key = self._normalize_action_key(key_name, fallback="space")
            self.bunnyhop_interval_ms = max(10, min(2500, int(interval_ms)))
            self.bunnyhop_burst_count = max(1, min(5, int(burst_count)))

    def update_snap_settings(
        self,
        key_name: str,
        burst_count: int,
        cycle_ms: int,
        tap_interval_ms: int,
    ) -> None:
        with self._lock:
            self.snap_key = self._normalize_action_key(key_name, fallback="q")
            self.snap_burst_count = max(1, min(40, int(burst_count)))
            self.snap_cycle_ms = max(50, min(5000, int(cycle_ms)))
            self.snap_tap_interval_ms = max(5, min(500, int(tap_interval_ms)))

    def update_strafe_settings(
        self,
        interval_ms: int,
        left_key: str,
        right_key: str,
        hold_ms: int,
    ) -> None:
        with self._lock:
            self.strafe_interval_ms = max(10, min(2000, int(interval_ms)))
            self.strafe_left_key = self._normalize_action_key(left_key, fallback="a")
            self.strafe_right_key = self._normalize_action_key(right_key, fallback="d")
            self.strafe_hold_ms = max(0, min(500, int(hold_ms)))

    def update_rapidfire_settings(self, button: str, interval_ms: int, shots_per_cycle: int) -> None:
        with self._lock:
            self.rapidfire_button = button if button in MOUSE_BUTTONS else "left"
            self.rapidfire_interval_ms = max(10, min(2000, int(interval_ms)))
            self.rapidfire_shots_per_cycle = max(1, min(12, int(shots_per_cycle)))

    def update_crouch_settings(self, key_name: str, interval_ms: int) -> None:
        with self._lock:
            self.crouch_key = self._normalize_action_key(key_name, fallback="ctrl")
            self.crouch_interval_ms = max(10, min(2000, int(interval_ms)))

    def update_anti_afk_settings(self, pattern: str, step_ms: int, hold_ms: int) -> None:
        with self._lock:
            normalized_pattern = self._normalize_key_list(pattern, fallback="w,a,s,d,space")
            self.anti_afk_pattern = normalized_pattern
            self.anti_afk_step_ms = max(100, min(10000, int(step_ms)))
            self.anti_afk_hold_ms = max(0, min(1500, int(hold_ms)))

    def update_sequence_settings(self, sequence_text: str, step_ms: int, hold_ms: int) -> None:
        with self._lock:
            normalized = self._normalize_key_list(sequence_text, fallback="q,e,r")
            self.sequence_text = normalized
            self.sequence_step_ms = max(20, min(3000, int(step_ms)))
            self.sequence_hold_ms = max(0, min(1000, int(hold_ms)))

    def update_hotkeys(
        self,
        mouse_hotkey: str,
        keyboard_hotkey: str,
        bunnyhop_hotkey: str,
        snap_hotkey: str,
        strafe_hotkey: str,
        rapidfire_hotkey: str,
        crouch_hotkey: str,
        anti_afk_hotkey: str,
        sequence_hotkey: str,
    ) -> None:
        with self._lock:
            self.mouse_hotkey = self._normalize_hotkey(mouse_hotkey, fallback="f6")
            self.keyboard_hotkey = self._normalize_hotkey(keyboard_hotkey, fallback="f7")
            self.bunnyhop_hotkey = self._normalize_hotkey(bunnyhop_hotkey, fallback="f8")
            self.snap_hotkey = self._normalize_hotkey(snap_hotkey, fallback="f9")
            self.strafe_hotkey = self._normalize_hotkey(strafe_hotkey, fallback="f10")
            self.rapidfire_hotkey = self._normalize_hotkey(rapidfire_hotkey, fallback="f11")
            self.crouch_hotkey = self._normalize_hotkey(crouch_hotkey, fallback="f12")
            self.anti_afk_hotkey = self._normalize_hotkey(anti_afk_hotkey, fallback="f13")
            self.sequence_hotkey = self._normalize_hotkey(sequence_hotkey, fallback="f14")

    def set_feature(self, feature: str, enabled: bool) -> None:
        with self._lock:
            self._set_feature_locked(feature, enabled)

    def toggle_feature(self, feature: str) -> bool:
        with self._lock:
            new_value = not self._feature_value_locked(feature)
            self._set_feature_locked(feature, new_value)
            return new_value

    def get_status(self) -> dict:
        with self._lock:
            return {
                "mouse_enabled": self.mouse_enabled,
                "mouse_hotkey": self.mouse_hotkey,
                "mouse_button": self.mouse_button,
                "mouse_cps": self.mouse_cps,
                "mouse_jitter": self.mouse_jitter,
                "mouse_clicks_per_cycle": self.mouse_clicks_per_cycle,
                "mouse_variation_pct": self.mouse_variation_pct,
                "keyboard_enabled": self.keyboard_enabled,
                "keyboard_hotkey": self.keyboard_hotkey,
                "keyboard_key": self.keyboard_key,
                "keyboard_interval_ms": self.keyboard_interval_ms,
                "keyboard_hold_ms": self.keyboard_hold_ms,
                "keyboard_double_tap": self.keyboard_double_tap,
                "bunnyhop_enabled": self.bunnyhop_enabled,
                "bunnyhop_hotkey": self.bunnyhop_hotkey,
                "bunnyhop_key": self.bunnyhop_key,
                "bunnyhop_interval_ms": self.bunnyhop_interval_ms,
                "bunnyhop_burst_count": self.bunnyhop_burst_count,
                "snap_enabled": self.snap_enabled,
                "snap_hotkey": self.snap_hotkey,
                "snap_key": self.snap_key,
                "snap_burst_count": self.snap_burst_count,
                "snap_cycle_ms": self.snap_cycle_ms,
                "snap_tap_interval_ms": self.snap_tap_interval_ms,
                "strafe_enabled": self.strafe_enabled,
                "strafe_hotkey": self.strafe_hotkey,
                "strafe_interval_ms": self.strafe_interval_ms,
                "strafe_left_key": self.strafe_left_key,
                "strafe_right_key": self.strafe_right_key,
                "strafe_hold_ms": self.strafe_hold_ms,
                "rapidfire_enabled": self.rapidfire_enabled,
                "rapidfire_hotkey": self.rapidfire_hotkey,
                "rapidfire_button": self.rapidfire_button,
                "rapidfire_interval_ms": self.rapidfire_interval_ms,
                "rapidfire_shots_per_cycle": self.rapidfire_shots_per_cycle,
                "crouch_enabled": self.crouch_enabled,
                "crouch_hotkey": self.crouch_hotkey,
                "crouch_key": self.crouch_key,
                "crouch_interval_ms": self.crouch_interval_ms,
                "anti_afk_enabled": self.anti_afk_enabled,
                "anti_afk_hotkey": self.anti_afk_hotkey,
                "anti_afk_pattern": self.anti_afk_pattern,
                "anti_afk_step_ms": self.anti_afk_step_ms,
                "anti_afk_hold_ms": self.anti_afk_hold_ms,
                "sequence_enabled": self.sequence_enabled,
                "sequence_hotkey": self.sequence_hotkey,
                "sequence_text": self.sequence_text,
                "sequence_step_ms": self.sequence_step_ms,
                "sequence_hold_ms": self.sequence_hold_ms,
            }

    def _on_listener_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        hotkey = self._normalize_listener_hotkey(key)
        if not hotkey:
            return

        now = time.monotonic()
        with self._lock:
            mapping = {
                "mouse": self.mouse_hotkey,
                "keyboard": self.keyboard_hotkey,
                "bunnyhop": self.bunnyhop_hotkey,
                "snap": self.snap_hotkey,
                "strafe": self.strafe_hotkey,
                "rapidfire": self.rapidfire_hotkey,
                "crouch": self.crouch_hotkey,
                "anti_afk": self.anti_afk_hotkey,
                "sequence": self.sequence_hotkey,
            }

            for feature, feature_hotkey in mapping.items():
                if hotkey != feature_hotkey:
                    continue

                last_ts = self._last_hotkey_ts.get(feature, 0.0)
                if now - last_ts < 0.18:
                    return

                self._last_hotkey_ts[feature] = now
                self._set_feature_locked(feature, not self._feature_value_locked(feature))
                return

    def _mouse_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.mouse_enabled
                button = self.mouse_button
                cps = self.mouse_cps
                jitter = self.mouse_jitter
                clicks_per_cycle = self.mouse_clicks_per_cycle
                variation_pct = self.mouse_variation_pct

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            self._click_mouse(button, clicks_per_cycle)

            interval = 1.0 / max(1, cps)
            if jitter:
                spread = variation_pct / 100.0
                interval *= random.uniform(max(0.05, 1.0 - spread), 1.0 + spread)
            self._stop_event.wait(max(0.004, interval))

    def _keyboard_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.keyboard_enabled
                key_name = self.keyboard_key
                interval_ms = self.keyboard_interval_ms
                hold_ms = self.keyboard_hold_ms
                double_tap = self.keyboard_double_tap

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            self._tap_key(key_name, hold_ms)
            if double_tap:
                self._stop_event.wait(0.018)
                self._tap_key(key_name, hold_ms)

            self._stop_event.wait(max(0.01, interval_ms / 1000.0))

    def _bunnyhop_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.bunnyhop_enabled
                key_name = self.bunnyhop_key
                interval_ms = self.bunnyhop_interval_ms
                burst_count = self.bunnyhop_burst_count

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            for _ in range(burst_count):
                if self._stop_event.is_set() or not self._is_feature_enabled("bunnyhop"):
                    break
                self._tap_key(key_name)
                self._stop_event.wait(0.014)

            self._stop_event.wait(max(0.01, interval_ms / 1000.0))

    def _snap_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.snap_enabled
                key_name = self.snap_key
                burst_count = self.snap_burst_count
                cycle_ms = self.snap_cycle_ms
                tap_interval_ms = self.snap_tap_interval_ms

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            for _ in range(max(1, burst_count)):
                if self._stop_event.is_set() or not self._is_feature_enabled("snap"):
                    break
                self._tap_key(key_name)
                self._stop_event.wait(max(0.004, tap_interval_ms / 1000.0))

            self._stop_event.wait(max(0.02, cycle_ms / 1000.0))

    def _strafe_loop(self) -> None:
        next_left = True
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.strafe_enabled
                interval_ms = self.strafe_interval_ms
                left_key = self.strafe_left_key
                right_key = self.strafe_right_key
                hold_ms = self.strafe_hold_ms

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            current = left_key if next_left else right_key
            self._tap_key(current, hold_ms)
            next_left = not next_left
            self._stop_event.wait(max(0.01, interval_ms / 1000.0))

    def _rapidfire_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.rapidfire_enabled
                button = self.rapidfire_button
                interval_ms = self.rapidfire_interval_ms
                shots = self.rapidfire_shots_per_cycle

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            self._click_mouse(button, shots)
            self._stop_event.wait(max(0.01, interval_ms / 1000.0))

    def _crouch_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.crouch_enabled
                key_name = self.crouch_key
                interval_ms = self.crouch_interval_ms

            if not enabled:
                self._stop_event.wait(0.04)
                continue

            self._tap_key(key_name)
            self._stop_event.wait(max(0.01, interval_ms / 1000.0))

    def _anti_afk_loop(self) -> None:
        idx = 0
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.anti_afk_enabled
                pattern_text = self.anti_afk_pattern
                step_ms = self.anti_afk_step_ms
                hold_ms = self.anti_afk_hold_ms

            if not enabled:
                self._stop_event.wait(0.08)
                continue

            keys = self._split_keys(pattern_text)
            if not keys:
                self._stop_event.wait(0.2)
                continue

            self._tap_key(keys[idx % len(keys)], hold_ms)
            idx += 1
            self._stop_event.wait(max(0.05, step_ms / 1000.0))

    def _sequence_loop(self) -> None:
        idx = 0
        while not self._stop_event.is_set():
            with self._lock:
                enabled = self.sequence_enabled
                sequence_text = self.sequence_text
                step_ms = self.sequence_step_ms
                hold_ms = self.sequence_hold_ms

            if not enabled:
                self._stop_event.wait(0.05)
                continue

            keys = self._split_keys(sequence_text)
            if not keys:
                self._stop_event.wait(0.2)
                continue

            self._tap_key(keys[idx % len(keys)], hold_ms)
            idx += 1
            self._stop_event.wait(max(0.01, step_ms / 1000.0))

    def _click_mouse(self, button_name: str, count: int) -> None:
        button = MOUSE_BUTTONS.get(button_name, mouse.Button.left)
        try:
            self._mouse_controller.click(button, max(1, count))
        except Exception:
            pass

    def _tap_key(self, key_name: str, hold_ms: int = 0) -> None:
        resolved = self._resolve_action_key(key_name)
        if resolved is None:
            return

        try:
            self._keyboard_controller.press(resolved)
            if hold_ms > 0:
                self._stop_event.wait(max(0.001, hold_ms / 1000.0))
            self._keyboard_controller.release(resolved)
        except Exception:
            pass

    def _resolve_action_key(self, key_name: str) -> str | keyboard.Key | None:
        key_name = self._normalize_action_key(key_name, fallback="")
        if not key_name:
            return None
        if key_name in SPECIAL_KEYS:
            return SPECIAL_KEYS[key_name]
        if len(key_name) == 1:
            return key_name
        return None

    def _is_feature_enabled(self, feature: str) -> bool:
        with self._lock:
            return self._feature_value_locked(feature)

    def _feature_value_locked(self, feature: str) -> bool:
        return bool(getattr(self, f"{feature}_enabled", False))

    def _set_feature_locked(self, feature: str, enabled: bool) -> None:
        attr = f"{feature}_enabled"
        if hasattr(self, attr):
            setattr(self, attr, bool(enabled))

    @staticmethod
    def _normalize_action_key(value: str, fallback: str = "") -> str:
        value = (value or "").strip().lower()
        if not value:
            return fallback
        if len(value) > 1 and value not in SPECIAL_KEYS:
            return fallback
        return value

    @staticmethod
    def _normalize_hotkey(value: str, fallback: str) -> str:
        value = (value or "").strip().lower()
        return value if value else fallback

    @staticmethod
    def _normalize_key_list(value: str, fallback: str) -> str:
        items = [chunk.strip().lower() for chunk in (value or "").replace(";", ",").split(",")]
        normalized = [item for item in items if item]
        result = []
        for item in normalized:
            if len(item) == 1 or item in SPECIAL_KEYS:
                result.append(item)
        if result:
            return ",".join(result)
        return fallback

    @staticmethod
    def _split_keys(value: str) -> list[str]:
        items = [part.strip().lower() for part in (value or "").split(",") if part.strip()]
        return [item for item in items if len(item) == 1 or item in SPECIAL_KEYS]

    @staticmethod
    def _normalize_listener_hotkey(key: keyboard.Key | keyboard.KeyCode) -> Optional[str]:
        if isinstance(key, keyboard.KeyCode):
            if key.char:
                return key.char.lower()
            if key.vk is not None:
                return str(key.vk)
            return None
        try:
            return key.name.lower()
        except Exception:
            return None
