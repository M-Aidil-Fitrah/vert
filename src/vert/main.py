"""Command line entry point."""
import argparse
import sys

from vert import config


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vert")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    pick = sub.add_parser("pick", help="show the format ring for files")
    pick.add_argument("files", nargs="+")

    convert = sub.add_parser("convert", help="convert files with a preset")
    convert.add_argument("--preset", required=True)
    convert.add_argument("--no-ui", action="store_true", help="run without windows")
    convert.add_argument("files", nargs="+")
    return parser


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    if args.version:
        print(f"vert {config.VERSION}")
        return 0
    print("vert: this command is not available yet", file=sys.stderr)
    return 2
