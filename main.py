import sys
from pathlib import Path
from PySide6.QtCore import QEvent, Qt, QUrl, QObject
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QSizePolicy, QWidget

WHITE_NOTES = ["C", "D", "E", "F", "G", "A", "B"]
# Position de la touche noire en index de touche blanche à sa gauche (0 = après C, 1 = après D, etc.)
BLACK_OFFSETS = {
    "C#": 0,
    "D#": 1,
    "F#": 3,
    "G#": 4,
    "A#": 5,
}

# Association touches clavier PC (AZERTY) -> notes avec '#'
KEY_BINDINGS = {
    Qt.Key.Key_Q: "C4",
    Qt.Key.Key_Z: "C#4",
    Qt.Key.Key_S: "D4",
    Qt.Key.Key_E: "D#4",
    Qt.Key.Key_D: "E4",
    Qt.Key.Key_F: "F4",
    Qt.Key.Key_T: "F#4",
    Qt.Key.Key_G: "G4",
    Qt.Key.Key_Y: "G#4",
    Qt.Key.Key_H: "A4",
    Qt.Key.Key_U: "A#4",
    Qt.Key.Key_J: "B4",
    Qt.Key.Key_K: "C5",
    Qt.Key.Key_O: "C#5",
    Qt.Key.Key_L: "D5",
    Qt.Key.Key_P: "D#5",
    Qt.Key.Key_M: "E5",
}


