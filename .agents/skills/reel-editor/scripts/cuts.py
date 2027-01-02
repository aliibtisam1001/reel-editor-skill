"""Reviewable silence cuts and retiming of transcripts and face samples.

Standard library only; media probing and FFmpeg calls stay in reel.py. Every
cut lands on the 30 fps output frame grid. At 48 kHz one frame is exactly 1600
audio samples, so the same frame ranges cut video and audio without drift.
Audio is trimmed with atrim/concat rather than aselect: FFmpeg 8.0 and 8.0.1
ship a no-op aselect that would leave the soundtrack uncut.
"""

import json
import os
from pathlib import Path
import re
import tempfile

from plan_model import _srt_millis, _srt_timestamp
import transcript as transcript_mod
from transcript import is_number

FPS = 30
SAMPLE_RATE = 48000
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
DEFAULT_MIN_SILENCE = 0.6
DEFAULT_PADDING = 0.12
DEFAULT_NOISE_DB = -30.0
MAX_SEGMENTS = 500
TOL_DURATION = 0.05
ALIGN_AUDIO = f"aresample={SAMPLE_RATE}:async=1:first_pts=0"
SILENCE_RE = re.compile(r"silence_(start|end):\s*(-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)", re.IGNORECASE)


def _frame(seconds):
    return int(seconds * FPS + 0.5)


class CutList:
    """Validated kept ranges, stored as [first, last) output frame numbers."""

    def __init__(self, frames, source_duration):
        self.frames = frames
        self.source_duration = source_duration

    @property
    def segments(self):
        return [{"start": round(a / FPS, 6), "end": round(b / FPS, 6)} for a, b in self.frames]

    @property
    def duration(self):
        return sum(b - a for a, b in self.frames) / FPS

    def map_time(self, seconds):
        """Map a source time to the cut timeline; removed times map to the cut."""
        elapsed = 0.0
        for first, last in self.frames:
            start, end = first / FPS, last / FPS
            if seconds <= start:
                break
            elapsed += min(seconds, end) - start
        return elapsed

    def _expression(self):
        # FFmpeg limits how many terms one flat expression may chain, so nest
        # the sum as a balanced tree.
        terms = [f"between(n,{a},{b - 1})" for a, b in self.frames]
        while len(terms) > 1:
            terms = [f"({'+'.join(terms[i:i + 8])})" for i in range(0, len(terms), 8)]
        return terms[0]

    def video_filter(self):
        return f"fps={FPS}:start_time=0,select='{self._expression()}',setpts=N/({FPS}*TB)"

    def audio_graph(self, src="0:a", dst="acut"):
        """Return a filter_complex fragment that keeps the same frames as video_filter."""
        align = f"[{src}]{ALIGN_AUDIO}"
        if len(self.frames) == 1:
            first, last = self.frames[0]
            return (f"{align},atrim=start_sample={first * SAMPLES_PER_FRAME}:"
                    f"end_sample={last * SAMPLES_PER_FRAME},asetpts=PTS-STARTPTS[{dst}]")
        count = len(self.frames)
        parts = [f"{align},asplit={count}" + "".join(f"[ac{i}]" for i in range(count))]
        labels = []
        for index, (first, last) in enumerate(self.frames):
            parts.append(
                f"[ac{index}]atrim=start_sample={first * SAMPLES_PER_FRAME}:"
                f"end_sample={last * SAMPLES_PER_FRAME},asetpts=PTS-STARTPTS[ak{index}]"
            )
            labels.append(f"[ak{index}]")
        parts.append("".join(labels) + f"concat=n={count}:v=0:a=1[{dst}]")
        return ";".join(parts)

    def summary(self):
        return {
            "source_duration": self.source_duration,
            "duration": round(self.duration, 3),
            "removed_seconds": round(max(0.0, self.source_duration - self.duration), 3),
            "segments": len(self.frames),
        }

    def retime_samples(self, samples):
        """Retime face samples, which describe the subject until the next sample.

        The latest sample inside a removed range therefore moves to the cut
        instead of being lost. Samples after the final kept range are dropped.
        """
        final = self.frames[-1][1] / FPS
        out = []
        for entry in samples:
            if out and entry["time"] >= final:
                break
            item = dict(entry, time=self.map_time(entry["time"]))
            if out and abs(out[-1]["time"] - item["time"]) < 1e-6:
                out[-1] = item
            else:
                out.append(item)
        return out


