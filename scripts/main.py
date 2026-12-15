import argparse
import sys
from pathlib import Path
import mido
from PySide6.QtCore import QEvent, QObject, QTimer, Qt, QUrl
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

# Racine du répertoire xylophone (parent de scripts/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILES_DIR = PROJECT_ROOT / "files"
DEFAULT_UI_PATH = DEFAULT_FILES_DIR / "piano.ui"
DEFAULT_INSTRUMENT = "xylo"

WHITE_NOTES = ["C", "D", "E", "F", "G", "A", "B"]
NOTES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Position de la touche noire en index de touche blanche à sa gauche (0 = après C, 1 = après D, etc.)
BLACK_OFFSETS = {
    "C#": 0,
    "D#": 1,
    "F#": 3,
    "G#": 4,
    "A#": 5,
}

# Association touches clavier PC (AZERTY) -> notes avec '#' (octaves 4 à 6)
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

MIN_MIDI_NOTE = 60  # C4
MAX_MIDI_NOTE = 95  # B6


def resolve_project_path(path_value: str | Path) -> Path:
    """Résout un chemin relatif par rapport à PROJECT_ROOT, ou conserve un chemin absolu."""
    p = Path(path_value)
    return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()


def resolve_instrument_sounds_dir(instrument: str) -> Path:
    """Retourne files/<instrument>/generated_notes depuis la racine du projet."""
    return (DEFAULT_FILES_DIR / instrument / "generated_notes").resolve()


def clamp_midi_to_range(midi_note: int, min_note: int = MIN_MIDI_NOTE, max_note: int = MAX_MIDI_NOTE) -> int:
    """Transpose par octaves (+/- 12 demi-tons) pour faire entrer la note dans [min_note, max_note]."""
    note = midi_note
    while note < min_note:
        note += 12
    while note > max_note:
        note -= 12
    return note


