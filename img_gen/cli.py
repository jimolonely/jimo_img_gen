"""命令行入口。

用法示例：
  python -m img_gen gen --file examples/story.md --style anime_jp --pages 6 -o out/anime
  python -m img_gen gen --story "一句话故事" --style bw_lineart
  python -m img_gen draw --plan out/anime/plan.json --style warm_paper -o out/repaint
  python -m img_gen styles
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Settings
from .llm import available_providers
from .pipeline import generate, load_plan, render_board
from .render.styles import STYLE_KEYS, STYLE_LABELS


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="img_gen", description="用文本模型做分镜、用 Python 直接画图的故事漫画生成器")
    sub = parser.add_subparsers(dest="command")

    gen = sub.add_parser("gen", help="从故事文本生成一组漫画页")
    gen.add_argument("--file", "-f", type=str, help="故事文本文件路径")
    gen.add_argument("--story", "-s", type=str, help="直接给一段故事文本")
    gen.add_argument("--style", default="clean_light", choices=STYLE_KEYS, help="画面风格")
    gen.add_argument("--pages", "-p", type=int, default=6, help="页数")
    gen.add_argument("--out", "-o", type=str, help="输出目录")
    gen.add_argument("--provider", default=None, choices=available_providers(),
                     help="文本模型 provider（默认 deepseek，mock 为离线演示）")
    gen.add_argument("--note", default="", help="给分镜师的额外要求")
    gen.add_argument("--only-plan", action="store_true", help="只生成 plan.json，不出图")

    draw = sub.add_parser("draw", help="用已有 plan.json 重新绘制（只跑 Python 绘制）")
    draw.add_argument("--plan", "-P", required=True, help="plan.json 路径")
    draw.add_argument("--style", default="clean_light", choices=STYLE_KEYS)
    draw.add_argument("--out", "-o", help="输出目录（默认与 plan 同目录下的 repaint_<style>）")
    draw.add_argument("--config", type=str, help="指定 .env 路径")

    sub.add_parser("styles", help="列出可用风格")
    return parser


def _read_story(args: argparse.Namespace) -> str:
    if args.story:
        return args.story.strip()
    if args.file:
        path = Path(args.file)
        if not path.is_file():
            raise SystemExit(f"找不到故事文件: {path}")
        return path.read_text(encoding="utf-8").strip()
    raise SystemExit("请用 --file 或 --story 提供故事内容")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 1

    if args.command == "styles":
        print("可用风格：")
        for key in STYLE_KEYS:
            print(f"  {key:<15} {STYLE_LABELS[key]}")
        return 0

    if args.command == "gen":
        story = _read_story(args)
        settings = Settings.load()
        model_provider = args.provider
        if model_provider == "mock":
            pass
        elif not settings.api_key:
            raise SystemExit("缺少 DEEPSEEK_API_KEY：请在 .env 中配置，或用 --provider mock 离线试跑")
        if not args.only_plan:
            print(f"[1/2] 调用文本模型 {model_provider or settings.provider} 生成 {args.pages} 页分镜…")
        result = generate(story, settings, style=args.style, pages=args.pages,
                          out_dir=args.out, provider=model_provider, extra=args.note)
        if args.only_plan:
            print(f"分镜已保存: {result.plan_path}")
            return 0
        print(f"[2/2] 绘制完成，共 {len(result.images)} 页 -> {result.out_dir}")
        for path in result.images:
            print(f"  - {path}")
        if result.preview_path:
            print(f"预览页: {result.preview_path}")
        return 0

    if args.command == "draw":
        settings = Settings.load(args.config)
        board = load_plan(args.plan)
        plan_dir = Path(args.plan).resolve().parent
        out_dir = args.out or str(plan_dir / f"repaint_{args.style}")
        result = render_board(board, settings, args.style, out_dir)
        print(f"已用风格 {args.style} 重绘 {len(result.images)} 页 -> {result.out_dir}")
        if result.preview_path:
            print(f"预览页: {result.preview_path}")
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