class PianoBoard(QWidget):
    """Widget gérant le placement proportionnel des touches blanches et noires."""

    def __init__(self, parent: QWidget, start_octave: int = 4, num_octaves: int = 3, on_play=None):
        super().__init__(parent)
        self.start_octave = start_octave
        self.num_octaves = num_octaves
        self.on_play = on_play
        self.white_buttons: list[tuple[str, QPushButton]] = []
        self.black_buttons: list[tuple[str, int, QPushButton]] = []
        self.buttons_by_note: dict[str, QPushButton] = {}
        self._build_keys()

    def _build_keys(self) -> None:
        # 1. Créer d'abord toutes les touches blanches
        for oct_idx in range(self.num_octaves):
            octave = self.start_octave + oct_idx
            for note in WHITE_NOTES:
                note_name = f"{note}{octave}"
                btn = QPushButton(note_name, self)
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                btn.setStyleSheet(
                    "QPushButton { background-color: #ffffff; color: #333; "
                    "border: 1px solid #888; border-bottom-left-radius: 4px; "
                    "border-bottom-right-radius: 4px; text-align: bottom; padding-bottom: 8px; }"
                    "QPushButton:pressed, QPushButton[active='true'] { background-color: #d0e4ff; }"
                )
                btn.pressed.connect(lambda n=note_name: self._trigger(n))
                self.white_buttons.append((note_name, btn))
                self.buttons_by_note[note_name] = btn

        # 2. Créer ensuite les touches noires au-dessus (raise_)
        for oct_idx in range(self.num_octaves):
            octave = self.start_octave + oct_idx
            base_white_index = oct_idx * 7
            for note_prefix, offset in BLACK_OFFSETS.items():
                note_name = f"{note_prefix}{octave}"
                btn = QPushButton("", self)
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                btn.setStyleSheet(
                    "QPushButton { background-color: #1e1e1e; border: 1px solid #000; "
                    "border-bottom-left-radius: 3px; border-bottom-right-radius: 3px; }"
                    "QPushButton:pressed, QPushButton[active='true'] { background-color: #4a7ebb; }"
                )
                btn.pressed.connect(lambda n=note_name: self._trigger(n))
                btn.raise_()
                self.black_buttons.append((note_name, base_white_index + offset, btn))
                self.buttons_by_note[note_name] = btn

    def eventFilter(self, watched, event) -> bool:
        if watched == self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.setGeometry(0, 0, watched.width(), watched.height())
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        total_whites = len(self.white_buttons)
        if total_whites == 0:
            return

        w = self.width()
        h = self.height()
        white_w = w / total_whites
        black_w = white_w * 0.62
        black_h = h * 0.62

        for idx, (_, btn) in enumerate(self.white_buttons):
            x = round(idx * white_w)
            next_x = round((idx + 1) * white_w)
            btn.setGeometry(x, 0, next_x - x, h)

        for _, left_white_idx, btn in self.black_buttons:
            center_x = (left_white_idx + 1) * white_w
            btn.setGeometry(round(center_x - black_w / 2), 0, round(black_w), round(black_h))
            btn.raise_()

    def _trigger(self, note_name: str) -> None:
        if self.on_play:
            self.on_play(note_name)

    def set_key_visual_active(self, note_name: str, active: bool) -> None:
        btn = self.buttons_by_note.get(note_name)
        if btn:
            btn.setProperty("active", active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


class PianoApp(QObject):
    def __init__(self, ui_path: str = "piano.ui", sounds_dir: str = "files/generated_notes"):
        super().__init__()
        loader = QUiLoader()
        self.window = loader.load(ui_path, None)
        if self.window is None:
            raise RuntimeError(f"Impossible de charger {ui_path}")

        self.window.setWindowTitle("Clavier Piano - Xylophone 3 Octaves")
        self.window.resize(1100, 320)

        self.note_label: QLabel | None = self.window.findChild(QLabel, "noteLabel")
        container: QWidget | None = self.window.findChild(QWidget, "pianoContainer")
        if container is None:
            raise RuntimeError("Le widget 'pianoContainer' est introuvable dans piano.ui")

        # Charger les .wav depuis files/generated_notes/ en conservant '#' dans le nom
        self.sounds: dict[str, QSoundEffect] = {}
        self._load_sounds(sounds_dir)

        # Remplir le conteneur avec notre clavier interactif et suivre ses redimensionnements
        self.board = PianoBoard(
            container, start_octave=4, num_octaves=3, on_play=self.play_note
        )
        self.board.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.board.setGeometry(0, 0, container.width(), container.height())
        container.installEventFilter(self.board)

        # Intercepter les touches clavier sur la fenêtre principale et nettoyer à la fermeture
        self.window.installEventFilter(self)
        self._orig_close_event = self.window.closeEvent
        self.window.closeEvent = self._on_window_close

    def _on_window_close(self, event) -> None:
        app = QApplication.instance()
        if app is not None:
            try:
                app.removeEventFilter(self)
            except RuntimeError:
                pass
        try:
            self.window.removeEventFilter(self)
        except RuntimeError:
            pass
        if self._orig_close_event:
            self._orig_close_event(event)
        else:
            event.accept()

    def eventFilter(self, watched, event) -> bool:
        try:
            if event.type() == QEvent.Type.KeyPress:
                if not event.isAutoRepeat():
                    note_name = KEY_BINDINGS.get(event.key())
                    if note_name:
                        self.board.set_key_visual_active(note_name, True)
                        self.play_note(note_name)
                        return True
            elif event.type() == QEvent.Type.KeyRelease:
                if not event.isAutoRepeat():
                    note_name = KEY_BINDINGS.get(event.key())
                    if note_name:
                        self.board.set_key_visual_active(note_name, False)
                        return True
            return super().eventFilter(watched, event)
        except RuntimeError:
            return False

    def _load_sounds(self, sounds_dir: str) -> None:
        folder = Path(sounds_dir)
        if not folder.exists():
            print(f"Attention : dossier introuvable -> {folder.resolve()}")
            return

        for wav_file in sorted(folder.glob("*.wav")):
            note_name = wav_file.stem  # ex. "C#4" ou "C4"
            effect = QSoundEffect(self.window)
            effect.setSource(QUrl.fromLocalFile(str(wav_file.resolve())))
            effect.setVolume(0.9)
            self.sounds[note_name] = effect

    def play_note(self, note_name: str) -> None:
        if self.note_label:
            self.note_label.setText(f"Note jouée : {note_name}")
        effect = self.sounds.get(note_name)
        if effect:
            effect.stop()
            effect.play()
        else:
            print(f"Son non trouvé pour la note : {note_name}")

    def _on_key_press(self, event) -> None:
        if event.isAutoRepeat():
            return
        note_name = KEY_BINDINGS.get(event.key())
        if note_name:
            self.board.set_key_visual_active(note_name, True)
            self.play_note(note_name)

    def _on_key_release(self, event) -> None:
        if event.isAutoRepeat():
            return
        note_name = KEY_BINDINGS.get(event.key())
        if note_name:
            self.board.set_key_visual_active(note_name, False)

    def show(self) -> None:
        self.window.show()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    piano = PianoApp(ui_path="piano.ui", sounds_dir="files/generated_notes")
    piano.show()
    sys.exit(app.exec())