def _reject_unknown(data, allowed, where):
    unknown = sorted(set(data) - set(allowed))
    if unknown:
        raise ValueError(f"{where} has unknown field(s): {', '.join(unknown)}")


def validate_cuts(data, duration=None):
    """Return a CutList, or raise ValueError describing the first problem."""
    if not isinstance(data, dict):
        raise ValueError("Cuts must be a JSON object.")
    _reject_unknown(data, ("version", "source_duration", "settings", "keep"), "Cuts")
    if type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Cuts version must be 1.")
    source_duration = data.get("source_duration")
    if not is_number(source_duration) or source_duration <= 0:
        raise ValueError("Cuts source_duration must be a finite positive number.")
    if duration is not None and abs(source_duration - duration) > TOL_DURATION:
        raise ValueError(f"Cuts were planned for a {source_duration}s video, but this input is {duration}s.")
    keep = data.get("keep")
    if not isinstance(keep, list) or not keep:
        raise ValueError("Cuts keep must be a non-empty list of {start, end} segments.")
    if len(keep) > MAX_SEGMENTS:
        raise ValueError(f"Cuts contain too many segments ({len(keep)}; limit {MAX_SEGMENTS}).")
    frames = []
    previous_end = 0.0
    for index, segment in enumerate(keep):
        where = f"keep[{index}]"
        if not isinstance(segment, dict):
            raise ValueError(f"{where} must be an object.")
        _reject_unknown(segment, ("start", "end"), where)
        start, end = segment.get("start"), segment.get("end")
        if not is_number(start) or not is_number(end) or start < 0:
            raise ValueError(f"{where} start/end must be finite non-negative seconds.")
        if end <= start:
            raise ValueError(f"{where} must end after it starts.")
        if start < previous_end:
            raise ValueError(f"{where} overlaps or precedes the previous segment.")
        if end > source_duration + TOL_DURATION:
            raise ValueError(f"{where} ends beyond the source duration ({source_duration}s).")
        first, last = _frame(start), _frame(min(end, source_duration))
        if last <= first:
            raise ValueError(f"{where} is shorter than one frame at {FPS} fps.")
        if frames and frames[-1][1] == first:
            frames[-1] = (frames[-1][0], last)
        else:
            frames.append((first, last))
        previous_end = end
    return CutList(frames, source_duration)


def load_cuts(path, duration=None):
    path = Path(path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Cuts file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"Cuts file is not valid JSON: {path}: {exc}") from exc
    return validate_cuts(data, duration=duration)


def check_settings(min_silence, padding, noise_db):
    if not is_number(min_silence) or min_silence <= 0:
        raise ValueError("--min-silence must be a finite positive number of seconds.")
    if not is_number(padding) or padding < 0:
        raise ValueError("--padding must be a finite non-negative number of seconds.")
    if 2 * padding >= min_silence:
        raise ValueError("--min-silence must be more than twice --padding.")
    if not is_number(noise_db) or not -90 <= noise_db < 0:
        raise ValueError("--noise-db must be at least -90 and below 0.")


def parse_silences(log, duration):
    """Read silencedetect output; an unclosed silence runs to the end."""
    silences = []
    start = None
    for kind, value in SILENCE_RE.findall(log):
        value = min(max(float(value), 0.0), duration)
        if kind.lower() == "start":
            start = value
        elif start is not None:
            silences.append((start, value))
            start = None
    if start is not None:
        silences.append((start, duration))
    return silences


