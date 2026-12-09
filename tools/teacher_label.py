"""Label guitar audio with a large offline chord model, to teach our small one.

    uv sync --group teacher                       # once: lv-chordia (MIT) and PyTorch, for this tool only
    uv run --group teacher python tools/teacher_label.py take1.wav more/ --out data/teacher
    uv run --group teacher python tools/teacher_label.py --guitarset data/guitarset

The teacher is lv-chordia (Jiang et al., ISMIR 2019; MIT; github.com/music-x-lab/
ISMIR2019-Large-Vocabulary-Chord-Recognition). It hears the whole recording at once,
so it is far better than any live detector, and too slow and too big to run live.
Following "Enhancing Automatic Chord Recognition via Pseudo-Labeling and Knowledge
Distillation" (arXiv 2602.19778), its labels let us train on guitar audio nobody has
labelled by hand. See tools/train_chords.py --extra and --teacher-labels.

For each WAV it writes <out>/<stem>.json:
    {"audio": "<absolute path of the WAV>", "teacher": "lv-chordia <version> <dictionary>",
     "chords": [[start, end, "A:min"], ...]}

With --guitarset it labels every comping excerpt's microphone audio into
<folder>/teacher/<excerpt>.json and prints how often the teacher agrees with the
human lead sheet (root + major/minor, every 0.1 s, the same reduction as
tools/bench_guitarset.py), by style. That number says how much its labels can be
trusted before any training uses them.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench_guitarset import lead_sheet, reduce  # noqa: E402

DICTIONARY = "ismir2017"  # maj, min, 7, maj7, min7, dim, aug, sus, inversions: enough for guitar comping


def teacher_name() -> str:
    import lv_chordia

    return f"lv-chordia {lv_chordia.__version__} {DICTIONARY}"


def label(wav: Path) -> list[tuple[float, float, str]]:
    """The teacher's chord segments for one recording (needs `uv sync --group teacher`)."""
    import contextlib
    import io

    from lv_chordia import chord_recognition

    with contextlib.redirect_stderr(io.StringIO()):  # it prints a line per ensemble member
        segments = chord_recognition(str(wav.resolve()), DICTIONARY)  # resolves relative paths oddly
    return [(s["start_time"], s["end_time"], s["chord"]) for s in segments]


def write_labels(path: Path, wav: Path, chords, teacher: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"audio": str(wav.resolve()), "teacher": teacher,
                                "chords": [list(c) for c in chords]}, indent=1))


def read_labels(path: Path) -> tuple[Path, list[tuple[float, float, str]]]:
    """(audio path, chord sheet) from a file this tool wrote, in lead_sheet()'s shape."""
    d = json.loads(path.read_text())
    return Path(d["audio"]), [(float(a), float(b), str(c)) for a, b, c in d["chords"]]


def agreement(sheet, truth, step: float = 0.1) -> tuple[int, int]:
    """(frames where both name the same root + major/minor, frames the truth can be scored on)."""
    end = max((s[1] for s in truth), default=0.0)
    right = total = 0
    for k in range(int(end / step)):
        t = k * step
        want = next((reduce(s[2]) for s in truth if s[0] <= t < s[1]), None)
        if want is None:
            continue
        got = next((reduce(s[2]) for s in sheet if s[0] <= t < s[1]), None)
        total += 1
        right += got == want
    return right, total


def wavs_in(paths: list[Path]) -> list[Path]:
    out = []
    for p in paths:
        out += sorted(p.rglob("*.wav")) if p.is_dir() else [p]
    return out


def label_guitarset(folder: Path, limit: int | None) -> int:
    notes = zipfile.ZipFile(folder / "annotation.zip")
    audio = zipfile.ZipFile(folder / "audio_mono-mic.zip")
    wavs = {Path(n).name: n for n in audio.namelist() if n.endswith(".wav")}
    names = sorted(n for n in notes.namelist() if n.endswith("_comp.jams"))[:limit]
    teacher = teacher_name()
    by_style: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    with tempfile.TemporaryDirectory() as tmp:
        for i, name in enumerate(names):
            stem = Path(name).stem
            out = folder / "teacher" / f"{stem}.json"
            truth = lead_sheet(json.loads(notes.read(name)))
            if out.exists():
                _, sheet = read_labels(out)
            else:
                wav = Path(tmp) / f"{stem}_mic.wav"
                wav.write_bytes(audio.read(wavs[stem + "_mic.wav"]))
                sheet = label(wav)
                write_labels(out, folder / "audio_mono-mic.zip" / wavs[stem + "_mic.wav"], sheet, teacher)
                wav.unlink()
            r, n = agreement(sheet, truth)
            style = "".join(c for c in stem.split("_")[1].split("-")[0] if c.isalpha())
            for key in (style, "all"):
                by_style[key][0] += r
                by_style[key][1] += n
            print(f"[{i + 1}/{len(names)}] {stem}: {100 * r / max(n, 1):.1f}%", flush=True)
    print(f"\nTeacher ({teacher}) against the human lead sheet, root + major/minor every 0.1 s:")
    for key, (r, n) in sorted(by_style.items(), key=lambda kv: kv[0] == "all"):
        print(f"  {key:8s} {100 * r / max(n, 1):5.1f}%  ({n} frames)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path, help="WAV files, or folders searched for them")
    ap.add_argument("--out", type=Path, default=Path("data/teacher"))
    ap.add_argument("--guitarset", type=Path, help="label GuitarSet's comping excerpts and score the teacher")
    ap.add_argument("--limit", type=int, help="with --guitarset: only the first N excerpts")
    args = ap.parse_args()
    if args.guitarset:
        return label_guitarset(args.guitarset, args.limit)
    if not args.paths:
        ap.error("give WAV files or folders, or --guitarset")
    teacher = teacher_name()
    for wav in wavs_in(args.paths):
        sheet = label(wav)
        write_labels(args.out / f"{wav.stem}.json", wav, sheet, teacher)
        print(f"{wav}: {len(sheet)} segments, " + " ".join(s[2] for s in sheet[:12]) + (" ..." if len(sheet) > 12 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
