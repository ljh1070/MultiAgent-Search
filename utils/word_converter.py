"""Markdown 转 PDF（不需要 Microsoft Word）。

使用 xhtml2pdf + ReportLab 生成 PDF，并自动嵌入 Windows 中文字体，
避免中文显示成方块，也不再依赖 Word COM。
"""

import io
import logging
import os
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus.frames import Frame
from xhtml2pdf.context import pisaContext
from xhtml2pdf.document import pisaStory
from xhtml2pdf.util import getBox
from xhtml2pdf.xhtml2pdf_reportlab import PmlBaseDoc, PmlPageTemplate

# 中文字体候选：优先使用单个 TTF，TTC 需要指定子字体索引
FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\simhei.ttf", None),
    (r"C:\Windows\Fonts\Deng.ttf", None),
    (r"C:\Windows\Fonts\msyh.ttc", 0),
    (r"C:\Windows\Fonts\simsun.ttc", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
]

FONT_NAME = "MultiAgentChinese"


def _register_chinese_font() -> str | None:
    """注册一个可用的中文字体，返回字体名；找不到则返回 None。"""
    if FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return FONT_NAME

    for font_path, subfont_index in FONT_CANDIDATES:
        if not os.path.exists(font_path):
            continue
        try:
            if subfont_index is None:
                font = TTFont(FONT_NAME, font_path)
            else:
                font = TTFont(FONT_NAME, font_path, subfontIndex=subfont_index)
            pdfmetrics.registerFont(font)
            logging.info("PDF 使用中文字体: %s", font_path)
            return FONT_NAME
        except Exception as e:
            logging.warning("加载字体失败 %s: %s", font_path, e)

    logging.warning("没有找到可用的中文字体，PDF 中文可能显示异常")
    return None


def convert_md_to_pdf(md_abs_path: Path, pdf_abs_path: Path) -> str:
    """把 Markdown 文件转换成 PDF，不依赖 Word。"""
    try:
        import markdown
    except ImportError:
        return "缺少依赖库，请安装: pip install markdown xhtml2pdf"

    try:
        md_content = md_abs_path.read_text(encoding="utf-8")
        html_body = markdown.markdown(
            md_content,
            extensions=["tables", "fenced_code", "sane_lists"],
        )

        font_name = _register_chinese_font() or "Helvetica"
        html_content = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
    @page {{ size: A4; margin: 2cm; }}
    body {{
        font-family: "{font_name}", sans-serif;
        font-size: 12pt;
        line-height: 1.6;
        color: #222;
    }}
    h1 {{ font-size: 22pt; margin: 0 0 14pt 0; }}
    h2 {{ font-size: 17pt; margin: 18pt 0 10pt 0; }}
    h3 {{ font-size: 14pt; margin: 14pt 0 8pt 0; }}
    p {{ margin: 0 0 8pt 0; }}
    ul, ol {{ margin: 0 0 8pt 18pt; }}
    li {{ margin-bottom: 3pt; }}
    table {{
        border-collapse: collapse;
        width: 100%;
        margin: 8pt 0 12pt 0;
    }}
    th, td {{
        border: 1px solid #888;
        padding: 6pt;
        vertical-align: top;
    }}
    th {{ background-color: #f0f0f0; }}
    code {{
        font-family: "Courier New", monospace;
        background-color: #f5f5f5;
    }}
    pre {{
        background-color: #f5f5f5;
        padding: 8pt;
        border: 1px solid #ddd;
        white-space: pre-wrap;
    }}
    blockquote {{
        border-left: 3pt solid #ccc;
        margin: 8pt 0;
        padding-left: 10pt;
        color: #555;
    }}
</style>
</head>
<body>
{html_body}
</body>
</html>"""

        pdf_abs_path.parent.mkdir(parents=True, exist_ok=True)

        context = pisaContext(str(pdf_abs_path.parent), debug=0)
        context.registerFont(font_name, [font_name])
        context = pisaStory(html_content, context=context)

        output = io.BytesIO()
        doc = PmlBaseDoc(
            output,
            pagesize=context.pageSize,
            author="",
            subject="",
            keywords=[],
            title=md_abs_path.stem,
            showBoundary=0,
            allowSplitting=1,
        )

        x, y, width, height = getBox("2cm 2cm -2cm -2cm", context.pageSize)
        body = PmlPageTemplate(
            id="body",
            frames=[
                Frame(
                    x,
                    y,
                    width,
                    height,
                    id="body",
                    leftPadding=0,
                    rightPadding=0,
                    bottomPadding=0,
                    topPadding=0,
                )
            ],
            pagesize=context.pageSize,
        )
        extra_templates = [
            template
            for name, template in context.templateList.items()
            if name != "body"
        ]
        doc.addPageTemplates([body, *extra_templates])
        doc.build(context.story)

        pdf_abs_path.write_bytes(output.getvalue())
        return f"成功转换: {pdf_abs_path} (xhtml2pdf 引擎)"
    except Exception as e:
        logging.error("Markdown 转 PDF 失败: %s", e, exc_info=True)
        return f"转换失败: {str(e)}"


# 兼容旧调用名
convert_md_to_pdf_via_word = convert_md_to_pdf