def propose_cuts(silences, duration, min_silence, padding, noise_db=DEFAULT_NOISE_DB):
    """Build a cuts document that keeps everything except long silences."""
    # Silence reaching (within a frame) the edges of the media needs no padding
    # there, because there is no speech on that side.
    edge = 1.0 / FPS
    keep = []
    cursor = 0.0
    for start, end in silences:
        if end - start < min_silence:
            continue
        cut_start = 0.0 if start <= edge else start + padding
        cut_end = duration if end >= duration - edge else end - padding
        if cut_start - cursor >= edge:
            keep.append({"start": round(cursor, 3), "end": round(cut_start, 3)})
        cursor = cut_end
    if duration - cursor >= edge:
        keep.append({"start": round(cursor, 3), "end": round(duration, 3)})
    if not keep:
        raise ValueError("No audio above the silence threshold was found; refusing to cut the whole video.")
    if len(keep) > MAX_SEGMENTS:
        raise ValueError(f"Too many cuts ({len(keep)} segments; limit {MAX_SEGMENTS}). Increase --min-silence.")
    return {
        "version": 1,
        "source_duration": duration,
        "settings": {"min_silence": min_silence, "padding": padding, "noise_db": noise_db},
        "keep": keep,
    }


def check_output(output, inputs, force=False):
    """Resolve an output path, refusing links, inputs, and unforced overwrites."""
    output = Path(output).expanduser().absolute()
    if output.is_symlink():
        raise ValueError(f"Refusing to write a symbolic link: {output}.")
    if not output.parent.is_dir():
        raise FileNotFoundError(f"Output directory not found: {output.parent}")
    if output.exists():
        for source in inputs:
            source = Path(source).expanduser()
            if source.exists() and output.samefile(source):
                raise ValueError(f"Output must not be an input file: {output}.")
        if not force:
            raise FileExistsError(f"Refusing to overwrite existing file: {output} (use --force).")
    return output


def write_output(output, text, force=False):
    """Stage then publish, so a failed write never damages an existing file."""
    data = text.encode("utf-8")
    stage = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".reel-cuts-", delete=False) as writer:
            stage = Path(writer.name)
            writer.write(data)
        if force:
            os.replace(stage, output)
        else:
            # Unlike a check followed by replace, link refuses a destination
            # created by another writer in the meantime.
            try:
                os.link(stage, output)
            except FileExistsError as exc:
                raise FileExistsError(f"Refusing to overwrite existing file: {output} (use --force).") from exc
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)


def retime_entries(entries, cut_list):
    """Return (retimed entries, entries whose speech was entirely removed)."""
    kept, dropped = [], []
    for entry in entries:
        start = round(cut_list.map_time(entry["start"]), 3)
        end = round(cut_list.map_time(entry["end"]), 3)
        if end <= start:
            dropped.append(entry)
        else:
            kept.append({"start": start, "end": end, "text": entry["text"]})
    return kept, dropped


def _format_transcript(kind, entries):
    if kind == ".json":
        return json.dumps({"version": 1, "words": entries}, indent=2, ensure_ascii=False) + "\n"
    if kind == ".srt":
        return "".join(
            f"{number}\n{_srt_timestamp(_srt_millis(item['start'], 'start'))} --> "
            f"{_srt_timestamp(_srt_millis(item['end'], 'end'))}\n{item['text']}\n\n"
            for number, item in enumerate(entries, 1)
        )
    return "".join(f"{item['start']:.3f} - {item['end']:.3f}  {item['text']}\n" for item in entries)


def retime_transcript(cuts_path, transcript_path, output, force=False):
    """Write a transcript, in its original format, on the cut timeline."""
    output = check_output(output, (cuts_path, transcript_path), force=force)
    cut_list = load_cuts(cuts_path)
    transcript, findings = transcript_mod.load_transcript(transcript_path, duration=cut_list.source_duration)
    errors = [item for item in findings if item["severity"] == "error"]
    if errors or transcript is None:
        details = "; ".join(item["message"] for item in errors[:3]) or "unreadable transcript"
        raise ValueError(f"Transcript has validation errors: {details}")
    if transcript["kind"] == "words":
        kind = ".json"
    else:
        kind = ".srt" if Path(transcript_path).suffix.lower() == ".srt" else ".txt"
    if output.suffix.lower() != kind:
        raise ValueError(f"Output path must end in {kind} to match the input transcript format.")
    kept, dropped = retime_entries(transcript[transcript["kind"]], cut_list)
    if not kept:
        raise ValueError("The cuts remove every transcript entry; nothing was written.")
    write_output(output, _format_transcript(kind, kept), force=force)
    return {
        "output_path": str(output),
        "entries": len(kept),
        "dropped": [{key: item[key] for key in ("start", "end", "text")} for item in dropped],
        "duration": round(cut_list.duration, 3),
    }
