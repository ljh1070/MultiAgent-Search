"""PNG 图表生成工具（matplotlib，服务端直接渲染，无需外部代码解释器）。

主智能体把结构化数据传给本工具，工具用 matplotlib 的 Agg 后端渲染成 PNG 图片，
保存到当前会话的工作目录，前端可自动识别图片并在交付物中预览、下载。
"""

import logging
from pathlib import Path
from typing import Annotated, Any, Dict, List

import matplotlib

# 必须在 import pyplot 之前设置为无界面后端，避免 GUI / 线程问题
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties
from langchain_core.tools import tool

from api.monitor import monitor
from api.context import get_session_context
from utils.path_utils import resolve_path


# 与前端暖色强调色相协调的配色（橙 / 青绿 / 蓝灰 / 金 ...）
PALETTE = [
    "#D97742", "#3F7F7A", "#5B6F95", "#C9A227",
    "#8A5A83", "#6B8E5A", "#B5544D", "#5C8AA6",
]
TEXT_COLOR = "#2B2A26"
MUTED_COLOR = "#6B6860"
GRID_COLOR = "#E6E2D8"
BG_COLOR = "#FFFFFF"

_FONT_READY = False


def _ensure_chinese_font():
    """注册系统中文字体，避免图表里的中文变成方块。"""
    global _FONT_READY
    if _FONT_READY:
        return

    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",      # 微软雅黑
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",    # 黑体
        r"C:\Windows\Fonts\Deng.ttf",      # 等线
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    ]
    names: List[str] = []
    for fp in candidates:
        try:
            if Path(fp).exists():
                font_manager.fontManager.addfont(fp)
                name = FontProperties(fname=fp).get_name()
                if name and name not in names:
                    names.append(name)
        except Exception:
            continue

    names += [
        "Microsoft YaHei", "SimHei", "PingFang SC",
        "Noto Sans CJK SC", "WenQuanYi Micro Hei", "Arial Unicode MS", "DejaVu Sans",
    ]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = names
    plt.rcParams["axes.unicode_minus"] = False
    _FONT_READY = True


def _fmt_value(value: float) -> str:
    """把数值格式化成易读标签，避免图上出现过长小数。"""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    av = abs(v)
    if av >= 1e8:
        return f"{v / 1e8:.2f}亿"
    if av >= 1e4:
        return f"{v / 1e4:.2f}万"
    if v == int(v):
        return f"{int(v):,}"
    if av >= 100:
        return f"{v:,.1f}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def _normalize_chart_type(raw: str) -> str:
    key = str(raw or "").strip().lower()
    alias = {
        "bar": "bar", "column": "bar", "柱状图": "bar", "柱形图": "bar", "条形图": "barh",
        "barh": "barh", "横向柱状图": "barh",
        "line": "line", "折线图": "line", "曲线图": "line",
        "pie": "pie", "饼图": "pie",
        "doughnut": "doughnut", "donut": "doughnut", "环形图": "doughnut",
        "area": "area", "面积图": "area",
        "scatter": "scatter", "散点图": "scatter",
    }
    if key not in alias:
        raise ValueError(
            "不支持的 chart_type：{0}；可选 bar / barh / line / area / pie / doughnut / scatter".format(raw)
        )
    return alias[key]


def _parse_series(labels: List[str], series: List[Dict[str, Any]]):
    """校验并整理 series / labels 数据。"""
    if not isinstance(series, list) or not series:
        raise ValueError(
            "series 不能为空，应传入列表，例如 [{\"name\": \"销售额\", \"values\": [120, 340, 210]}]"
        )
    if labels is None:
        labels = []
    if not isinstance(labels, list):
        labels = [labels]

    x_labels = [str(item) for item in labels]

    parsed = []
    for idx, item in enumerate(series):
        if isinstance(item, (list, tuple)):
            item = {"name": f"系列{idx + 1}", "values": list(item)}
        if not isinstance(item, dict):
            raise ValueError(f"series 第 {idx + 1} 项格式不对，应形如 {{\"name\": \"名称\", \"values\": [...]}}")
        name = str(item.get("name") or item.get("series_name") or f"系列{idx + 1}")
        raw_values = item.get("values")
        if raw_values is None:
            raw_values = item.get("data")
        if not isinstance(raw_values, (list, tuple)):
            raise ValueError(f"系列「{name}」缺少 values 数组")
        values = []
        for v in raw_values:
            if isinstance(v, str):
                v = v.replace(",", "").replace("，", "").replace("¥", "").replace("￥", "").strip()
            try:
                values.append(float(v))
            except (TypeError, ValueError):
                raise ValueError(f"系列「{name}」中存在无法转成数字的值：{v!r}")
        parsed.append({"name": name, "values": values})

    if not x_labels:
        n = max(len(s["values"]) for s in parsed)
        x_labels = [str(i + 1) for i in range(n)]

    for s in parsed:
        if len(s["values"]) != len(x_labels):
            raise ValueError(
                f"系列「{s['name']}」有 {len(s['values'])} 个数值，但 labels 有 {len(x_labels)} 个，两者数量必须一致"
            )
    return x_labels, parsed


