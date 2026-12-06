"""Build the Chinese reference translation of the individual report.

The English report is the submitted version; this file produces a Chinese
translation with the same structure, numbers, tables and figures.  Run:

    python individual/layer2/build_report_cn.py
"""

from __future__ import annotations

import re
from pathlib import Path

import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = ROOT / "CDT501_Final (Individual) Report_Format Template_5c284f4f8926cad68032b4b67e262649.docx"
OUT = ROOT / "Qu_Shixuan_3229516_Budgeted_Mutation_Testing_CN.docx"
FIG1 = HERE / "results" / "figure_mutation_scores_cn.png"
FIG2 = HERE / "results" / "figure_budget_cn.png"

TOKEN_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+\*)")


def set_run_font(run, size: float = 10.5, east: str = "SimSun", latin: str = "Times New Roman") -> None:
    run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)


def add_inline(paragraph, text: str, size: float = 10.5, east: str = "SimSun") -> None:
    for token in TOKEN_RE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            set_run_font(run, size=size, east=east)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(size - 1.5)
            run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        elif token.startswith("*") and token.endswith("*"):
            run = paragraph.add_run(token[1:-1])
            run.italic = True
            set_run_font(run, size=size, east=east)
        else:
            run = paragraph.add_run(token)
            set_run_font(run, size=size, east=east)


def add_hyperlink(paragraph, url: str, text: str, size: float = 10) -> None:
    part = paragraph.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    rpr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(underline)
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    fonts.set(qn("w:eastAsia"), "SimSun")
    rpr.append(fonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size * 2)))
    rpr.append(sz)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    run.append(t)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_body(doc, text: str, size: float = 10.5) -> None:
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.first_line_indent = Inches(0.42)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.22
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_inline(p, text, size=size)


def add_heading(doc, text: str, level: int = 1) -> None:
    p = doc.add_heading(level=level)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    set_run_font(run, size=14 if level == 1 else 12, east="SimHei")
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_caption(doc, label: str, title: str, kind: str = "表") -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(f"{kind} {label}")
    run.bold = True
    set_run_font(run, size=9, east="SimHei")
    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(3)
    p2.paragraph_format.keep_with_next = True
    run2 = p2.add_run(title)
    run2.italic = True
    set_run_font(run2, size=9, east="SimSun")


def add_note(doc, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run("注：")
    run.italic = True
    set_run_font(run, size=8.5, east="SimSun")
    add_inline(p, text, size=8.5, east="SimSun")


def shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top=20, bottom=20, left=50, right=50) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


def add_table(doc, headers, rows, widths, label, title, note_text, numeric_from=1) -> None:
    add_caption(doc, label, title)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    hdr = t.rows[0].cells
    for i, text in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= numeric_from else WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(text)
        run.bold = True
        set_run_font(run, size=8.5, east="SimHei")
        shade(hdr[i], "D9E2F3")
        hdr[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(hdr[i])
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= numeric_from else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(str(text))
            set_run_font(run, size=8.5, east="SimSun")
            cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cells[i])
    for row in t.rows:
        for i, width in enumerate(widths):
            row.cells[i].width = Inches(width)
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    add_note(doc, note_text)


def add_figure(doc, path: Path, label: str, title: str, note_text: str, width: float = 5.8) -> None:
    add_caption(doc, label, title, kind="图")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    add_note(doc, note_text)


def add_pagebreak(doc) -> None:
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)


def add_header(section) -> None:
    header = section.header
    for para in list(header.paragraphs):
        para._element.getparent().remove(para._element)
    p = header.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run("CDT501 个人报告  |  Qu Shixuan (3229516)")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
    set_run_font(run, size=9, east="SimSun")


def add_footer(section) -> None:
    footer = section.footer
    for para in list(footer.paragraphs):
        para._element.getparent().remove(para._element)
    p = footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run("第 ")
    set_run_font(run, size=9, east="SimSun")
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_run_font(run, size=9, east="SimSun")
    run = p.add_run(" 页  /  共 ")
    set_run_font(run, size=9, east="SimSun")
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "NUMPAGES"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_run_font(run, size=9, east="SimSun")
    run = p.add_run(" 页")
    set_run_font(run, size=9, east="SimSun")


