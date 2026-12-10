"""Command line: salieri read | arrange | render."""
from __future__ import annotations

import argparse
from pathlib import Path

from .arranger import arrange
from .directives import load_directives
from .io import write_outputs
from .reading import read_score, reading_to_yaml
from .render import render_pages


def main(argv=None):
    ap = argparse.ArgumentParser(prog="salieri")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="analyse a piano score into reading.yaml")
    r.add_argument("source")
    r.add_argument("-o", "--out")
    r.add_argument("--window", type=float, help="harmony window in quarter lengths")
    a = sub.add_parser("arrange", help="execute confirmed directives")
    a.add_argument("source")
    a.add_argument("directives")
    a.add_argument("-o", "--out", required=True, help="output stem, e.g. pieces/x/v01")
    a.add_argument("--title")
    a.add_argument("--no-render", action="store_true")
    v = sub.add_parser("render", help="render MusicXML pages to PNG")
    v.add_argument("musicxml")
    df = sub.add_parser("diff", help="bar-by-bar changes between two score versions")
    df.add_argument("old")
    df.add_argument("new")
    df.add_argument("-o", "--out", help="write the summary (markdown) here")
    args = ap.parse_args(argv)

    if args.cmd == "read":
        text = reading_to_yaml(read_score(args.source, window=args.window), args.out)
        if not args.out:
            print(text)
    elif args.cmd == "arrange":
        d = load_directives(args.directives)
        score, report = arrange(args.source, d, title=args.title)
        paths = write_outputs(score, args.out)
        Path(args.out).with_name(Path(args.out).name + "_report.md").write_text(
            report.markdown(), "utf-8")
        print(f"wrote {paths['musicxml']}, {paths['midi']}, {args.out}_report.md")
        if report.range_problems:
            print(f"{len(report.range_problems)} range problem(s); see report")
        if not args.no_render:
            for p in render_pages(paths["musicxml"]):
                print(f"wrote {p}")
    elif args.cmd == "render":
        for p in render_pages(args.musicxml):
            print(f"wrote {p}")
    elif args.cmd == "diff":
        from .diff import diff_scores
        text = diff_scores(args.old, args.new).markdown()
        if args.out:
            Path(args.out).write_text(text, "utf-8")
            print(f"wrote {args.out}")
        else:
            print(text)


if __name__ == "__main__":
    main()