def _style_axes(ax, grid_axis: str = "y"):
    ax.set_facecolor(BG_COLOR)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID_COLOR)
    ax.tick_params(colors=MUTED_COLOR, labelsize=10)
    if grid_axis:
        ax.grid(axis=grid_axis, color=GRID_COLOR, linewidth=0.8, alpha=0.9)
    ax.set_axisbelow(True)


def _draw_bar(ax, labels, series, show_values: bool, horizontal: bool = False):
    n = len(labels)
    k = len(series)
    group_width = 0.8
    bar_width = group_width / max(k, 1)
    positions = list(range(n))
    total_points = n * k

    for idx, s in enumerate(series):
        offset = (idx - (k - 1) / 2.0) * bar_width
        color = PALETTE[idx % len(PALETTE)]
        if horizontal:
            bars = ax.barh(
                [p + offset for p in positions], s["values"],
                height=bar_width * 0.9, label=s["name"], color=color,
                edgecolor=BG_COLOR, linewidth=0.6, zorder=3,
            )
            if show_values and total_points <= 36:
                ax.bar_label(bars, labels=[_fmt_value(v) for v in s["values"]],
                             padding=3, fontsize=8.5, color=MUTED_COLOR)
        else:
            bars = ax.bar(
                [p + offset for p in positions], s["values"],
                width=bar_width * 0.9, label=s["name"], color=color,
                edgecolor=BG_COLOR, linewidth=0.6, zorder=3,
            )
            if show_values and total_points <= 36:
                ax.bar_label(bars, labels=[_fmt_value(v) for v in s["values"]],
                             padding=3, fontsize=8.5, color=MUTED_COLOR)

    if horizontal:
        ax.set_yticks(positions)
        ax.set_yticklabels(labels)
        ax.invert_yaxis()
        ax.margins(x=0.14)
    else:
        ax.set_xticks(positions)
        long_labels = any(len(x) > 4 for x in labels) or n > 8
        ax.set_xticklabels(labels, rotation=25 if long_labels else 0,
                           ha="right" if long_labels else "center")
        ax.margins(y=0.14)


def _draw_line(ax, labels, series, show_values: bool):
    n = len(labels)
    positions = list(range(n))
    total_points = n * len(series)
    for idx, s in enumerate(series):
        color = PALETTE[idx % len(PALETTE)]
        ax.plot(positions, s["values"], marker="o", markersize=5.5, linewidth=2.2,
                color=color, label=s["name"], zorder=3, solid_capstyle="round")
        if show_values and total_points <= 24:
            for x, y in zip(positions, s["values"]):
                ax.annotate(_fmt_value(y), xy=(x, y), xytext=(0, 7),
                            textcoords="offset points", ha="center",
                            fontsize=8.5, color=MUTED_COLOR)
    ax.set_xticks(positions)
    long_labels = any(len(x) > 4 for x in labels) or n > 8
    ax.set_xticklabels(labels, rotation=25 if long_labels else 0,
                       ha="right" if long_labels else "center")
    ax.margins(y=0.14)


def _draw_area(ax, labels, series):
    n = len(labels)
    positions = list(range(n))
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(series))]
    ax.stackplot(positions, *[s["values"] for s in series],
                 labels=[s["name"] for s in series], colors=colors, alpha=0.82)
    ax.set_xticks(positions)
    long_labels = any(len(x) > 4 for x in labels) or n > 8
    ax.set_xticklabels(labels, rotation=25 if long_labels else 0,
                       ha="right" if long_labels else "center")
    ax.set_xlim(positions[0] if n == 1 else -0.1, positions[-1] + (0.1 if n > 1 else 0.1))
    ax.margins(y=0.08)


