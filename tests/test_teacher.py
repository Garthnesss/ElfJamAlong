"""The teacher-labelling path (tools/teacher_label.py, tools/train_chords.py --extra).

lv-chordia is an optional, tools-only dependency (`uv sync --group teacher`); only the
last test needs it, and it skips without it.
"""

import importlib.util
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

from synth import strum

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import teacher_label  # noqa: E402
import train_chords  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "virtual-guitar-am-dm-g-c-f-dm-e-am.wav"
LOOP = ["A:min", "D:min", "G:maj", "C:maj", "F:maj", "D:min", "E:maj", "A:min"]
BAR = 2.0  # the fixture is two passes at 120 BPM, one chord a bar, from 0 s (as tools/bench_loop.py)


def write_wav(path, x, sr=44100):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def loop_sheet():
    return [(i * BAR, (i + 1) * BAR, LOOP[i % 8]) for i in range(16)]


def test_labels_round_trip(tmp_path):
    sheet = [(0.0, 1.5, "A:min7"), (1.5, 3.0, "N")]
    teacher_label.write_labels(tmp_path / "x.json", tmp_path / "x.wav", sheet, "test")
    audio, back = teacher_label.read_labels(tmp_path / "x.json")
    assert audio == (tmp_path / "x.wav").resolve() and back == sheet


def test_agreement_scores_root_and_major_minor_only():
    truth = [(0.0, 1.0, "A:min"), (1.0, 2.0, "G:7"), (2.0, 3.0, "B:dim")]  # dim cannot be scored
    assert teacher_label.agreement([(0.0, 1.0, "A:min7"), (1.0, 2.0, "G:maj")], truth) == (20, 20)
    assert teacher_label.agreement([(0.0, 2.0, "C:maj")], truth) == (0, 20)
    assert teacher_label.agreement([(0.0, 1.0, "A:maj"), (1.0, 2.0, "N")], truth) == (0, 20)


def test_extra_recordings_become_training_frames(tmp_path):
    """A teacher-labelled WAV gives features labelled with the teacher's chords, minor coded as root + 12."""
    sr = 44100
    x = np.concatenate([strum("Am", 2.0, sr), strum("C", 2.0, sr)])
    write_wav(tmp_path / "take.wav", x, sr)
    teacher_label.write_labels(tmp_path / "labels" / "take.json", tmp_path / "take.wav",
                               [(0.0, 2.0, "A:min"), (2.0, 4.0, "C:maj")], "test")
    fx, fxm, fy, since, seventh = train_chords.extract_extra(tmp_path / "labels")
    assert fx.shape[1] == fxm.shape[1] == train_chords.N_FEATURES and len(fx) == len(fy) == len(since)
    assert set(fy.tolist()) == {9 + 12, 0}
    assert not seventh.any()
    # Labels follow time: every Am frame comes before every C frame.
    first_c = int(np.argmax(fy == 0))
    assert (fy[:first_c] == 21).all() and (fy[first_c:] == 0).all()


def test_extra_folder_without_labels_says_what_to_do(tmp_path):
    with pytest.raises(SystemExit, match="teacher_label"):
        train_chords.extract_extra(tmp_path)


@pytest.mark.skipif(importlib.util.find_spec("lv_chordia") is None, reason="uv sync --group teacher")
def test_teacher_hears_the_recorded_virtual_guitar_loop():
    sheet = teacher_label.label(FIXTURE)
    right, total = teacher_label.agreement(sheet, loop_sheet())
    assert right / total > 0.9
