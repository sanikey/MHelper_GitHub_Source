from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_FULL_NAME, APP_NAME, APP_VERSION, DEVELOPER_TAG, GITHUB_URL
from .automation import AutomationEngine
from .overlay import OverlayWindow


FEATURE_DEFS = [
    ("mouse", "AUTO CLICK", "Mouse clicker with burst + jitter", "f6"),
    ("keyboard", "KEY SPAM", "Repeats one keyboard key", "f7"),
    ("bunnyhop", "BUNNY HOP", "Auto jump loop", "f8"),
    ("snap", "SNAP TAP", "Burst tap macro", "f9"),
    ("strafe", "STRAFE LOOP", "Alternating movement keys", "f10"),
    ("rapidfire", "RAPID FIRE", "Fast weapon click loop", "f11"),
    ("crouch", "CROUCH SPAM", "Fast crouch key loop", "f12"),
    ("anti_afk", "ANTI AFK", "Pattern movement to avoid idle", "f13"),
    ("sequence", "SEQUENCE", "Custom key sequence macro", "f14"),
]


class HotkeyEdit(QLineEdit):
    hotkeyChanged = Signal(str)

    _SPECIAL_MAP = {
        Qt.Key.Key_Space: "space",
        Qt.Key.Key_Tab: "tab",
        Qt.Key.Key_Return: "enter",
        Qt.Key.Key_Enter: "enter",
        Qt.Key.Key_Escape: "esc",
        Qt.Key.Key_Shift: "shift",
        Qt.Key.Key_Control: "ctrl",
        Qt.Key.Key_Alt: "alt",
        Qt.Key.Key_Backspace: "backspace",
        Qt.Key.Key_Delete: "delete",
        Qt.Key.Key_Up: "up",
        Qt.Key.Key_Down: "down",
        Qt.Key.Key_Left: "left",
        Qt.Key.Key_Right: "right",
    }

    def __init__(self, default_value: str) -> None:
        super().__init__(default_value)
        self.setReadOnly(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumWidth(80)
        self.setMaximumWidth(90)
        self.setPlaceholderText("Press")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key_name = self._event_to_hotkey(event)
        if key_name is None:
            return
        self.setText(key_name)
        self.hotkeyChanged.emit(key_name)

    def mousePressEvent(self, event):
        self.setFocus()
        super().mousePressEvent(event)

    def _event_to_hotkey(self, event: QKeyEvent) -> str | None:
        key = event.key()
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            return ""

        if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
            return f"f{int(key) - int(Qt.Key.Key_F1) + 1}"

        if key in self._SPECIAL_MAP:
            return self._SPECIAL_MAP[key]

        text = event.text().strip().lower()
        if len(text) == 1:
            return text
        return None


class ModuleRow(QFrame):
    toggled = Signal(str, bool)
    hotkeyChanged = Signal(str, str)

    def __init__(
        self,
        feature_id: str,
        title: str,
        subtitle: str,
        default_hotkey: str,
    ) -> None:
        super().__init__()
        self.feature_id = feature_id

        self.setObjectName("moduleRow")
        self.setMinimumHeight(90)

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(10)

        left = QVBoxLayout()
        left.setSpacing(3)

        self.title = QLabel(title)
        self.title.setObjectName("moduleTitle")

        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("moduleSubtitle")
        self.subtitle.setWordWrap(True)

        left.addWidget(self.title)
        left.addWidget(self.subtitle)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        bind_row = QHBoxLayout()
        bind_row.setSpacing(6)

        bind_label = QLabel("BIND")
        bind_label.setObjectName("bindLabel")

        self.hotkey = HotkeyEdit(default_hotkey)
        self.hotkey.setObjectName("hotkeyEdit")

        bind_row.addWidget(bind_label)
        bind_row.addWidget(self.hotkey)

        state_row = QHBoxLayout()
        state_row.setSpacing(8)

        self.state = QLabel("OFF")
        self.state.setObjectName("stateLabel")

        self.toggle = QCheckBox()
        self.toggle.setObjectName("toggleBox")

        state_row.addWidget(self.state)
        state_row.addWidget(self.toggle)

        right.addLayout(bind_row)
        right.addLayout(state_row)

        root.addLayout(left, 1)
        root.addLayout(right)

        self.toggle.toggled.connect(self._on_toggled)
        self.hotkey.hotkeyChanged.connect(lambda value: self.hotkeyChanged.emit(self.feature_id, value))

    def _on_toggled(self, checked: bool) -> None:
        self.state.setText("ON" if checked else "OFF")
        self.setProperty("active", bool(checked))
        self.style().unpolish(self)
        self.style().polish(self)
        self.toggled.emit(self.feature_id, bool(checked))

    def set_active(self, enabled: bool) -> None:
        self.toggle.blockSignals(True)
        self.toggle.setChecked(bool(enabled))
        self.toggle.blockSignals(False)
        self.state.setText("ON" if enabled else "OFF")
        self.setProperty("active", bool(enabled))
        self.style().unpolish(self)
        self.style().polish(self)

    def is_active(self) -> bool:
        return self.toggle.isChecked()

    def set_hotkey(self, value: str) -> None:
        value = (value or "").strip().lower()
        if self.hotkey.text() == value:
            return
        self.hotkey.blockSignals(True)
        self.hotkey.setText(value)
        self.hotkey.blockSignals(False)

    def hotkey_value(self) -> str:
        return self.hotkey.text().strip().lower()


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("About")
        self.setFixedSize(400, 240)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(10)

        title = QLabel(f"{APP_NAME} / {APP_FULL_NAME}")
        title.setObjectName("aboutTitle")

        version = QLabel(f"Version: {APP_VERSION}")
        developer = QLabel(f"Developer: {DEVELOPER_TAG}")
        github = QLabel(f'<a href="{GITHUB_URL}">GitHub: {GITHUB_URL}</a>')
        github.setOpenExternalLinks(True)

        note = QLabel("Configurable macro console with overlay and profile support.")
        note.setWordWrap(True)

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        root.addWidget(title)
        root.addWidget(version)
        root.addWidget(developer)
        root.addWidget(github)
        root.addWidget(note)
        root.addStretch(1)
        root.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignRight)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.engine = AutomationEngine()
        self.overlay = OverlayWindow()

        self.module_rows: dict[str, ModuleRow] = {}

        self._startup_anim: QPropertyAnimation | None = None
        self._tab_anim: QPropertyAnimation | None = None

        self.setWindowTitle(f"{APP_NAME} - {APP_FULL_NAME}")
        self.setMinimumSize(1040, 720)
        self.resize(1200, 820)

        self._build_ui()
        self._apply_style()
        self._wire_signals()
        self._push_settings_to_engine()

        self.engine.start()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_live_state)
        self._timer.start(130)

        self.setWindowOpacity(0.0)
        QTimer.singleShot(20, self._run_startup_animation)

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("root")
        self.setCentralWidget(root)

        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(14, 14, 14, 14)
        root_layout.setSpacing(10)

        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(10)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        subtitle = QLabel("Macros Helper :: dark tech panel")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.page_name = QLabel("World")
        self.page_name.setObjectName("pageName")

        header_layout.addLayout(title_box, 1)
        header_layout.addWidget(self.page_name)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("tabs")

        self.world_tab = self._build_world_tab()
        self.config_tab = self._build_config_tab()
        self.overlay_tab = self._build_overlay_tab()

        self.tabs.addTab(self.world_tab, "World")
        self.tabs.addTab(self.config_tab, "Config")
        self.tabs.addTab(self.overlay_tab, "Overlay")

        footer = QFrame()
        footer.setObjectName("footer")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(12, 8, 12, 8)
        footer_layout.setSpacing(10)

        self.global_status = QLabel("Global hotkeys active")
        self.global_status.setObjectName("globalStatus")

        self.about_button = QPushButton("i")
        self.about_button.setObjectName("aboutButton")
        self.about_button.setFixedSize(30, 30)

        footer_layout.addWidget(self.global_status, 1)
        footer_layout.addWidget(self.about_button)

        root_layout.addWidget(header)
        root_layout.addWidget(self.tabs, 1)
        root_layout.addWidget(footer)

    def _build_world_tab(self) -> QWidget:
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        content = QVBoxLayout(container)
        content.setContentsMargins(4, 4, 4, 4)
        content.setSpacing(10)

        heading = QLabel("Feature Grid")
        heading.setObjectName("sectionHeading")

        hint = QLabel("Each module has its own bind and state toggle. Layout adapts via scroll to avoid overlap.")
        hint.setObjectName("sectionHint")
        hint.setWordWrap(True)

        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(9)

        for i, (feature_id, title, subtitle, default_hotkey) in enumerate(FEATURE_DEFS):
            row_widget = ModuleRow(feature_id, title, subtitle, default_hotkey)
            self.module_rows[feature_id] = row_widget
            grid.addWidget(row_widget, i // 2, i % 2)

        content.addWidget(heading)
        content.addWidget(hint)
        content.addWidget(grid_widget)
        content.addStretch(1)

        scroll.setWidget(container)
        tab_layout.addWidget(scroll)
        return tab

    def _build_config_tab(self) -> QWidget:
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        content = QVBoxLayout(container)
        content.setContentsMargins(4, 4, 4, 4)
        content.setSpacing(10)

        heading = QLabel("Detailed Tuning")
        heading.setObjectName("sectionHeading")

        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(9)

        mouse_card, mouse_body = self._create_card("AUTO CLICK")
        self.mouse_button = QComboBox()
        self.mouse_button.addItem("Left", "left")
        self.mouse_button.addItem("Right", "right")
        self.mouse_button.addItem("Middle", "middle")
        self.mouse_cps = QSlider(Qt.Orientation.Horizontal)
        self.mouse_cps.setRange(1, 60)
        self.mouse_cps.setValue(12)
        self.mouse_cps_value = QLabel("12 CPS")
        cps_row = QWidget()
        cps_layout = QHBoxLayout(cps_row)
        cps_layout.setContentsMargins(0, 0, 0, 0)
        cps_layout.addWidget(self.mouse_cps, 1)
        cps_layout.addWidget(self.mouse_cps_value)
        self.mouse_clicks = QSpinBox()
        self.mouse_clicks.setRange(1, 8)
        self.mouse_clicks.setValue(1)
        self.mouse_variation = QSlider(Qt.Orientation.Horizontal)
        self.mouse_variation.setRange(0, 45)
        self.mouse_variation.setValue(18)
        self.mouse_variation_value = QLabel("18%")
        variation_row = QWidget()
        variation_layout = QHBoxLayout(variation_row)
        variation_layout.setContentsMargins(0, 0, 0, 0)
        variation_layout.addWidget(self.mouse_variation, 1)
        variation_layout.addWidget(self.mouse_variation_value)
        self.mouse_jitter = QCheckBox("Enable random timing")
        self.mouse_jitter.setChecked(True)
        mouse_form = QFormLayout()
        mouse_form.addRow("Button", self.mouse_button)
        mouse_form.addRow("Clicks/sec", cps_row)
        mouse_form.addRow("Clicks per cycle", self.mouse_clicks)
        mouse_form.addRow("Variation", variation_row)
        mouse_body.addLayout(mouse_form)
        mouse_body.addWidget(self.mouse_jitter)

        keyboard_card, keyboard_body = self._create_card("KEY SPAM")
        self.keyboard_key = QLineEdit("e")
        self.keyboard_key.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.keyboard_interval = QSpinBox()
        self.keyboard_interval.setRange(10, 5000)
        self.keyboard_interval.setValue(120)
        self.keyboard_interval.setSuffix(" ms")
        self.keyboard_hold = QSpinBox()
        self.keyboard_hold.setRange(0, 1000)
        self.keyboard_hold.setValue(0)
        self.keyboard_hold.setSuffix(" ms")
        self.keyboard_double = QCheckBox("Double tap")
        keyboard_form = QFormLayout()
        keyboard_form.addRow("Key", self.keyboard_key)
        keyboard_form.addRow("Interval", self.keyboard_interval)
        keyboard_form.addRow("Hold", self.keyboard_hold)
        keyboard_body.addLayout(keyboard_form)
        keyboard_body.addWidget(self.keyboard_double)

        movement_card, movement_body = self._create_card("MOVEMENT")
        self.bunny_key = QLineEdit("space")
        self.bunny_interval = QSpinBox()
        self.bunny_interval.setRange(10, 2500)
        self.bunny_interval.setValue(60)
        self.bunny_interval.setSuffix(" ms")
        self.bunny_burst = QSpinBox()
        self.bunny_burst.setRange(1, 5)
        self.bunny_burst.setValue(1)
        self.snap_key = QLineEdit("q")
        self.snap_burst = QSpinBox()
        self.snap_burst.setRange(1, 40)
        self.snap_burst.setValue(4)
        self.snap_cycle = QSpinBox()
        self.snap_cycle.setRange(50, 5000)
        self.snap_cycle.setValue(500)
        self.snap_cycle.setSuffix(" ms")
        self.snap_tap = QSpinBox()
        self.snap_tap.setRange(5, 500)
        self.snap_tap.setValue(20)
        self.snap_tap.setSuffix(" ms")
        movement_form = QFormLayout()
        movement_form.addRow("Bunny key", self.bunny_key)
        movement_form.addRow("Bunny interval", self.bunny_interval)
        movement_form.addRow("Bunny burst", self.bunny_burst)
        movement_form.addRow("Snap key", self.snap_key)
        movement_form.addRow("Snap burst", self.snap_burst)
        movement_form.addRow("Snap cycle", self.snap_cycle)
        movement_form.addRow("Snap tap", self.snap_tap)
        movement_body.addLayout(movement_form)

        strafe_card, strafe_body = self._create_card("STRAFE / RAPID / CROUCH")
        self.strafe_left = QLineEdit("a")
        self.strafe_right = QLineEdit("d")
        self.strafe_interval = QSpinBox()
        self.strafe_interval.setRange(10, 2000)
        self.strafe_interval.setValue(80)
        self.strafe_interval.setSuffix(" ms")
        self.strafe_hold = QSpinBox()
        self.strafe_hold.setRange(0, 500)
        self.strafe_hold.setValue(0)
        self.strafe_hold.setSuffix(" ms")
        self.rapid_button = QComboBox()
        self.rapid_button.addItem("Left", "left")
        self.rapid_button.addItem("Right", "right")
        self.rapid_button.addItem("Middle", "middle")
        self.rapid_interval = QSpinBox()
        self.rapid_interval.setRange(10, 2000)
        self.rapid_interval.setValue(45)
        self.rapid_interval.setSuffix(" ms")
        self.rapid_shots = QSpinBox()
        self.rapid_shots.setRange(1, 12)
        self.rapid_shots.setValue(2)
        self.crouch_key = QLineEdit("ctrl")
        self.crouch_interval = QSpinBox()
        self.crouch_interval.setRange(10, 2000)
        self.crouch_interval.setValue(100)
        self.crouch_interval.setSuffix(" ms")
        strafe_form = QFormLayout()
        strafe_form.addRow("Strafe left", self.strafe_left)
        strafe_form.addRow("Strafe right", self.strafe_right)
        strafe_form.addRow("Strafe interval", self.strafe_interval)
        strafe_form.addRow("Strafe hold", self.strafe_hold)
        strafe_form.addRow("Rapid button", self.rapid_button)
        strafe_form.addRow("Rapid interval", self.rapid_interval)
        strafe_form.addRow("Rapid shots", self.rapid_shots)
        strafe_form.addRow("Crouch key", self.crouch_key)
        strafe_form.addRow("Crouch interval", self.crouch_interval)
        strafe_body.addLayout(strafe_form)

        advanced_card, advanced_body = self._create_card("ANTI AFK + SEQUENCE + PROFILE")
        self.afk_pattern = QLineEdit("w,a,s,d,space")
        self.afk_step = QSpinBox()
        self.afk_step.setRange(100, 10000)
        self.afk_step.setValue(800)
        self.afk_step.setSuffix(" ms")
        self.afk_hold = QSpinBox()
        self.afk_hold.setRange(0, 1500)
        self.afk_hold.setValue(60)
        self.afk_hold.setSuffix(" ms")
        self.sequence_text = QLineEdit("q,e,r")
        self.sequence_step = QSpinBox()
        self.sequence_step.setRange(20, 3000)
        self.sequence_step.setValue(140)
        self.sequence_step.setSuffix(" ms")
        self.sequence_hold = QSpinBox()
        self.sequence_hold.setRange(0, 1000)
        self.sequence_hold.setValue(0)
        self.sequence_hold.setSuffix(" ms")
        self.profile_name = QLineEdit("default")
        self.save_profile = QPushButton("Save profile")
        self.load_profile = QPushButton("Load profile")
        profile_row = QHBoxLayout()
        profile_row.addWidget(self.save_profile)
        profile_row.addWidget(self.load_profile)
        advanced_form = QFormLayout()
        advanced_form.addRow("AFK pattern", self.afk_pattern)
        advanced_form.addRow("AFK step", self.afk_step)
        advanced_form.addRow("AFK hold", self.afk_hold)
        advanced_form.addRow("Sequence", self.sequence_text)
        advanced_form.addRow("Sequence step", self.sequence_step)
        advanced_form.addRow("Sequence hold", self.sequence_hold)
        advanced_form.addRow("Profile", self.profile_name)
        advanced_body.addLayout(advanced_form)
        advanced_body.addLayout(profile_row)

        grid.addWidget(mouse_card, 0, 0)
        grid.addWidget(keyboard_card, 0, 1)
        grid.addWidget(movement_card, 1, 0)
        grid.addWidget(strafe_card, 1, 1)
        grid.addWidget(advanced_card, 2, 0, 1, 2)

        content.addWidget(heading)
        content.addWidget(grid_widget)
        content.addStretch(1)

        scroll.setWidget(container)
        tab_layout.addWidget(scroll)
        return tab

    def _build_overlay_tab(self) -> QWidget:
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        card, body = self._create_card("OVERLAY SETTINGS")

        self.overlay_enabled = QCheckBox("Enable overlay")
        self.overlay_enabled.setChecked(True)
        self.overlay_active_only = QCheckBox("Show only active modules")
        self.overlay_active_only.setChecked(False)

        self.overlay_opacity = QSlider(Qt.Orientation.Horizontal)
        self.overlay_opacity.setRange(35, 100)
        self.overlay_opacity.setValue(88)
        self.overlay_opacity_value = QLabel("88%")
        opacity_row = QWidget()
        opacity_layout = QHBoxLayout(opacity_row)
        opacity_layout.setContentsMargins(0, 0, 0, 0)
        opacity_layout.addWidget(self.overlay_opacity, 1)
        opacity_layout.addWidget(self.overlay_opacity_value)

        self.overlay_x = QSpinBox()
        self.overlay_x.setRange(0, 6000)
        self.overlay_x.setValue(30)
        self.overlay_y = QSpinBox()
        self.overlay_y.setRange(0, 4000)
        self.overlay_y.setValue(90)
        self.overlay_width = QSpinBox()
        self.overlay_width.setRange(260, 820)
        self.overlay_width.setValue(350)
        self.overlay_height = QSpinBox()
        self.overlay_height.setRange(170, 820)
        self.overlay_height.setValue(290)
        self.overlay_font = QSpinBox()
        self.overlay_font.setRange(10, 18)
        self.overlay_font.setValue(12)

        overlay_form = QFormLayout()
        overlay_form.addRow("Opacity", opacity_row)
        overlay_form.addRow("Position X", self.overlay_x)
        overlay_form.addRow("Position Y", self.overlay_y)
        overlay_form.addRow("Width", self.overlay_width)
        overlay_form.addRow("Height", self.overlay_height)
        overlay_form.addRow("Font", self.overlay_font)

        note = QLabel("Overlay is optimized for windowed/borderless modes and updates module states live.")
        note.setObjectName("overlayNote")
        note.setWordWrap(True)

        body.addWidget(self.overlay_enabled)
        body.addWidget(self.overlay_active_only)
        body.addLayout(overlay_form)
        body.addWidget(note)

        tab_layout.addWidget(card)
        tab_layout.addStretch(1)
        return tab

    def _create_card(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")

        body = QVBoxLayout()
        body.setSpacing(8)

        layout.addWidget(title_label)
        layout.addLayout(body)
        return card, body

    def _wire_signals(self) -> None:
        self.about_button.clicked.connect(self._show_about)
        self.tabs.currentChanged.connect(self._animate_tab)
        self.tabs.currentChanged.connect(self._update_page_name)

        for row in self.module_rows.values():
            row.toggled.connect(self._on_module_toggled)
            row.hotkeyChanged.connect(lambda _a, _b: self._push_settings_to_engine())

        self.mouse_button.currentIndexChanged.connect(self._push_settings_to_engine)
        self.mouse_cps.valueChanged.connect(self._on_mouse_cps_changed)
        self.mouse_clicks.valueChanged.connect(self._push_settings_to_engine)
        self.mouse_variation.valueChanged.connect(self._on_mouse_variation_changed)
        self.mouse_jitter.toggled.connect(self._push_settings_to_engine)

        self.keyboard_key.textChanged.connect(self._push_settings_to_engine)
        self.keyboard_interval.valueChanged.connect(self._push_settings_to_engine)
        self.keyboard_hold.valueChanged.connect(self._push_settings_to_engine)
        self.keyboard_double.toggled.connect(self._push_settings_to_engine)

        self.bunny_key.textChanged.connect(self._push_settings_to_engine)
        self.bunny_interval.valueChanged.connect(self._push_settings_to_engine)
        self.bunny_burst.valueChanged.connect(self._push_settings_to_engine)
        self.snap_key.textChanged.connect(self._push_settings_to_engine)
        self.snap_burst.valueChanged.connect(self._push_settings_to_engine)
        self.snap_cycle.valueChanged.connect(self._push_settings_to_engine)
        self.snap_tap.valueChanged.connect(self._push_settings_to_engine)

        self.strafe_left.textChanged.connect(self._push_settings_to_engine)
        self.strafe_right.textChanged.connect(self._push_settings_to_engine)
        self.strafe_interval.valueChanged.connect(self._push_settings_to_engine)
        self.strafe_hold.valueChanged.connect(self._push_settings_to_engine)
        self.rapid_button.currentIndexChanged.connect(self._push_settings_to_engine)
        self.rapid_interval.valueChanged.connect(self._push_settings_to_engine)
        self.rapid_shots.valueChanged.connect(self._push_settings_to_engine)
        self.crouch_key.textChanged.connect(self._push_settings_to_engine)
        self.crouch_interval.valueChanged.connect(self._push_settings_to_engine)

        self.afk_pattern.textChanged.connect(self._push_settings_to_engine)
        self.afk_step.valueChanged.connect(self._push_settings_to_engine)
        self.afk_hold.valueChanged.connect(self._push_settings_to_engine)
        self.sequence_text.textChanged.connect(self._push_settings_to_engine)
        self.sequence_step.valueChanged.connect(self._push_settings_to_engine)
        self.sequence_hold.valueChanged.connect(self._push_settings_to_engine)

        self.overlay_enabled.toggled.connect(self._apply_overlay_settings)
        self.overlay_active_only.toggled.connect(self._apply_overlay_settings)
        self.overlay_opacity.valueChanged.connect(self._on_overlay_opacity_changed)
        self.overlay_x.valueChanged.connect(self._apply_overlay_settings)
        self.overlay_y.valueChanged.connect(self._apply_overlay_settings)
        self.overlay_width.valueChanged.connect(self._apply_overlay_settings)
        self.overlay_height.valueChanged.connect(self._apply_overlay_settings)
        self.overlay_font.valueChanged.connect(self._apply_overlay_settings)

        self.save_profile.clicked.connect(self._save_profile)
        self.load_profile.clicked.connect(self._load_profile)

        self._on_mouse_cps_changed(self.mouse_cps.value())
        self._on_mouse_variation_changed(self.mouse_variation.value())
        self._on_overlay_opacity_changed(self.overlay_opacity.value())

    def _update_page_name(self, index: int) -> None:
        mapping = {0: "World", 1: "Config", 2: "Overlay"}
        self.page_name.setText(mapping.get(index, "Panel"))

    def _on_module_toggled(self, feature: str, enabled: bool) -> None:
        self.engine.set_feature(feature, enabled)
        self._refresh_live_state()

    def _push_settings_to_engine(self) -> None:
        self.engine.update_mouse_settings(
            button=self.mouse_button.currentData(),
            cps=self.mouse_cps.value(),
            jitter=self.mouse_jitter.isChecked(),
            clicks_per_cycle=self.mouse_clicks.value(),
            variation_pct=self.mouse_variation.value(),
        )
        self.engine.update_keyboard_settings(
            key_name=self.keyboard_key.text(),
            interval_ms=self.keyboard_interval.value(),
            hold_ms=self.keyboard_hold.value(),
            double_tap=self.keyboard_double.isChecked(),
        )
        self.engine.update_bunnyhop_settings(
            key_name=self.bunny_key.text(),
            interval_ms=self.bunny_interval.value(),
            burst_count=self.bunny_burst.value(),
        )
        self.engine.update_snap_settings(
            key_name=self.snap_key.text(),
            burst_count=self.snap_burst.value(),
            cycle_ms=self.snap_cycle.value(),
            tap_interval_ms=self.snap_tap.value(),
        )
        self.engine.update_strafe_settings(
            interval_ms=self.strafe_interval.value(),
            left_key=self.strafe_left.text(),
            right_key=self.strafe_right.text(),
            hold_ms=self.strafe_hold.value(),
        )
        self.engine.update_rapidfire_settings(
            button=self.rapid_button.currentData(),
            interval_ms=self.rapid_interval.value(),
            shots_per_cycle=self.rapid_shots.value(),
        )
        self.engine.update_crouch_settings(
            key_name=self.crouch_key.text(),
            interval_ms=self.crouch_interval.value(),
        )
        self.engine.update_anti_afk_settings(
            pattern=self.afk_pattern.text(),
            step_ms=self.afk_step.value(),
            hold_ms=self.afk_hold.value(),
        )
        self.engine.update_sequence_settings(
            sequence_text=self.sequence_text.text(),
            step_ms=self.sequence_step.value(),
            hold_ms=self.sequence_hold.value(),
        )

        self.engine.update_hotkeys(
            mouse_hotkey=self.module_rows["mouse"].hotkey_value(),
            keyboard_hotkey=self.module_rows["keyboard"].hotkey_value(),
            bunnyhop_hotkey=self.module_rows["bunnyhop"].hotkey_value(),
            snap_hotkey=self.module_rows["snap"].hotkey_value(),
            strafe_hotkey=self.module_rows["strafe"].hotkey_value(),
            rapidfire_hotkey=self.module_rows["rapidfire"].hotkey_value(),
            crouch_hotkey=self.module_rows["crouch"].hotkey_value(),
            anti_afk_hotkey=self.module_rows["anti_afk"].hotkey_value(),
            sequence_hotkey=self.module_rows["sequence"].hotkey_value(),
        )

    def _refresh_live_state(self) -> None:
        status = self.engine.get_status()
        active_titles: list[str] = []

        for feature_id, title, _, _ in FEATURE_DEFS:
            enabled = bool(status.get(f"{feature_id}_enabled", False))
            hotkey = str(status.get(f"{feature_id}_hotkey", ""))
            row = self.module_rows[feature_id]
            row.set_active(enabled)
            row.set_hotkey(hotkey)
            if enabled:
                active_titles.append(title)

        if active_titles:
            self.global_status.setText("Active: " + ", ".join(active_titles))
        else:
            self.global_status.setText("No active modules")

        self.overlay.update_status(status)
        self._apply_overlay_settings()

    def _apply_overlay_settings(self) -> None:
        self.overlay.set_overlay_options(
            enabled=self.overlay_enabled.isChecked(),
            opacity=self.overlay_opacity.value() / 100.0,
            pos_x=self.overlay_x.value(),
            pos_y=self.overlay_y.value(),
            width=self.overlay_width.value(),
            height=self.overlay_height.value(),
            font_size=self.overlay_font.value(),
            show_only_active=self.overlay_active_only.isChecked(),
        )

    def _on_mouse_cps_changed(self, value: int) -> None:
        self.mouse_cps_value.setText(f"{value} CPS")
        self._push_settings_to_engine()

    def _on_mouse_variation_changed(self, value: int) -> None:
        self.mouse_variation_value.setText(f"{value}%")
        self._push_settings_to_engine()

    def _on_overlay_opacity_changed(self, value: int) -> None:
        self.overlay_opacity_value.setText(f"{value}%")
        self._apply_overlay_settings()

    def _profile_path(self) -> Path:
        name = self.profile_name.text().strip()
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_") or "default"
        root = Path(__file__).resolve().parent.parent
        profile_dir = root / "profiles"
        profile_dir.mkdir(parents=True, exist_ok=True)
        return profile_dir / f"{safe}.json"

    def _save_profile(self) -> None:
        data = {
            "hotkeys": {feature_id: self.module_rows[feature_id].hotkey_value() for feature_id, _, _, _ in FEATURE_DEFS},
            "enabled": {feature_id: self.module_rows[feature_id].is_active() for feature_id, _, _, _ in FEATURE_DEFS},
            "mouse": {
                "button": self.mouse_button.currentData(),
                "cps": self.mouse_cps.value(),
                "clicks": self.mouse_clicks.value(),
                "variation": self.mouse_variation.value(),
                "jitter": self.mouse_jitter.isChecked(),
            },
            "keyboard": {
                "key": self.keyboard_key.text(),
                "interval": self.keyboard_interval.value(),
                "hold": self.keyboard_hold.value(),
                "double": self.keyboard_double.isChecked(),
            },
            "movement": {
                "bunny_key": self.bunny_key.text(),
                "bunny_interval": self.bunny_interval.value(),
                "bunny_burst": self.bunny_burst.value(),
                "snap_key": self.snap_key.text(),
                "snap_burst": self.snap_burst.value(),
                "snap_cycle": self.snap_cycle.value(),
                "snap_tap": self.snap_tap.value(),
            },
            "combat_movement": {
                "strafe_left": self.strafe_left.text(),
                "strafe_right": self.strafe_right.text(),
                "strafe_interval": self.strafe_interval.value(),
                "strafe_hold": self.strafe_hold.value(),
                "rapid_button": self.rapid_button.currentData(),
                "rapid_interval": self.rapid_interval.value(),
                "rapid_shots": self.rapid_shots.value(),
                "crouch_key": self.crouch_key.text(),
                "crouch_interval": self.crouch_interval.value(),
            },
            "advanced": {
                "afk_pattern": self.afk_pattern.text(),
                "afk_step": self.afk_step.value(),
                "afk_hold": self.afk_hold.value(),
                "sequence_text": self.sequence_text.text(),
                "sequence_step": self.sequence_step.value(),
                "sequence_hold": self.sequence_hold.value(),
            },
            "overlay": {
                "enabled": self.overlay_enabled.isChecked(),
                "active_only": self.overlay_active_only.isChecked(),
                "opacity": self.overlay_opacity.value(),
                "x": self.overlay_x.value(),
                "y": self.overlay_y.value(),
                "width": self.overlay_width.value(),
                "height": self.overlay_height.value(),
                "font": self.overlay_font.value(),
            },
        }
        self._profile_path().write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.global_status.setText(f"Profile saved: {self._profile_path().name}")

    def _load_profile(self) -> None:
        path = self._profile_path()
        if not path.exists():
            self.global_status.setText(f"Profile not found: {path.name}")
            return

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self.global_status.setText(f"Profile read failed: {path.name}")
            return

        hotkeys = data.get("hotkeys", {})
        enabled = data.get("enabled", {})

        for feature_id, _, _, _ in FEATURE_DEFS:
            if feature_id in hotkeys:
                self.module_rows[feature_id].set_hotkey(str(hotkeys[feature_id]))
            self.engine.set_feature(feature_id, bool(enabled.get(feature_id, False)))

        mouse_data = data.get("mouse", {})
        self._set_combo_value(self.mouse_button, mouse_data.get("button"))
        self.mouse_cps.setValue(int(mouse_data.get("cps", self.mouse_cps.value())))
        self.mouse_clicks.setValue(int(mouse_data.get("clicks", self.mouse_clicks.value())))
        self.mouse_variation.setValue(int(mouse_data.get("variation", self.mouse_variation.value())))
        self.mouse_jitter.setChecked(bool(mouse_data.get("jitter", self.mouse_jitter.isChecked())))

        keyboard_data = data.get("keyboard", {})
        self.keyboard_key.setText(str(keyboard_data.get("key", self.keyboard_key.text())))
        self.keyboard_interval.setValue(int(keyboard_data.get("interval", self.keyboard_interval.value())))
        self.keyboard_hold.setValue(int(keyboard_data.get("hold", self.keyboard_hold.value())))
        self.keyboard_double.setChecked(bool(keyboard_data.get("double", self.keyboard_double.isChecked())))

        movement_data = data.get("movement", {})
        self.bunny_key.setText(str(movement_data.get("bunny_key", self.bunny_key.text())))
        self.bunny_interval.setValue(int(movement_data.get("bunny_interval", self.bunny_interval.value())))
        self.bunny_burst.setValue(int(movement_data.get("bunny_burst", self.bunny_burst.value())))
        self.snap_key.setText(str(movement_data.get("snap_key", self.snap_key.text())))
        self.snap_burst.setValue(int(movement_data.get("snap_burst", self.snap_burst.value())))
        self.snap_cycle.setValue(int(movement_data.get("snap_cycle", self.snap_cycle.value())))
        self.snap_tap.setValue(int(movement_data.get("snap_tap", self.snap_tap.value())))

        combat_data = data.get("combat_movement", {})
        self.strafe_left.setText(str(combat_data.get("strafe_left", self.strafe_left.text())))
        self.strafe_right.setText(str(combat_data.get("strafe_right", self.strafe_right.text())))
        self.strafe_interval.setValue(int(combat_data.get("strafe_interval", self.strafe_interval.value())))
        self.strafe_hold.setValue(int(combat_data.get("strafe_hold", self.strafe_hold.value())))
        self._set_combo_value(self.rapid_button, combat_data.get("rapid_button"))
        self.rapid_interval.setValue(int(combat_data.get("rapid_interval", self.rapid_interval.value())))
        self.rapid_shots.setValue(int(combat_data.get("rapid_shots", self.rapid_shots.value())))
        self.crouch_key.setText(str(combat_data.get("crouch_key", self.crouch_key.text())))
        self.crouch_interval.setValue(int(combat_data.get("crouch_interval", self.crouch_interval.value())))

        advanced_data = data.get("advanced", {})
        self.afk_pattern.setText(str(advanced_data.get("afk_pattern", self.afk_pattern.text())))
        self.afk_step.setValue(int(advanced_data.get("afk_step", self.afk_step.value())))
        self.afk_hold.setValue(int(advanced_data.get("afk_hold", self.afk_hold.value())))
        self.sequence_text.setText(str(advanced_data.get("sequence_text", self.sequence_text.text())))
        self.sequence_step.setValue(int(advanced_data.get("sequence_step", self.sequence_step.value())))
        self.sequence_hold.setValue(int(advanced_data.get("sequence_hold", self.sequence_hold.value())))

        overlay_data = data.get("overlay", {})
        self.overlay_enabled.setChecked(bool(overlay_data.get("enabled", self.overlay_enabled.isChecked())))
        self.overlay_active_only.setChecked(bool(overlay_data.get("active_only", self.overlay_active_only.isChecked())))
        self.overlay_opacity.setValue(int(overlay_data.get("opacity", self.overlay_opacity.value())))
        self.overlay_x.setValue(int(overlay_data.get("x", self.overlay_x.value())))
        self.overlay_y.setValue(int(overlay_data.get("y", self.overlay_y.value())))
        self.overlay_width.setValue(int(overlay_data.get("width", self.overlay_width.value())))
        self.overlay_height.setValue(int(overlay_data.get("height", self.overlay_height.value())))
        self.overlay_font.setValue(int(overlay_data.get("font", self.overlay_font.value())))

        self._push_settings_to_engine()
        self._refresh_live_state()
        self.global_status.setText(f"Profile loaded: {path.name}")

    @staticmethod
    def _set_combo_value(combo: QComboBox, value) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _animate_tab(self, _: int) -> None:
        widget = self.tabs.currentWidget()
        if widget is None:
            return

        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)

        self._tab_anim = QPropertyAnimation(effect, b"opacity", self)
        self._tab_anim.setDuration(210)
        self._tab_anim.setStartValue(0.2)
        self._tab_anim.setEndValue(1.0)
        self._tab_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _clear() -> None:
            widget.setGraphicsEffect(None)

        self._tab_anim.finished.connect(_clear)
        self._tab_anim.start()

    def _run_startup_animation(self) -> None:
        self._startup_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._startup_anim.setDuration(420)
        self._startup_anim.setStartValue(0.0)
        self._startup_anim.setEndValue(1.0)
        self._startup_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._startup_anim.start()

    def _show_about(self) -> None:
        dialog = AboutDialog(self)
        dialog.exec()

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            #root {
                background: qradialgradient(cx:0.25, cy:0.0, radius:1.3, stop:0 #111624, stop:0.65 #080b13, stop:1 #040509);
            }
            #header, #footer {
                background: rgba(11, 15, 24, 226);
                border: 1px solid rgba(255, 255, 255, 16);
                border-radius: 12px;
            }
            #appTitle {
                color: #edf3ff;
                font: 700 25px "Segoe UI";
            }
            #appSubtitle {
                color: #6f81a4;
                font: 400 11px "Consolas";
            }
            #pageName {
                color: #e6efff;
                background: rgba(27, 50, 107, 195);
                border: 1px solid rgba(139, 171, 246, 120);
                border-radius: 10px;
                padding: 6px 12px;
                font: 700 11px "Consolas";
            }
            #tabs::pane {
                border: 0;
                background: transparent;
            }
            #tabs QTabBar::tab {
                border: 1px solid rgba(255, 255, 255, 18);
                border-radius: 8px;
                background: rgba(12, 16, 24, 220);
                color: #7182a2;
                padding: 8px 16px;
                margin-right: 6px;
                min-width: 84px;
                font: 700 10px "Consolas";
            }
            #tabs QTabBar::tab:selected {
                background: #1f56de;
                color: #eef4ff;
                border-color: rgba(151, 181, 255, 155);
            }
            #sectionHeading {
                color: #e3ebff;
                font: 700 16px "Segoe UI";
            }
            #sectionHint {
                color: #7f93b6;
                font: 400 11px "Segoe UI";
            }
            #moduleRow {
                background: rgba(14, 19, 30, 225);
                border: 1px solid rgba(255, 255, 255, 18);
                border-radius: 10px;
            }
            #moduleRow[active="true"] {
                background: rgba(25, 79, 214, 225);
                border-color: rgba(151, 182, 255, 170);
            }
            #moduleTitle {
                color: #ebf2ff;
                font: 700 12px "Consolas";
            }
            #moduleSubtitle {
                color: #8ea2c5;
                font: 400 10px "Segoe UI";
            }
            #moduleRow[active="true"] #moduleSubtitle {
                color: #d7e5ff;
            }
            #bindLabel {
                color: #a2b3d0;
                font: 700 10px "Consolas";
                border: 1px solid rgba(255, 255, 255, 26);
                border-radius: 5px;
                padding: 2px 7px;
            }
            #hotkeyEdit {
                background: rgba(8, 11, 18, 220);
                border: 1px solid rgba(255, 255, 255, 28);
                border-radius: 7px;
                color: #e2edff;
                padding: 3px;
                font: 700 11px "Consolas";
            }
            #stateLabel {
                color: #9badcc;
                font: 700 10px "Consolas";
                min-width: 24px;
                qproperty-alignment: AlignCenter;
            }
            #moduleRow[active="true"] #stateLabel {
                color: #eff5ff;
            }
            #toggleBox::indicator {
                width: 34px;
                height: 18px;
                border-radius: 9px;
                border: 1px solid rgba(255, 255, 255, 30);
                background: rgba(60, 71, 95, 220);
            }
            #toggleBox::indicator:checked {
                background: #1a56ff;
                border-color: rgba(148, 181, 255, 180);
            }
            #card {
                background: rgba(14, 18, 29, 225);
                border: 1px solid rgba(255, 255, 255, 16);
                border-radius: 12px;
            }
            #cardTitle {
                color: #dbe8ff;
                font: 700 12px "Consolas";
            }
            QLineEdit, QComboBox, QSpinBox {
                border: 1px solid rgba(255, 255, 255, 24);
                border-radius: 7px;
                background: rgba(8, 11, 17, 220);
                color: #d7e6ff;
                padding: 6px 9px;
                min-height: 18px;
                font: 500 11px "Segoe UI";
            }
            QComboBox::drop-down, QSpinBox::up-button, QSpinBox::down-button {
                border: 0;
                width: 16px;
            }
            QCheckBox {
                color: #a8bad8;
                font: 500 11px "Segoe UI";
                spacing: 6px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid rgba(255, 255, 255, 30);
                border-radius: 4px;
                background: rgba(8, 11, 18, 220);
            }
            QCheckBox::indicator:checked {
                background: #2257dd;
                border-color: rgba(146, 179, 250, 165);
            }
            QSlider::groove:horizontal {
                background: rgba(63, 77, 108, 170);
                height: 5px;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #2e64ea;
                width: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
            QPushButton {
                border: 1px solid rgba(255, 255, 255, 23);
                border-radius: 8px;
                background: rgba(19, 24, 35, 225);
                color: #d8e7ff;
                padding: 6px 10px;
                font: 600 11px "Segoe UI";
            }
            QPushButton:hover {
                border-color: rgba(139, 172, 245, 130);
                background: rgba(29, 41, 68, 230);
            }
            #globalStatus {
                color: #89a2c8;
                font: 500 11px "Segoe UI";
            }
            #aboutButton {
                border-radius: 15px;
                padding: 0;
                color: #f2f6ff;
                background: #1f4ec8;
                font: 700 14px "Consolas";
            }
            #aboutButton:hover {
                background: #3263e3;
            }
            #overlayNote {
                color: #7b93b8;
                font: 400 11px "Segoe UI";
            }
            #aboutTitle {
                color: #dbe9ff;
                font: 700 18px "Segoe UI";
            }
            QDialog {
                background: #0a0e16;
            }
            QDialog QLabel {
                color: #adc2e7;
            }
            """
        )

    def closeEvent(self, event) -> None:
        self._timer.stop()
        self.overlay.hide()
        self.overlay.close()
        self.engine.stop()
        super().closeEvent(event)


def run() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