def _draw_pie(ax, labels, series, doughnut: bool = False):
    values = list(series[0]["values"])
    lbls = list(labels)
    if any(v < 0 for v in values):
        raise ValueError("饼图/环形图不支持负数，请改用柱状图等其他图表类型")
    if sum(values) <= 0:
        raise ValueError("饼图/环形图的数值总和必须大于 0")

    # 扇区过多时合并为“其他”，避免标签挤在一起
    if len(values) > 10:
        pairs = sorted(zip(values, lbls), key=lambda p: p[0], reverse=True)
        keep = pairs[:9]
        rest = sum(v for v, _ in pairs[9:])
        values = [v for v, _ in keep]
        lbls = [name for _, name in keep] + (["其他"] if rest > 0 else [])
        if rest > 0:
            values.append(rest)

    colors = [PALETTE[i % len(PALETTE)] for i in range(len(values))]

    def _autopct(pct):
        return f"{pct:.1f}%" if pct >= 3 else ""

    wedges, texts, autotexts = ax.pie(
        values,
        labels=lbls,
        autopct=_autopct,
        startangle=90,
        counterclock=False,
        colors=colors,
        pctdistance=0.79 if doughnut else 0.62,
        wedgeprops=dict(
            width=0.42 if doughnut else 1.0,
            edgecolor=BG_COLOR,
            linewidth=1.5,
        ),
        textprops=dict(color=TEXT_COLOR, fontsize=10),
    )
    for t in autotexts:
        t.set_color(BG_COLOR)
        t.set_fontweight("bold")
        t.set_fontsize(9.5)
    ax.axis("equal")


def _draw_scatter(ax, labels, series):
    n = len(labels)
    try:
        xs = [float(x) for x in labels]
    except (TypeError, ValueError):
        xs = list(range(n))
        ax.set_xticks(xs)
        ax.set_xticklabels(labels)
        long_labels = any(len(x) > 4 for x in labels) or n > 8
        if long_labels:
            for tick in ax.get_xticklabels():
                tick.set_rotation(25)
                tick.set_ha("right")

    for idx, s in enumerate(series):
        ax.scatter(xs, s["values"], s=64, color=PALETTE[idx % len(PALETTE)],
                   edgecolors=BG_COLOR, linewidths=1.2, alpha=0.9,
                   label=s["name"], zorder=3)


