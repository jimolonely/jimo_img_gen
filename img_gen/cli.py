"""命令行入口。

用法示例：
  python -m img_gen one  -t "雨夜，守塔人独自站在灯塔顶端" --style anime_jp
  python -m img_gen gen  --file examples/story.md --style anime_jp --pages 6 -o out/anime
  python -m img_gen draw --plan out/anime/plan.json --style warm_paper
  python -m img_gen serve --host 127.0.0.1 --port 7861
  python -m img_gen styles
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Settings
from .llm import available_providers
from .pipeline import MODES, generate, generate_one, load_plan, parse_size, render_board
from .render.styles import STYLE_KEYS, STYLE_LABELS


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="img_gen", description="用文本模型做分镜、用 Python 直接画图的故事漫画生成器")
    sub = parser.add_subparsers(dest="command")

    one = sub.add_parser("one", help="单张：一段文本 -> 一张图")
    one.add_argument("--text", "-t", type=str, help="要画的一段文字")
    one.add_argument("--file", "-f", type=str, help="从文本文件读取")
    one.add_argument("--style", default="clean_light", choices=STYLE_KEYS, help="画面风格")
    one.add_argument("--mode", default="page", choices=MODES,
                     help="page=完整漫画页，panel=纯画面（无文字排版）")
    one.add_argument("--size", default=None, help="尺寸，如 1080x1440")
    one.add_argument("--out", "-o", type=str, help="输出目录")
    one.add_argument("--provider", default=None, choices=available_providers(),
                     help="文本模型 provider（默认 deepseek，mock 为离线演示）")
    one.add_argument("--note", default="", help="给分镜师的额外要求")

    gen = sub.add_parser("gen", help="批量：故事文本 -> 一组漫画页")
    gen.add_argument("--file", "-f", type=str, help="故事文本文件路径")
    gen.add_argument("--story", "-s", type=str, help="直接给一段故事文本")
    gen.add_argument("--style", default="clean_light", choices=STYLE_KEYS, help="画面风格")
    gen.add_argument("--pages", "-p", type=int, default=6, help="页数")
    gen.add_argument("--mode", default="page", choices=MODES, help="page=完整漫画页，panel=纯画面")
    gen.add_argument("--size", default=None, help="尺寸，如 1080x1440")
    gen.add_argument("--out", "-o", type=str, help="输出目录")
    gen.add_argument("--provider", default=None, choices=available_providers(),
                     help="文本模型 provider（默认 deepseek，mock 为离线演示）")
    gen.add_argument("--note", default="", help="给分镜师的额外要求")
    gen.add_argument("--only-plan", action="store_true", help="只生成 plan.json，不出图")

    draw = sub.add_parser("draw", help="用已有 plan.json 重新绘制（只跑 Python 绘制）")
    draw.add_argument("--plan", "-P", required=True, help="plan.json 路径")
    draw.add_argument("--style", default="clean_light", choices=STYLE_KEYS)
    draw.add_argument("--mode", default="page", choices=MODES)
    draw.add_argument("--size", default=None, help="尺寸，如 1080x1440")
    draw.add_argument("--out", "-o", help="输出目录（默认与 plan 同目录下的 repaint_<style>）")
    draw.add_argument("--config", type=str, help="指定 .env 路径")

    serve = sub.add_parser("serve", help="启动 HTTP 服务（Web + API）")
    serve.add_argument("--host", default=None, help="监听地址，默认读 .env / 127.0.0.1")
    serve.add_argument("--port", type=int, default=None, help="监听端口，默认读 .env / 7861")
    serve.add_argument("--reload", action="store_true", help="开发模式热重载")

    sub.add_parser("styles", help="列出可用风格")
    return parser


def _read_story(args: argparse.Namespace) -> str:
    if getattr(args, "story", None):
        return args.story.strip()
    if getattr(args, "text", None):
        return args.text.strip()
    if args.file:
        path = Path(args.file)
        if not path.is_file():
            raise SystemExit(f"找不到文本文件: {path}")
        return path.read_text(encoding="utf-8").strip()
    raise SystemExit("请用 --file 或 --story/--text 提供内容")


def _check_key(settings: Settings, provider: str | None) -> None:
    if provider == "mock":
        return
    if not settings.api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY：请在 .env 中配置，或用 --provider mock 离线试跑")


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

    if args.command == "serve":
        settings = Settings.load()
        import uvicorn

        from .service import app

        host = args.host or settings.host
        port = args.port or settings.port
        print(f"img_gen 服务启动: http://{host}:{port}  (文档 /docs)")
        uvicorn.run(app, host=host, port=port, reload=args.reload, log_level="info")
        return 0

    if args.command == "one":
        settings = Settings.load()
        _check_key(settings, args.provider)
        text = _read_story(args)
        print(f"调用文本模型 {args.provider or settings.provider} 生成单张配图…")
        result = generate_one(text, settings, style=args.style, out_dir=args.out,
                              provider=args.provider, extra=args.note,
                              mode=args.mode, size=parse_size(args.size))
        print(f"完成 -> {result.out_dir}")
        for path in result.images:
            print(f"  - {path}")
        return 0

    if args.command == "gen":
        settings = Settings.load()
        _check_key(settings, args.provider)
        story = _read_story(args)
        if not args.only_plan:
            print(f"[1/2] 调用文本模型 {args.provider or settings.provider} 生成 {args.pages} 页分镜…")
        result = generate(story, settings, style=args.style, pages=args.pages, out_dir=args.out,
                          provider=args.provider, extra=args.note,
                          mode=args.mode, size=parse_size(args.size))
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
        result = render_board(board, settings, args.style, out_dir,
                              mode=args.mode, size=parse_size(args.size))
        print(f"已用风格 {args.style} 重绘 {len(result.images)} 页 -> {result.out_dir}")
        if result.preview_path:
            print(f"预览页: {result.preview_path}")
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
