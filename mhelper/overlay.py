from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


FEATURE_ORDER = [
    ("mouse", "Mouse"),
    ("keyboard", "Keyboard"),
    ("bunnyhop", "BunnyHop"),
    ("snap", "SnapTap"),
    ("strafe", "Strafe"),
    ("rapidfire", "RapidFire"),
    ("crouch", "Crouch"),
    ("anti_afk", "AntiAFK"),
    ("sequence", "Sequence"),
]


class OverlayWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("MHelper Overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.panel = QFrame(self)
        self.panel.setObjectName("overlayPanel")

        self.title = QLabel("MHelper", self.panel)
        self.title.setObjectName("overlayTitle")

        self.status_label = QLabel("", self.panel)
        self.status_label.setObjectName("overlayStatus")
        self.status_label.setWordWrap(True)

        self.footer = QLabel("Live status / binds", self.panel)
        self.footer.setObjectName("overlayFooter")

        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(14, 12, 14, 12)
        panel_layout.setSpacing(8)
        panel_layout.addWidget(self.title)
        panel_layout.addWidget(self.status_label, 1)
        panel_layout.addWidget(self.footer)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.panel)

        self.resize(350, 290)
        self._enabled = True
        self._opacity = 0.88
        self._font_size = 12
        self._show_only_active = False
        self._last_status: dict = {}

        self.setStyleSheet(
            """
            QWidget {
                background: transparent;
            }
            #overlayPanel {
                background: rgba(8, 11, 18, 205);
                border: 1px solid rgba(141, 173, 243, 110);
                border-radius: 14px;
            }
            #overlayTitle {
                color: #edf3ff;
                font-size: 15px;
                font-weight: 700;
            }
            #overlayStatus {
                color: #cbd9ef;
                font-size: 12px;
            }
            #overlayFooter {
                color: #8197b7;
                font-size: 10px;
            }
            """
        )

    def set_overlay_options(
        self,
        enabled: bool,
        opacity: float,
        pos_x: int,
        pos_y: int,
        width: int,
        height: int,
        font_size: int,
        show_only_active: bool,
    ) -> None:
        self._enabled = bool(enabled)
        self._opacity = max(0.2, min(1.0, float(opacity)))
        self._font_size = max(10, min(18, int(font_size)))
        self._show_only_active = bool(show_only_active)

        self.resize(max(200, int(width)), max(140, int(height)))
        self.setWindowOpacity(self._opacity)
        self.move(int(pos_x), int(pos_y))

        self.status_label.setStyleSheet(f"color: #cbd9ef; font-size: {self._font_size}px;")

        self.update_status(self._last_status)

        if self._enabled:
            self.show()
            self.raise_()
        else:
            self.hide()

    def update_status(self, status: dict) -> None:
        self._last_status = status or {}
        if not self._last_status:
            self.status_label.setText("No status")
            return

        lines: list[str] = []
        for feature_id, label in FEATURE_ORDER:
            enabled = bool(self._last_status.get(f"{feature_id}_enabled", False))
            hotkey = str(self._last_status.get(f"{feature_id}_hotkey", "")).upper() or "-"
            if self._show_only_active and not enabled:
                continue
            state = "ON" if enabled else "OFF"
            lines.append(f"{label:<9} {state:<3}  [{hotkey}]")

        if not lines:
            lines = ["No active modules"]

        self.status_label.setText("\n".join(lines))
