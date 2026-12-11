"""Copy the study summary into a static browser data assignment."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    source = ROOT / "validation/study_summary.json"
    target = ROOT / "docs/study-data.js"
    if not source.exists() and target.is_file():
        return
    summary = source.read_text(encoding="utf-8").strip()
    target.write_text("window.recordLeverageStudy = " + summary + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()