def midi_to_note_name(midi_note: int) -> str:
    clamped = clamp_midi_to_range(midi_note)
    octave = (clamped // 12) - 1
    pitch = NOTES_SHARP[clamped % 12]
    return f"{pitch}{octave}"


def extract_midi_events(midi_path: str | Path) -> list[tuple[float, str, float]]:
    """Retourne une liste triée de (temps_debut_s, nom_note, duree_s)."""
    mid = mido.MidiFile(str(midi_path))
    tempo = 500_000  # 120 BPM par défaut
    elapsed = 0.0
    active_starts: dict[int, float] = {}
    events: list[tuple[float, str, float]] = []

    for msg in mido.merge_tracks(mid.tracks):
        elapsed += mido.tick2second(msg.time, mid.ticks_per_beat, tempo)
        if msg.type == "set_tempo":
            tempo = msg.tempo
        elif msg.type == "note_on" and msg.velocity > 0:
            active_starts[msg.note] = elapsed
        elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
            start_t = active_starts.pop(msg.note, None)
            if start_t is not None:
                duration = max(0.08, elapsed - start_t)
                events.append((start_t, midi_to_note_name(msg.note), duration))

    events.sort(key=lambda item: item[0])
    return events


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
    def __init__(
        self,
        ui_path: str | Path = DEFAULT_UI_PATH,
        sounds_dir: str | Path | None = None,
        instrument: str = DEFAULT_INSTRUMENT,
        start_octave: int = 4,
        num_octaves: int = 3,
        initial_midi: str | Path | None = None,
    ):
        super().__init__()
        resolved_ui = resolve_project_path(ui_path)
        if not resolved_ui.exists():
            raise FileNotFoundError(f"Fichier .ui introuvable : {resolved_ui}")

        loader = QUiLoader()
        self.window = loader.load(str(resolved_ui), None)
        if self.window is None:
            raise RuntimeError(f"Impossible de charger {resolved_ui}")

        self.instrument = instrument
        self.window.setWindowTitle(
            f"Clavier ({instrument}) - Octaves {start_octave} à {start_octave + num_octaves - 1}"
        )
        self.window.resize(1100, 360)

        self.note_label: QLabel | None = self.window.findChild(QLabel, "noteLabel")
        container: QWidget | None = self.window.findChild(QWidget, "pianoContainer")
        if container is None:
            raise RuntimeError("Le widget 'pianoContainer' est introuvable dans piano.ui")

        # Ajouter une barre de contrôles MIDI sans modifier piano.ui
        self._setup_midi_controls(container)

        # Charger les .wav depuis files/<instrument>/generated_notes/
        resolved_sounds_dir = (
            resolve_project_path(sounds_dir)
            if sounds_dir is not None
            else resolve_instrument_sounds_dir(instrument)
        )
        self.sounds: dict[str, QSoundEffect] = {}
        self._load_sounds(resolved_sounds_dir)

        # État de la lecture MIDI
        self.midi_events: list[tuple[float, str, float]] = []
        self._midi_timers: list[QTimer] = []
        self._midi_active_notes: set[str] = set()
        self._is_playing_midi = False

        # Remplir le conteneur avec notre clavier interactif et suivre ses redimensionnements
        self.board = PianoBoard(
            container, start_octave=start_octave, num_octaves=num_octaves, on_play=self.play_note
        )
        self.board.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.board.setGeometry(0, 0, container.width(), container.height())
        container.installEventFilter(self.board)

        # Charger un fichier MIDI initial si passé en argument en ligne de commande
        if initial_midi:
            self.load_midi_file(resolve_project_path(initial_midi))

        # Intercepter les touches clavier sur la fenêtre principale et nettoyer à la fermeture
        self.window.installEventFilter(self)
        self._orig_close_event = self.window.closeEvent
        self.window.closeEvent = self._on_window_close

    def _setup_midi_controls(self, container: QWidget) -> None:
        central = self.window.centralWidget()
        if central is None:
            return

        parent_layout = central.layout()
        if parent_layout is None:
            parent_layout = QVBoxLayout(central)
            if self.note_label:
                parent_layout.addWidget(self.note_label)
            parent_layout.addWidget(container)

        controls_widget = QWidget(central)
        controls_layout = QHBoxLayout(controls_widget)
        controls_layout.setContentsMargins(0, 4, 0, 4)

        self.load_midi_btn = QPushButton("Charger un .mid", controls_widget)
        self.load_midi_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.load_midi_btn.clicked.connect(self._on_load_midi_dialog)

        self.play_midi_btn = QPushButton("Lire séquence MIDI", controls_widget)
        self.play_midi_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.play_midi_btn.setEnabled(False)
        self.play_midi_btn.clicked.connect(self.start_midi_playback)

        self.stop_midi_btn = QPushButton("Stop", controls_widget)
        self.stop_midi_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.stop_midi_btn.setEnabled(False)
        self.stop_midi_btn.clicked.connect(self.stop_midi_playback)

        self.midi_status_label = QLabel("Aucun fichier MIDI chargé", controls_widget)

        controls_layout.addWidget(self.load_midi_btn)
        controls_layout.addWidget(self.play_midi_btn)
        controls_layout.addWidget(self.stop_midi_btn)
        controls_layout.addWidget(self.midi_status_label)
        controls_layout.addStretch()

        idx = parent_layout.indexOf(container)
        if idx >= 0:
            parent_layout.insertWidget(idx, controls_widget)
        else:
            parent_layout.addWidget(controls_widget)

    def _load_sounds(self, sounds_dir: Path) -> None:
        if not sounds_dir.exists():
            print(f"Attention : dossier introuvable -> {sounds_dir}")
            return

        for wav_file in sorted(sounds_dir.glob("*.wav")):
            note_name = wav_file.stem  # ex. "C#4" ou "C4"
            effect = QSoundEffect(self.window)
            effect.setSource(QUrl.fromLocalFile(str(wav_file.resolve())))
            effect.setVolume(0.9)
            self.sounds[note_name] = effect

    def _on_load_midi_dialog(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self.window,
            "Sélectionner un fichier MIDI",
            str(DEFAULT_FILES_DIR),
            "Fichiers MIDI (*.mid *.midi);;Tous les fichiers (*)",
        )
        if file_path:
            self.load_midi_file(Path(file_path))

    def load_midi_file(self, midi_path: Path) -> None:
        self.stop_midi_playback()
        if not midi_path.exists():
            self.midi_events = []
            self.play_midi_btn.setEnabled(False)
            self.midi_status_label.setText(f"Fichier MIDI introuvable : {midi_path.name}")
            return

        try:
            self.midi_events = extract_midi_events(midi_path)
        except Exception as exc:
            self.midi_events = []
            self.play_midi_btn.setEnabled(False)
            self.midi_status_label.setText(f"Erreur MIDI : {exc}")
            return

        if not self.midi_events:
            self.play_midi_btn.setEnabled(False)
            self.midi_status_label.setText(f"{midi_path.name} : aucune note détectée")
            return

        self.play_midi_btn.setEnabled(True)
        self.midi_status_label.setText(f"{midi_path.name} ({len(self.midi_events)} notes)")

    def start_midi_playback(self) -> None:
        if not self.midi_events:
            return

        self.stop_midi_playback()
        self._is_playing_midi = True
        self.play_midi_btn.setEnabled(False)
        self.stop_midi_btn.setEnabled(True)

        max_end_ms = 0
        for start_s, note_name, duration_s in self.midi_events:
            start_ms = max(0, int(start_s * 1000))
            duration_ms = max(60, int(duration_s * 1000))
            max_end_ms = max(max_end_ms, start_ms + duration_ms)

            t_on = QTimer(self)
            t_on.setSingleShot(True)
            t_on.timeout.connect(lambda n=note_name: self._midi_note_on(n))
            t_on.start(start_ms)
            self._midi_timers.append(t_on)

            t_off = QTimer(self)
            t_off.setSingleShot(True)
            t_off.timeout.connect(lambda n=note_name: self._midi_note_off(n))
            t_off.start(start_ms + duration_ms)
            self._midi_timers.append(t_off)

        t_end = QTimer(self)
        t_end.setSingleShot(True)
        t_end.timeout.connect(self.stop_midi_playback)
        t_end.start(max_end_ms + 50)
        self._midi_timers.append(t_end)

    def _midi_note_on(self, note_name: str) -> None:
        if not self._is_playing_midi:
            return
        self._midi_active_notes.add(note_name)
        self.board.set_key_visual_active(note_name, True)
        self.play_note(note_name)

    def _midi_note_off(self, note_name: str) -> None:
        self._midi_active_notes.discard(note_name)
        if note_name not in self._midi_active_notes:
            self.board.set_key_visual_active(note_name, False)

    def stop_midi_playback(self) -> None:
        self._is_playing_midi = False
        for timer in self._midi_timers:
            timer.stop()
            timer.deleteLater()
        self._midi_timers.clear()

        for note_name in list(self._midi_active_notes):
            self.board.set_key_visual_active(note_name, False)
        self._midi_active_notes.clear()

        self.play_midi_btn.setEnabled(bool(self.midi_events))
        self.stop_midi_btn.setEnabled(False)

    def play_note(self, note_name: str) -> None:
        if self.note_label:
            self.note_label.setText(f"Note jouée : {note_name}")
        effect = self.sounds.get(note_name)
        if effect:
            effect.stop()
            effect.play()
        else:
            print(f"Son non trouvé pour la note : {note_name}")

    def _on_window_close(self, event) -> None:
        self.stop_midi_playback()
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

    def show(self) -> None:
        self.window.show()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Interface clavier / xylophone avec lecture MIDI."
    )
    parser.add_argument(
        "--instrument",
        default=DEFAULT_INSTRUMENT,
        help=f"Nom du sous-dossier dans files/ (défaut : {DEFAULT_INSTRUMENT} -> files/{DEFAULT_INSTRUMENT}/generated_notes).",
    )
    parser.add_argument(
        "--sounds-dir",
        default=None,
        help="Chemin explicite vers le dossier generated_notes (prioritaire sur --instrument).",
    )
    parser.add_argument(
        "--ui",
        default=str(DEFAULT_UI_PATH),
        help="Chemin vers piano.ui (défaut : files/piano.ui à la racine du projet).",
    )
    parser.add_argument(
        "--start-octave",
        type=int,
        default=4,
        help="Première octave affichée (défaut : 4).",
    )
    parser.add_argument(
        "--num-octaves",
        type=int,
        default=3,
        help="Nombre d'octaves affichées (défaut : 3).",
    )
    parser.add_argument(
        "--midi",
        default=None,
        help="Optionnel : fichier .mid à charger dès le démarrage (sinon via le bouton de l'interface).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    app = QApplication(sys.argv)
    piano = PianoApp(
        ui_path=args.ui,
        sounds_dir=args.sounds_dir,
        instrument=args.instrument,
        start_octave=args.start_octave,
        num_octaves=args.num_octaves,
        initial_midi=args.midi,
    )
    piano.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())