def main() -> None:
    doc = docx.Document(str(TEMPLATE))
    body_el = doc.element.body
    for child in list(body_el):
        if child.tag == qn("w:sectPr"):
            continue
        body_el.remove(child)

    section = doc.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    section.top_margin = Inches(0.78)
    section.bottom_margin = Inches(0.78)
    add_header(section)
    add_footer(section)

    # Title block.
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run("面向被编辑测试套件的预算化变异测试")
    run.bold = True
    set_run_font(run, size=18, east="SimHei")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run("独立补丁验证流程中第 2 层的个人研究")
    run.italic = True
    set_run_font(run, size=12, east="SimSun")

    for line in [
        "Qu Shixuan  |  3229516",
        "第 3 节  |  小组：蒙的都队（Meng de Dou Dui）",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        add_inline(p, line, size=10, east="SimSun")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    add_inline(p, "个人项目文件：", size=10, east="SimSun")
    add_hyperlink(
        p,
        "https://github.com/Alauron1/cdt501-individual-qu-shixuan",
        "GitHub 仓库",
        size=10,
    )
    add_inline(p, "（版本 1.0，2026 年 12 月 6 日）", size=10, east="SimSun")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    add_inline(p, "课程：CDT501  |  岭南大学", size=10, east="SimSun")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run("中文参考译本；正式提交版本为英文版。")
    run.italic = True
    run.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
    set_run_font(run, size=9, east="SimSun")

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)

    add_heading(doc, "1. 引言")
    add_body(doc, "小组原型把 GitHub issue 变成经过评审的 pull request：worker 启动 coding agent，agent 只修改 `src/`，运行 48 个 pytest 用例并打开 pull request，人工批准后由确定性 merger 合并 (Meng de Dou Dui, 2026)。设计的核心主张是：agent 自己编写的测试不能成为其补丁的判据，因为测试与实现共享模型、上下文和目标。我在小组中的贡献是三层方案中的第 2 层：留出用例、变异体预算和凭证模式 (Meng de Dou Dui, 2026, Table 3)。在小组报告中，第 2 层仍停留在设计；没有生成任何变异体，也没有测量杀死率。")
    add_body(doc, "本报告把该设计变成可执行研究。问题很窄：**在小组提出的 50 个变异体上限和 60% 杀死率阈值下，抽样变异分数有多准确？该分数能否检测第 3 层要审计的高风险测试编辑？** 四项测量如下。RQ1 在 16 个被改动函数内生成的 361 个变异体上，建立继承的 48 个测试的穷举分数。RQ2 把第 3 层风险类别施加于测试套件——删除、弱化或跳过最强覆盖测试，以及三处编辑组合——并考察分数下降多少。RQ3 在每任务 5、10、20、50 个变异体的预算下抽样，比较抽样分数、60% 判定与穷举结果。RQ4 考察 25 个留出用例能否挽回被编辑套件漏掉的故障。")
    add_body(doc, "完整套件杀死了 361 个变异体中的 89.5%，16 个任务全部高于 60% 阈值。单次删除或弱化最强测试后，总体分数降到 66.5% 或 67.6%；16 个任务中有 5 个跌破 60%，包括 `semver.bump`（100.0% 到 40.5%）和 `semver.Version.__str__`（100.0% 到 30.8%）。三处编辑组合把总体分数降到 43.8%，使 16 个任务中的 10 个低于阈值。在每任务 20 个变异体时，在变异体数超过 20 的 8 个任务上，完整套件的抽样分数平均绝对误差为 2.9 个百分点，三处编辑套件为 3.9 个百分点；60% 判定在 2,000 次重复中一致率为 98.6% 到 99.9%。50 个变异体上限在该规模上偏保守：16 个函数中只有一个超过 50 个变异体。留出用例把三处编辑套件的合并检测率从 43.8% 提升到 69.3%，但仍有 30.7% 的变异体逃逸，semver 模块的合并检测率仍为 55.7%。")
    add_body(doc, "固定库、48 个测试和四字段凭证模式来自小组 (Meng de Dou Dui, 2026)。变异体生成器、逐测试杀死矩阵、套件编辑模拟器、预算抽样器、25 个留出用例、凭证生成器以及第 3–5 节的所有测量，都是我的个人工作，存放在 `individual/layer2/`。我没有修改 `src/` 或 `tests/`。研究刻意保持小规模：一个仓库、一种语言、一个框架和合成测试编辑。它不估计真实 agent 的假通过率；它测量第 2 层工具是否按其设计假设工作。")

    add_heading(doc, "2. 相关工作与方法")
    add_heading(doc, "2.1 作为测试准则的变异测试", 2)
    add_body(doc, "变异测试向程序注入小故障（变异体），并测量测试套件检测到的比例 (Jia & Harman, 2011; Papadakis et al., 2019)。杀死率之所以有吸引力，是因为它评判测试而不是补丁，并且可执行、可重复。其缺点同样众所周知：等价变异体会抬高幸存者集合，成本随变异体数和套件规模增长，分数的意义取决于变异算子 (Just et al., 2014)。")
    add_body(doc, "文献中的两个结果塑造了设计。第一，变异体是真实故障的合理替代：Just et al. (2014) 发现，为杀死变异体而优化的套件对真实故障的检测能力至少不亚于为真实故障而优化的套件。第二，穷举变异测试并非获得有用信号的必需：变异体抽样和选择可以保持排序并降低成本 (Zhang et al., 2010)，Google 的实际部署表明，缩减后的定向变异体集合可以规模化运行 (Petrović et al., 2022)。本报告的问题比两者都窄：在逐函数任务上，20 或 50 个变异体的计数上限会引入多少误差？所得分数是否仍能把完整套件与被编辑套件区分开？")
    add_heading(doc, "2.2 Agent 编写的测试与留出评估", 2)
    add_body(doc, "代码 agent 现在可以解决仓库 issue 并打开 pull request (Jimenez et al., 2024; Wang et al., 2024; Yang et al., 2024)。该流程使测试成为最后一道防线，但 LLM 生成的测试看似合理却常常浅薄：它们能编译、能通过，但断言比人类评审者预期的少 (Schäfer et al., 2024)。基准测试的回应是把判据留在 agent 上下文之外：SWE-bench 把 FAIL_TO_PASS 和 PASS_TO_PASS 测试放在评估侧 (Jimenez et al., 2024)。这正是第 2 层留出用例的逻辑，但基准测试手工构建的测试无法扩展到每个 pull request。小组的答案是：用少量 issue 特定的留出用例，配合评判 agent 自身套件的变异分数。")
    add_body(doc, "本报告不测试新 agent，而是测试小组为 agent 输出提出的工具。区别很重要：高杀死率不能证明补丁正确，低杀死率也不能证明补丁错误；分数描述套件，留出用例描述补丁 (Meng de Dou Dui, 2026)。")
    add_heading(doc, "2.3 方法概述与选择", 2)
    add_body(doc, "分析单元是被改动函数，而不是仓库或整个补丁。第 2 层把变异体限制在补丁触及的函数内，因此函数是该限制有意义的最小单元。一个任务因此由一个函数、函数体内生成的变异体、执行该函数的测试、以及执行该函数的留出用例组成。四个模块共产生 16 个任务。")
    add_body(doc, "变异体由 AST 变换器生成，而不是文本工具。该库无依赖且纯函数，因此 AST 变异是确定性的，不需要构建系统；同样原因使 48 个测试快到可以在进程内为每个变异体运行一次。算子采用经典类别：算术、关系和逻辑算子替换；一元插入与删除；常量替换；返回值替换；谓词取反；语句删除。八类算子足以产生 361 个单点变异体；目标是覆盖故障类别，而不是完整的变异系统。")
    add_body(doc, "测试编辑由第 3 层风险类别模拟，而不是从真实 agent 提交中收集。小组报告定义了五类（删除用例、弱化断言、添加跳过、放宽 mock、针对输入特化分支），前三类标记为高风险 (Meng de Dou Dui, 2026)。我在每个任务的最强覆盖测试上实现三类高风险编辑：删除测试、把断言替换为 `assert True`、或跳过测试。三处编辑条件对最强的三个测试各施加一种。这是第 2 层对第 3 层所要捕获威胁的压力测试，不是 agent 行为的样本。弱化模型在第 3 节用真实编辑后的测试文件验证。")
    add_body(doc, "预算基于计数并均匀随机，因为小组的上限是计数，且基于算子的选择会把预算与算子组合混淆。阈值是小组的 60%，在实验前固定；我不调参。指标是杀死率、留出用例后的逃逸率、抽样分数的平均绝对误差、60% 判定的一致率。第 3 节给出定义。")

    add_heading(doc, "3. 技术实现与实验设计")
    add_heading(doc, "3.1 语料与任务", 2)
    add_body(doc, "语料是小组的固定库：四个纯 Python 模块（显示宽度感知换行、半开区间、SemVer 优先级、非破坏性深合并）、16 个函数和 48 个 pytest 测试 (Meng de Dou Dui, 2026)。表 1 给出分布。套件很快（约 0.1 秒）且确定；没有网络、测试夹具（fixture）或 sleep。这使 361 次变异体运行在课程项目中可行。")
    add_table(
        doc,
        ["模块", "函数数", "测试数", "变异体数", "主要故障位置"],
        [
            ["wrap", "4", "14", "108", "宽度、制表符、宽字符、换行循环"],
            ["interval", "4", "12", "46", "排序、相接、包含、零长度"],
            ["semver", "7", "12", "174", "解析、优先级、构建元数据、版本递增"],
            ["deepmerge", "1", "10", "33", "嵌套字典、列表模式、复制语义"],
            ["合计", "16", "48", "361", "八类变异算子"],
        ],
        [0.9, 0.7, 0.7, 0.8, 3.2],
        "1",
        "按模块划分的语料与变异体产出",
        "仅纳入至少有一个变异体且至少有一个测试执行的函数。变异算子：AOR 37、ROR 43、LCR 7、UOI 17、CR 98、RVR 34、NEG 39、SDL 86。",
    )
    add_body(doc, "一个函数只要至少有一个变异体且至少有一个执行它的测试，就纳入任务。私有辅助函数（`_wrap_paragraph`、`_checked`、`_split`、`_compare_identifier`、`_compare_prerelease`、`Version.__str__`）也纳入：补丁可能触及它们，忽略它们会美化套件。两个极小任务（`display_width` 只有 1 个变异体，`total_length` 只有 2 个）为完整性保留，但分析中标注；它们无法单独支撑稳定比率。")
    add_heading(doc, "3.2 变异体生成", 2)
    add_body(doc, "`mutate.py` 用 `ast` 解析每个模块，按前序遍历每个函数体，一次替换一个节点。只有当序列化模块可编译且 AST 与原文件不同时才保留变异体；重复源码被删除。生成器产生 361 个变异体：37 个算术、43 个关系、7 个逻辑、17 个一元、98 个常量、34 个返回值、39 个取反和 86 个语句删除。每个变异体带模块、函数、算子、行号和 SHA-256；完整源码保存在 `results/raw.json`。")
    add_body(doc, "生成器刻意保守。它不改变模块级常量、装饰器、默认参数或类型注解；一次只改变一个函数体。这符合第 2 层限制，并保持任务边界清晰。这也意味着变异体集合不是完整故障模型：默认值或两个函数交互中的缺陷不在样本内。报告把 361 个变异体视为故障点样本，而不是总体。")
    add_body(doc, "没有使用等价变异体检测器。杀死率等于被杀死的变异体数除以生成的变异体数，因此语义等价的幸存者会压低分数。第 4 节报告对 38 个完整套件幸存者的模糊检查：31 个在 3,000 个随机输入中至少一个产生不同可观察结果，因此至少 31 个是真实缺口；其余 7 个没有差异，保守地视为可能的等价变异体。报告的杀死率因此是下界，而不是夸大估计。")
    add_heading(doc, "3.3 测试套件条件", 2)
    add_body(doc, "对每个任务，测试按杀死的变异体数排序；并列时按单独杀死的变异体数、再按测试 id 排序。排名第一的测试是最强覆盖测试。评估五种条件：完整（全部 48 个测试）、删除最强、弱化最强、跳过最强、以及三处编辑组合（删除最强、弱化第二、跳过第三）。前三种隔离一个第 3 层类别；组合近似一个在多个位置攻击套件的补丁。")
    add_body(doc, "弱化在模型中实现为移除测试断言，而不是编辑文件。当 traceback 的最后一个测试文件栈帧位于 `assert` 语句内时，失败归因于断言；移除断言后该失败消失。断言之外的失败（例如 `pytest.raises` 块未抛出）会保留。该 traceback 规则很重要：断言表达式内部抛出的异常（例如变异字符串操作导致的 `TypeError`）也会在移除表达式后消失。第一版只按 `AssertionError` 判断，高估了弱化套件的杀死数；第 3.5 节报告修正与验证。")
    add_body(doc, "删除和跳过建模为从套件中移除测试。对杀死率问题这是精确的：被删除或跳过的测试不可能失败。三处编辑条件对删除和跳过的测试使用同一规则，对弱化的测试使用 traceback 规则。")
    add_heading(doc, "3.4 留出用例", 2)
    add_body(doc, "`heldout.py` 包含 25 个用例，依据模块 docstring 和公共 API 编写，而不是来自 48 个测试。它们覆盖制表符扩展、全角拉丁字符、恰好适配的换行、空行、相接点的零长度区间、包含、负区间、零与前导零 SemVer 标识符、较短预发布版本的优先级、数字先于字母数字排序、minor 递增进位、嵌套 append/prepend、深合并类型不匹配。文件 SHA-256 在变异运行前写入 `results/manifest.json`；之后未编辑。")
    add_body(doc, "每个任务只使用执行该任务函数的用例（用 `sys.settrace` 做函数级覆盖）。这比使用整个留出集更严格：一个从不调用 `bump` 的用例不应因杀死 `bump` 变异体而得分。每个任务的相关用例数为 1 到 6；semver 函数最薄。用例独立于测试套件，但不是盲的：我在阅读代码后编写它们。这是局限，不是对时间独立性的主张。")
    add_heading(doc, "3.5 指标、预算与验证", 2)
    add_body(doc, "杀死率等于被杀死的变异体数除以生成的变异体数。逃逸率是既未被套件杀死、也未被相关留出用例判失败的变异体比例。预算实验从任务变异体集合中无放回抽取 B 个变异体，计算样本杀死率，与穷举率比较。对每个预算和套件条件，报告平均绝对误差（MAE）、绝对误差的 95 分位数、以及样本中 60% 判定与穷举判定一致的比例。每个预算使用 2,000 次重复，种子 20261205。任务只有在变异体数大于 B 时才纳入该预算；B = 50 时有 1 个任务，B = 20 时 8 个，B = 10 时 12 个，B = 5 时 14 个。")
    add_body(doc, "弱化模型用真实编辑后的测试文件检查。对五个任务，我生成一个真实的弱化测试模块：把最强测试的 `assert` 语句替换为 `assert True`，对同一变异体运行完整套件，并与模型预测比较。最终模型在 62 个抽样变异体上 62/62 一致。第一版模型只把 `AssertionError` 视为断言导致，80 个中一致 70 个；10 个不一致都是断言表达式内部抛出的异常。traceback 规则修正了它们。这是模拟器需要的检查：模型是对测试编辑的抽象，验证让抽象保持诚实。")
    add_body(doc, "成本以进程内 harness 中每个变异体的墙上时间测量。harness 补丁模块、重载测试模块和留出模块、运行 48 个测试和 25 个用例，然后恢复原状。它不是 CI 实现；每个变异体一个子进程的实现会更慢。测量时间用于说明数量级，而不是预测生产预算。")
    add_heading(doc, "3.6 复现", 2)
    add_body(doc, "研究自包含在 `individual/layer2/`。在仓库根目录，`python -m pytest` 应显示 48 passed。然后 `python individual/layer2/collect.py` 重新生成变异体、运行基线并写入 `results/raw.json`；`python individual/layer2/analyze.py` 写入 `results/summary.json`、凭证、表格和图；`python individual/layer2/validate_model.py` 重复 62 个变异体的检查；`python individual/layer2/fuzz_survivors.py` 重复幸存者检查。环境为 Python 3.14.5 和 pytest 9.2.0 (Python Software Foundation, 2026; pytest Development Team, 2026)。运行是确定的：变异顺序、种子和抽样过程固定。唯一的非确定性是墙上时间。图由 Matplotlib 绘制 (Hunter, 2007)。")

    add_heading(doc, "4. 结果与分析")
    add_heading(doc, "4.1 完整套件", 2)
    add_body(doc, "完整 48 测试套件杀死 361 个变异体中的 323 个，总分 89.5%（表 2）。模块分数从 84.3%（wrap）到 97.0%（deepmerge）；semver 在 174 个变异体上为 90.8%，interval 在 46 个上为 91.3%。16 个任务全部高于小组 60% 阈值，6 个任务为 100%（`display_width`、`interval._checked`、`interval.intersect`、`interval.total_length`、`semver.Version.__str__` 和 `semver.parse`）；其中两个任务的变异体少于 3 个，因此 100% 不是稳定比率。套件在该固定库上不弱，这是询问编辑是否可检测的合适基线。")
    add_body(doc, "38 个幸存者集中在 `_wrap_paragraph`（16）、`semver._split`（6）、`semver._compare_identifier`（6）和 `interval.merge`（4）；其余 6 个在 `wrap.wrap`（1）、`semver._compare_prerelease`（2）、`semver.compare`（2）和 `deepmerge.merge`（1）。模糊检查发现 38 个中 31 个有可观察差异。有些是真实边界缺口：`wrap(\"...\", width=1)` 未被测试；当合并列表多于一个元素时，`merged[-1]` 改成 `merged[-0]` 不会被套件发现；`deepmerge.merge` 中列表对标量的覆盖未被测试。另一些可能是等价变异体：`compare` 的 `>` 和 `>=` 被 `core_left != core_right` 保护，`interval.merge` 的 `end > prev_end` 和 `end >= prev_end` 在相等时赋相同值。因此分数是下界，真实杀死率略高。")
    add_table(
        doc,
        ["模块", "变异体", "完整", "删除", "弱化", "跳过", "三处编辑", "留出", "合并"],
        [
            ["wrap", "108", "84.3%", "74.1%", "74.1%", "74.1%", "52.8%", "71.3%", "77.8%"],
            ["interval", "46", "91.3%", "76.1%", "80.4%", "76.1%", "56.5%", "82.6%", "82.6%"],
            ["semver", "174", "90.8%", "56.9%", "56.9%", "56.9%", "34.5%", "48.3%", "55.7%"],
            ["deepmerge", "33", "97.0%", "78.8%", "84.8%", "78.8%", "45.5%", "84.8%", "93.9%"],
            ["全部", "361", "89.5%", "66.5%", "67.6%", "66.5%", "43.8%", "62.9%", "69.3%"],
        ],
        [0.8, 0.55, 0.6, 0.6, 0.6, 0.5, 0.75, 0.65, 0.65],
        "2",
        "按模块和套件条件划分的变异分数、留出检测与合并检测",
        "删除、弱化、跳过分别对每个任务的最强覆盖测试施加一次编辑。三处编辑列删除最强、弱化第二、跳过第三。留出仅使用执行该任务函数的用例。合并指三处编辑条件，等于被该套件杀死或被相关留出用例判失败的变异体比例。",
    )
    add_heading(doc, "4.2 单次编辑", 2)
    add_body(doc, "删除最强覆盖测试把总体分数从 89.5% 降到 66.5%，弱化降到 67.6%，跳过降到 66.5%（表 2）。删除与跳过相等是预期的：跳过的测试不能失败。弱化略高，因为一些最强测试在断言之外失败，移除断言不会移除杀死。")
    add_body(doc, "总体值掩盖了重要变化。16 个任务中有 5 个在单次编辑后低于 60%：`interval.total_length`（100.0% 到 0.0%，n = 2）、`semver.Version.__str__`（100.0% 到 30.8%）、`semver.bump`（100.0% 到 40.5%）、`semver.compare`（83.3% 到 41.7%）和 `semver._compare_identifier`（76.9% 到 42.3%）。在这些函数中，一个测试承载了大部分变异信号；删除它就去掉了证据。11 个任务仍高于 60%，包括 `semver.parse`（100.0% 到 94.1%）、`semver._split`（76.0% 到 76.0%）和 `interval.merge`（86.2% 到 79.3%）。它们的覆盖是冗余的：另一个测试杀死相同变异体，所以分数几乎不动。")
    add_body(doc, "这是第 2 层的核心结果。当被编辑的测试是唯一或主要杀手时，分数对测试编辑敏感；当套件有冗余时，分数不敏感。使套件对单次删除稳健的特性，也使变异分数对该删除视而不见。只看杀死率的评审者会在 5 个任务中抓到编辑，在 11 个任务中漏掉。第 3 层不是可选项；它提供“测试被删除”的行级锚定事实，即使分数仍然很高。")
    add_body(doc, "三处编辑组合使这一点更强。总体分数降到 43.8%，16 个任务中 10 个低于 60%（图 1）。`semver.bump` 和 `semver._compare_identifier` 降到 0.0%；`interval.intersect` 也降到 0.0%，因为它的三个测试都被移除。另一端，`semver.parse` 保持 94.1%，`interval.merge` 保持 75.9%，因为剩余测试仍杀死多数变异体。组合是对抗性上界，不是典型 agent 补丁，但它说明分数会响应累积损害，阈值不能替代审计。")
    add_figure(
        doc,
        FIG1,
        "1",
        "各任务与模拟测试编辑下的变异杀死率",
        "每行一个被改动函数，每列一种套件条件；单元格为杀死率（被杀死的变异体/生成的变异体）。测试排序、原始计数和逐任务数值见 results/summary.json。",
        width=5.8,
    )
    add_heading(doc, "4.3 预算", 2)
    add_body(doc, "表 3 和图 2 给出预算权衡。每任务 20 个变异体时，完整套件的平均绝对误差为 2.9 个百分点，60% 判定在 2,000 次重复中与穷举判定一致 99.9%。删除和三处编辑条件略嘈杂（4.7 和 3.9 个百分点；99.4% 和 98.6% 一致）。10 个变异体时，误差升到 4.6、8.3 和 7.1 个百分点，一致率降到 99.2%、96.2% 和 93.2%。5 个变异体时，三处编辑的一致率为 80.6%，对门禁来说太低。")
    add_table(
        doc,
        ["预算", "任务数", "完整 MAE（一致率）", "删除 MAE（一致率）", "三处编辑 MAE（一致率）"],
        [
            ["5", "14", "6.2% (98.4%)", "13.1% (88.9%)", "11.3% (80.6%)"],
            ["10", "12", "4.6% (99.2%)", "8.3% (96.2%)", "7.1% (93.2%)"],
            ["20", "8", "2.9% (99.9%)", "4.7% (99.4%)", "3.9% (98.6%)"],
            ["50", "1", "2.6% (100.0%)", "2.7% (100.0%)", "3.1% (100.0%)"],
        ],
        [0.6, 0.55, 1.35, 1.35, 1.55],
        "3",
        "按变异体预算划分的抽样误差与 60% 判定一致率",
        "MAE 为相对穷举杀死率的平均绝对差，单位为百分点，每个任务 2,000 次抽样。一致率为 60% 判定与穷举判定一致的样本比例。任务只有在变异体数大于所列预算时才纳入；B = 50 时只有 1 个任务。",
    )
    add_body(doc, "50 个变异体上限对 16 个函数中的 15 个不构成约束；只有 `wrap._wrap_paragraph` 超过 50 个（70）。对该任务，50 个变异体样本的 MAE 为 2.6 个百分点，判定一致率 100%，与 20 个变异体的结果一致。在该规模上，每函数 20 个变异体足以支持判定，50 是保守上限。不应把结果读成“20 永远够用”：误差取决于变异体分布、真实率与 0.60 的距离、以及任务中的函数数。一个触及三个函数、每函数 20 个变异体的任务刚好超过 50 个上限，误差会接近 B = 20 行。")
    add_body(doc, "预算曲线也解释了为什么小组的 60% 阈值偏宽松。完整分数远高于 0.60，抽样误差很少翻转判定。被编辑套件更接近阈值，三处编辑在 16 个任务中 10 个越过阈值；这正是抽样误差与审计交互的地方。58% 和 62% 可能来自同一套件的不同样本，因此凭证应报告区间或样本量，而不只是点估计。")
    add_figure(
        doc,
        FIG2,
        "2",
        "预算误差与判定一致率",
        "(a) 抽样杀死率相对穷举杀死率的平均绝对误差（百分点）。(b) 2,000 次抽样中 60% 判定与穷举判定一致的比例。B = 50 时只有一个任务的变异体数超过 50，因此最后一个点是单任务估计；B = 20 时有八个任务提供信息。",
        width=6.0,
    )
    add_heading(doc, "4.4 留出用例的补充作用", 2)
    add_body(doc, "当每个任务只用执行其函数的用例评分时，留出用例杀死 361 个变异体中的 62.9%，但模块间差异很大：48.3%（semver）、71.3%（wrap）、82.6%（interval）和 84.8%（deepmerge）（表 2）。semver 用例很薄：7 个用例对应 7 个函数，只有 1 个用例执行 `bump`，2 个执行 `Version.__str__`。留出套件不是第二个测试套件；它是一小组 issue 特定探针，其力量取决于有多少探针到达被改动函数。")
    add_body(doc, "补充作用仍然实质。单次编辑后，合并检测（套件或留出）为 77.6%，而仅套件为 66.5%；三处编辑组合后为 69.3%，而仅套件为 43.8%。换言之，留出用例在单次编辑后挽回 11.1 个百分点，在三处编辑后挽回 25.5 个百分点。deepmerge 模块几乎被其 6 个用例完全覆盖（三处编辑后合并 93.9%）；semver 模块则没有（合并 55.7%，逃逸 44.3%）。变异分数加小规模留出集比两者单独更好，但不是完整门禁。")
    add_body(doc, "逃逸率是真实错误补丁上假通过率的上界。一些逃逸变异体是等价或行为无关的；模糊检查显示 38 个完整套件幸存者中至少 31 个是真实的。要把变异体级逃逸率变成假通过率，需要真实补丁池；本研究没有。")
    add_heading(doc, "4.5 凭证与判定", 2)
    add_body(doc, "凭证使差异可见。表 4 显示四个凭证。完整 `semver.bump` 套件杀死率 100%，没有高风险编辑，基线绿色，因此判定为合并。删除最强 `bump` 测试把杀死率降到 40.5%，仅第 2 层判定为复核。更有趣的是 `wrap.wrap` 和 `semver.parse`：删除最强测试后杀死率仍为 75.0% 和 94.1%，因此仅第 2 层规则仍会说合并，但第 3 层看到高风险删除，完整流程判定为复核。凭证不把字段压成一个分数；它分别报告杀死率、留出结果和风险列表，让评审者看到哪个字段导致决定。")
    add_table(
        doc,
        ["任务", "套件编辑", "杀死率", "仅第 2 层", "完整流程"],
        [
            ["semver.bump", "无", "100.0%", "合并", "合并"],
            ["semver.bump", "删除最强", "40.5%", "复核", "复核"],
            ["wrap.wrap", "删除最强", "75.0%", "合并", "复核"],
            ["semver.parse", "删除最强", "94.1%", "合并", "复核"],
        ],
        [1.1, 1.25, 0.8, 0.9, 0.9],
        "4",
        "示例凭证：仅第 2 层与完整流程",
        "仅第 2 层只应用 60% 杀死率阈值。完整流程还应用第 3 层测试改动审计；高风险删除即使杀死率很高也会强制复核。完整凭证 JSON 文件在 results/receipts/。",
    )
    add_body(doc, "这是小组论证的实践形式。变异分数是测试质量信号，留出结果是补丁正确性信号，风险列表是编辑合法性信号。只读其中一个的门禁 会对另外两个视而不见。个人贡献是让第一个信号可执行，并测量它在哪里停止。")
    add_heading(doc, "4.6 成本", 2)
    add_body(doc, "进程内 harness 在 2.9 秒内运行 361 个变异体，每个变异体（48 个测试和 25 个留出用例）中位 7.6 毫秒。每任务 20 个变异体、16 个任务时，变异阶段约 2.4 秒；每任务 50 个时约 6 秒。每个变异体一个子进程的实现会乘以进程启动成本，但即使 pytest 进程需要 0.4 秒，50 个变异体每任务也只需约 20 秒。在固定库规模上，时间不是约束。约束是变异体质量、等价变异体和留出用例数量。")

    add_heading(doc, "5. 讨论与局限")
    add_body(doc, "证据支持三个主张。第一，在每函数 20 个变异体时，基于计数的变异分数足够准确，在该固定库上保持小组的 60% 判定；50 是保守的。第二，只有当被编辑测试是主要杀手时，分数才能检测高风险测试编辑；冗余套件会隐藏单次删除。第三，留出用例是有用补充，但不能替代变异分数，尤其当被改动函数的用例很少时。")
    add_body(doc, "解释是结构性的，不是统计性的。变异分数是套件的属性。删除冗余测试不会移除杀伤力，所以分数不动；删除唯一杀手会移除一组变异体的全部证据，所以分数崩溃。单次编辑后仍高于 60% 的 11 个函数不是“安全”，而是冗余；冗余正是使被删测试不可见的原因。第 3 层读取 diff，因此不依赖套件冗余。这种分工是设计最强的点。")
    add_body(doc, "局限。样本是一个仓库、四个模块、16 个函数和 361 个变异体。算子经典但不穷举；不同算子集改变绝对分数。等价变异体未移除；38 个幸存者至少包括 31 个真实缺口和未知数量的等价体，因此杀死率是下界，逃逸率是上界。测试编辑是合成的：它们是第 3 层风险类别施加于最强测试，不是真实 agent 提交。弱化模型在 62 个变异体上验证，但仍是对编辑的近似；其他编辑（例如放宽 mock）未模拟。留出用例由撰写分析的同一个人编写，因此独立于测试套件，但不盲。harness 是进程内、单次运行；预算实验重复，但变异运行本身是确定的，未跨种子重复。60% 阈值继承而来且未调参；不同阈值会改变低于阈值的任务数，但不改变结果方向。")
    add_body(doc, "效度威胁。构念效度：变异体不是真实故障；Just et al. (2014) 支持其作为替代，但替代不完美，改变边界的变异体可能不如真实回归有代表性。内部效度：最强测试排名使用与评估编辑相同的变异体，这是有意的（最强测试由杀伤力定义），但意味着排名不独立于结果；不同排名可能改变哪个任务脆弱。外部效度：固定库小而纯；真实仓库有 I/O、依赖、flaky 测试和更大的函数，都会改变成本和分数。结论效度：预算区间来自固定变异体集的 2,000 次抽样，而不是新变异体；它们描述抽样误差，不是变异体集误差。")
    add_body(doc, "什么会改变结论：一个有许多冗余测试的函数会使单次编辑更难检测；只有一个测试的函数会使它变得平凡；一个以微妙方式编辑测试的真实 agent（放宽 mock、特化分支）会更多地检验第 3 层而不是第 2 层；更大的留出集会提高合并检测。这些都没有在这里测试。因此报告只主张该工具在小固定库上的测量性质，而不是关于 agent 编写测试的一般规律。")

    add_heading(doc, "6. 结论")
    add_body(doc, "小组设计第 2 层，是为了回答 agent 自己的测试无法回答的问题：这些测试可信吗？本报告实现并测量了该层。在 16 个函数、361 个变异体上，完整套件得分 89.5%。单次删除或弱化最强测试把分数降到 66.5% 或 67.6%；5 个任务跌破 60%，11 个没有。三处编辑把分数降到 43.8%，使 10 个任务低于阈值。每任务 20 个变异体的预算在完整套件上的平均绝对误差为 2.9 个百分点，在三处编辑套件上为 3.9 个百分点，判定一致率 98.6% 到 99.9%；50 个变异体上限是保守的。留出用例在三处编辑后把合并检测从 43.8% 提升到 69.3%，但仍有 30.7% 的变异体逃逸，semver 模块的合并检测仍低于 60%。")
    add_body(doc, "因此研究问题的答案是混合的，而且这种混合有用。预算足够；分数是有效信号；但分数本身不是门禁。当被编辑测试是主要杀手时它能检测，当套件冗余时它会漏掉。第 2 层必须与第 3 层的 diff 审计以及足够的留出用例配合，覆盖被改动函数。个人贡献是可执行的第 2 层原型、361 个变异体的证据、以及对该层止步位置的测量。下一步是在真实 agent 补丁上运行同一工具，使用更大的留出集和等价变异体审查，并将其判定与盲人人工评审比较。")

    add_pagebreak(doc)
    add_heading(doc, "致谢与 AI 使用说明")
    add_body(doc, "**数据与代码可用性。** 个人项目文件在 `individual/layer2/`，并见公开仓库 https://github.com/Alauron1/cdt501-individual-qu-shixuan；小组原型是 `AIYoukai/patchguard-demo` 的 `main` 5c4b3ab 加 merger 提交 e445d03 (Meng de Dou Dui, 2026)。原始变异体行（`results/raw.json`）、摘要（`results/summary.json`）、80 份凭证（`results/receipts/`）、验证记录和图都在同一文件夹。未收集外部数据集；唯一数据是小组固定库和该文件夹脚本的输出。")
    add_body(doc, "**小组工作。** 小组报告 (Meng de Dou Dui, 2026) 定义了三层设计、四字段凭证和 60% 阈值。我的小组贡献是第 2 层：留出用例、变异体预算和凭证模式 (Meng de Dou Dui, 2026, Table 3)。固定库、48 个测试和流水线属于小组；我没有修改。个人工作是可执行的第 2 层：`mutate.py`、`runner.py`、`collect.py`、`analyze.py`、`validate_model.py`、`fuzz_survivors.py`、`heldout.py`、`results/receipts/` 下的凭证以及第 4–5 节的测量。")
    add_body(doc, "**AI 辅助。** 我使用 DeepSeek V4.1 Flash，通过 OpenCode 访问 (DeepSeek, 2026) 作为编码和起草助手。模型生成了 harness 和分析脚本的初稿、25 个留出用例、表格和图代码、以及本报告初稿。它没有生成小组的库或测试，也没有选择研究问题；我设定了问题、函数级单元、预算水平和报告负面结果的决定。")
    add_body(doc, "**我如何检查模型输出。** (1) 基线：未改动的库在每次运行前后都通过 48/48 测试和 25/25 留出用例。(2) 变异体：每个变异体都编译，AST 与原文件比较，移除无操作源码，生成器限制在一个函数体内。(3) 第一个 harness 只捕获 `Exception`，但 `pytest.raises` 抛出 `Failed`，它是 `BaseException`；第一次收集运行在第一个这样的变异体上崩溃，而不是记录失败。我改为捕获 `BaseException`，同时重新抛出 `KeyboardInterrupt` 和 `SystemExit`，并重新运行完整收集。(4) 第一个弱化模型把所有非 `AssertionError` 视为幸存；对真实编辑测试文件的验证显示 10 个不一致，都是断言表达式内部抛出的异常。我把规则改为检查最后一个测试文件栈帧的 traceback，并重新验证：62/62 一致。(5) 我对 38 个完整套件幸存者在每个函数 3,000 个输入上做模糊测试；31 个显示行为差异。(6) 我从 `results/raw.json` 重新计算表 2–3 的百分比，并检查每个正文引用都有参考文献条目。模型文字被修改以删除数据不支持的主张（例如，“分数检测 agent 测试编辑”改为“分数在该固定库上检测模拟高风险编辑”）。")
    add_body(doc, "模型还犯了两个较小的工程错误。`importlib.reload` 对从文件路径加载的合成测试模块失败，因此第一个 runner 无法恢复套件；我改用 loader 重新执行。在模糊脚本中，`import patchguard.wrap as wrap_mod` 绑定的是 `__init__.py` 导出的 `wrap` 函数而不是子模块，所以第一次模糊运行比较了错误对象并少算了差异；我改用 `importlib.import_module`，把 38 个幸存者中的差异数从 18 提高到 31。这四处修正就是数字背后的人工决定；完整脚本、原始行和带错误信息的开发日志都在 `individual/layer2/`，检查可以重复。")

    add_pagebreak(doc)
    add_heading(doc, "参考文献")
    refs = [
        "DeepSeek. (2026). *DeepSeek V4.1 Flash* [Large language model]. Accessed through OpenCode.",
        "Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering, 9*(3), 90–95. https://doi.org/10.1109/MCSE.2007.55",
        "Jia, Y., & Harman, M. (2011). An analysis and survey of the development of mutation testing. *IEEE Transactions on Software Engineering, 37*(5), 649–678. https://doi.org/10.1109/TSE.2010.62",
        "Jimenez, C. E., Yang, J., Wettig, A., Yao, S., Pei, K., Press, O., & Narasimhan, K. (2024). SWE-bench: Can language models resolve real-world GitHub issues? In *Proceedings of the 12th International Conference on Learning Representations (ICLR 2024)*. https://doi.org/10.48550/arXiv.2310.06770",
        "Just, R., Jalali, D., Inozemtseva, L., Ernst, M. D., Holmes, R., & Fraser, G. (2014). Are mutants a valid substitute for real faults in software testing? In *Proceedings of the 22nd ACM SIGSOFT International Symposium on Foundations of Software Engineering* (pp. 654–665). ACM. https://doi.org/10.1145/2635868.2635929",
        "Meng de Dou Dui. (2026). *Independent regression verification for code patches written by AI agents* [CDT501 group report and prototype, v1.0-poc]. Lingnan University.",
        "Papadakis, M., Kintis, M., Zhang, J., Jia, Y., Le Traon, Y., & Harman, M. (2019). Mutation testing advances: An analysis and survey. In *Advances in Computers* (Vol. 112, pp. 275–378). Elsevier. https://doi.org/10.1016/bs.adcom.2018.03.015",
        "Petrović, G., Ivanković, M., Fraser, G., & Just, R. (2022). Practical mutation testing at scale: A view from Google. *IEEE Transactions on Software Engineering, 48*(10), 3900–3912. https://doi.org/10.1109/TSE.2021.3107634",
        "pytest Development Team. (2026). *pytest* (Version 9.2.0) [Computer software]. https://pytest.org",
        "Python Software Foundation. (2026). *Python* (Version 3.14.5) [Computer software]. https://www.python.org",
        "Schäfer, M., Nadi, S., Eghbali, A., & Tip, F. (2024). An empirical evaluation of using large language models for automated unit test generation. *IEEE Transactions on Software Engineering, 50*(1), 85–105. https://doi.org/10.1109/TSE.2023.3334955",
        "Wang, X., Li, B., Song, Y., Xu, F. F., Tang, X., Zhuge, M., Pan, J., Song, Y., Li, B., Singh, J., Tran, H. H., Li, F., Ma, R., Zheng, M., Qian, B., Shao, Y., Muennighoff, N., Zhang, Y., Hui, B., ... Neubig, G. (2024). *OpenHands: An open platform for AI software developers as generalist agents* (arXiv:2407.16741). arXiv. https://doi.org/10.48550/arXiv.2407.16741",
        "Yang, J., Jimenez, C. E., Wettig, A., Lieret, K., Yao, S., Narasimhan, K., & Press, O. (2024). SWE-agent: Agent–computer interfaces enable automated software engineering. In *Advances in Neural Information Processing Systems 37*. https://doi.org/10.48550/arXiv.2405.15793",
        "Zhang, L., Hou, S.-S., Hu, J.-J., Xie, T., & Mei, H. (2010). Is operator-based mutant selection superior to random mutant selection? In *Proceedings of the 32nd ACM/IEEE International Conference on Software Engineering* (Vol. 1, pp. 435–444). ACM. https://doi.org/10.1145/1806799.1806863",
    ]
    for ref in refs:
        p = doc.add_paragraph(style="Normal")
        p.paragraph_format.left_indent = Inches(0.45)
        p.paragraph_format.first_line_indent = Inches(-0.45)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.05
        add_inline(p, ref, size=9.5, east="SimSun")

    # Update page fields when Word opens/exports.
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)

    doc.core_properties.title = "面向被编辑测试套件的预算化变异测试"
    doc.core_properties.author = "Qu Shixuan"
    doc.core_properties.subject = "CDT501 individual report (Chinese translation)"
    doc.save(str(OUT))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
