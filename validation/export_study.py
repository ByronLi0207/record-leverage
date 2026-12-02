"""Copy the study summary into a static browser data assignment."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    summary = (ROOT / "validation/study_summary.json").read_text(encoding="utf-8").strip()
    (ROOT / "docs/study-data.js").write_text("window.recordLeverageStudy = " + summary + ";\n",
                                            encoding="utf-8")


if __name__ == "__main__":
    main()