@tool
def generate_chart_png(
        chart_type: Annotated[str, "图表类型：bar（柱状图）/ barh（横向柱状图）/ line（折线图）/ area（面积图）/ pie（饼图）/ doughnut（环形图）/ scatter（散点图）"],
        title: Annotated[str, "图表标题，例如：各品类销售额对比"],
        labels: Annotated[List[str], "分类标签列表：柱状图/折线图的 X 轴类目，或饼图各扇区名称，如 [\"数码电子\", \"运动鞋服\"]"],
        series: Annotated[List[Dict[str, Any]], "数据系列列表，每个元素形如 {\"name\": \"销售额\", \"values\": [1200, 860]}；多系列用于分组对比，饼图只取第一个系列"],
        filename: Annotated[str, "输出 PNG 文件名（可不含 .png 后缀，如 品类销售额柱状图）"],
        x_label: Annotated[str, "X 轴名称（可选，如：品类）"] = "",
        y_label: Annotated[str, "Y 轴名称（可选，如：销售额（元））"] = "",
        path: Annotated[str, "保存目录（可选，默认当前会话工作目录）"] = "",
        width: Annotated[float, "图片宽度（英寸，默认 10）"] = 10,
        height: Annotated[float, "图片高度（英寸，默认 6）"] = 6,
        dpi: Annotated[int, "图片分辨率 DPI（默认 150，越大越清晰）"] = 150,
        show_values: Annotated[bool, "柱状图/折线图是否在数据点上标注数值（默认 True）"] = True,
):
    """把真实数据渲染成 PNG 图表并保存到当前会话工作目录。

    适用场景：用户要求“画图 / 生成图表 / 可视化 / 生成 PNG 图片”（如柱状图、折线图、饼图、环形图、面积图、散点图）时使用。
    使用要求：
    1. 先用数据分析助手等拿到真实数据，再把类目和数值传入本工具，严禁编造占位数据。
    2. labels 与每个系列的 values 数量必须一一对应；多系列时每个系列都用 {"name": 名称, "values": [...]}。
    3. 生成后把图表保存为 .png 文件，不要回复“无法生成图片”。
    """
    monitor.report_tool("PNG图表生成工具", {
        "图表类型": chart_type,
        "标题": title,
        "文件名": filename,
        "系列数": len(series) if isinstance(series, list) else 0,
    })

    fig = None
    try:
        chart_key = _normalize_chart_type(chart_type)
        x_labels, parsed_series = _parse_series(labels, series)

        if not filename:
            filename = "chart"
        if not str(filename).lower().endswith(".png"):
            filename = f"{filename}.png"

        session_dir = get_session_context()
        if path and path != ".":
            full_input_path = str(Path(path) / filename)
        else:
            full_input_path = filename
        file_path = Path(resolve_path(full_input_path, session_dir))
        file_path.parent.mkdir(parents=True, exist_ok=True)

        _ensure_chinese_font()

        fig_w = max(6.0, min(float(width), 24.0))
        fig_h = max(4.0, min(float(height), 18.0))
        safe_dpi = max(72, min(int(dpi), 300))

        fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=safe_dpi)
        fig.patch.set_facecolor(BG_COLOR)

        if chart_key in ("pie", "doughnut"):
            _draw_pie(ax, x_labels, parsed_series, doughnut=(chart_key == "doughnut"))
        else:
            _style_axes(ax, grid_axis="x" if chart_key in ("barh", "scatter") else "y")
            if chart_key == "bar":
                _draw_bar(ax, x_labels, parsed_series, bool(show_values), horizontal=False)
            elif chart_key == "barh":
                _draw_bar(ax, x_labels, parsed_series, bool(show_values), horizontal=True)
            elif chart_key == "line":
                _draw_line(ax, x_labels, parsed_series, bool(show_values))
            elif chart_key == "area":
                _draw_area(ax, x_labels, parsed_series)
            elif chart_key == "scatter":
                _draw_scatter(ax, x_labels, parsed_series)
            if x_label:
                ax.set_xlabel(x_label, fontsize=11, color=MUTED_COLOR, labelpad=8)
            if y_label:
                ax.set_ylabel(y_label, fontsize=11, color=MUTED_COLOR, labelpad=8)
            if len(parsed_series) > 1:
                ax.legend(frameon=False, fontsize=10, loc="best")

        if title:
            ax.set_title(str(title), fontsize=16, fontweight="bold",
                         color=TEXT_COLOR, pad=16, loc="left")

        fig.savefig(str(file_path), dpi=safe_dpi, bbox_inches="tight",
                    facecolor=fig.get_facecolor(), pad_inches=0.25)

        size_kb = file_path.stat().st_size / 1024
        return (
            f"PNG图表文件 '{file_path}' 已成功生成并保存（{size_kb:.1f} KB）。"
            "用户可在页面交付物中预览与下载该图片。"
        )
    except Exception as e:
        logging.error("生成PNG图表失败: %s", e, exc_info=True)
        return f"生成PNG图表失败: {str(e)}"
    finally:
        if fig is not None:
            plt.close(fig)


# -------------------------- 本地测试 --------------------------
if __name__ == "__main__":
    test_dir = Path("./test_session_chart").resolve()
    test_dir.mkdir(parents=True, exist_ok=True)
    # 直接给上下文变量设置会话目录
    from api.context import set_session_context
    set_session_context(str(test_dir))

    print(generate_chart_png.invoke({
        "chart_type": "bar",
        "title": "各品类销售额对比",
        "labels": ["数码电子", "运动鞋服", "生活家电", "美妆护肤"],
        "series": [{"name": "销售额", "values": [34000, 12800, 9600, 7400]}],
        "x_label": "品类",
        "y_label": "销售额（元）",
        "filename": "品类销售额柱状图",
    }))
    print(generate_chart_png.invoke({
        "chart_type": "line",
        "title": "月度订单量趋势",
        "labels": ["1月", "2月", "3月", "4月", "5月", "6月"],
        "series": [
            {"name": "2025年", "values": [120, 132, 150, 143, 168, 190]},
            {"name": "2026年", "values": [135, 148, 162, 171, 185, 210]},
        ],
        "filename": "月度订单量趋势",
    }))
    print(generate_chart_png.invoke({
        "chart_type": "pie",
        "title": "品类销售额占比",
        "labels": ["数码电子", "运动鞋服", "生活家电", "美妆护肤"],
        "series": [{"name": "销售额", "values": [34000, 12800, 9600, 7400]}],
        "filename": "品类销售额占比",
    }))