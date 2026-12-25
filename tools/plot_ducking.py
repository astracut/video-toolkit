"""Plot the matched music gain over the six consecutive seconds in the listening example."""
import csv
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager


BASE = Path(__file__).resolve().parents[1] / "analysis"


def main():
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    for font in ("Pretendard", "Malgun Gothic", "Noto Sans CJK KR", "NanumGothic"):
        if font in fonts:
            plt.rcParams["font.family"] = font
            break
    with (BASE / "evidence/music.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = sorted((r for r in csv.DictReader(stream) if r["id"] == "general-051"
                       and r["track"] == "Risen" and 1148.8 <= float(r["start_s"]) < 1154.8),
                      key=lambda r: float(r["start_s"]))
    if [round(float(r["start_s"]) - 1148.8314, 3) for r in rows] != list(range(6)):
        raise ValueError("Expected six consecutive matched windows")
    gains = [float(r["reference_gain_db"]) for r in rows]
    fig, ax = plt.subplots(figsize=(9.5, 4.1), layout="constrained")
    ax.axvspan(2, 4, color="#fff2dc")
    ax.plot([i + .5 for i in range(6)], gains, "o--", color="#8194a2", linewidth=1.4)
    for i, color in zip((0, 2, 4), ("#116961", "#a9491d", "#116961")):
        value = mean(gains[i:i+2])
        ax.hlines(value, i + .09, i + 1.91, color=color, linewidth=3)
        ax.text(i + 1, value + .34, f"{value:.2f} dB", ha="center", color=color, weight="bold",
                bbox=dict(facecolor="#fff2dc" if i == 2 else "white", edgecolor="none", pad=2))
    ax.set(xlim=(0, 6), ylim=(-26.5, -20.3), ylabel="원곡 대비 추정 게인 (dB)")
    ax.set_title("Risen    추격 장면의 음악 변화", loc="left", fontsize=16, pad=14)
    ax.set_xticks(range(0, 7, 2), [f"19:{s:02d}.831" for s in (8, 10, 12, 14)])
    ax.grid(axis="y", color="#dedede", linewidth=.6)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(BASE / "levels/risen.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
