"""Project folder layout and JSON helpers.

projects/<name>/
  project.json        source list + settings
  input/              copies of source footage and B-roll
  work/               regenerable intermediates (proxy, audio, analysis)
  output/             final renders
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
MODELS = ROOT / "models"
CACHE = ROOT / "cache"

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}


@dataclass
class Project:
    name: str

    @property
    def dir(self) -> Path:
        return PROJECTS / self.name

    @property
    def input(self) -> Path:
        return self.dir / "input"

    @property
    def work(self) -> Path:
        return self.dir / "work"

    @property
    def output(self) -> Path:
        return self.dir / "output"

    @property
    def config_path(self) -> Path:
        return self.dir / "project.json"

    def ensure(self) -> "Project":
        for p in (self.input, self.input / "broll", self.work, self.output):
            p.mkdir(parents=True, exist_ok=True)
        return self

    def exists(self) -> bool:
        return self.config_path.exists()

    def load(self) -> dict[str, Any]:
        if not self.exists():
            raise FileNotFoundError(f"Project '{self.name}' not found at {self.dir}")
        return read_json(self.config_path)

    def save(self, cfg: dict[str, Any]) -> None:
        write_json(self.config_path, cfg)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
