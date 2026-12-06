"""Build the individual report as a .docx from the template.

The text is kept in this file so the report is reproducible from the same
repository as the experiment.  Run:

    python individual/layer2/build_report.py
"""

from __future__ import annotations

import re
from pathlib import Path

import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = ROOT / "CDT501_Final (Individual) Report_Format Template_5c284f4f8926cad68032b4b67e262649.docx"
OUT = ROOT / "Qu_Shixuan_3229516_Budgeted_Mutation_Testing.docx"
FIG1 = HERE / "results" / "figure_mutation_scores.png"
FIG2 = HERE / "results" / "figure_budget.png"

TOKEN_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+\*)")


def set_run_font(run, name: str = "Times New Roman", size: float | None = None) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), "SimSun")
    if size is not None:
        run.font.size = Pt(size)


def add_inline(paragraph, text: str, size: float = 11, bold: bool = False) -> None:
    for token in TOKEN_RE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            set_run_font(run, size=size)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(size - 1.5)
            run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        elif token.startswith("*") and token.endswith("*"):
            run = paragraph.add_run(token[1:-1])
            run.italic = True
            set_run_font(run, size=size)
        else:
            run = paragraph.add_run(token)
            if bold:
                run.bold = True
            set_run_font(run, size=size)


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


def body(doc, text: str, indent: bool = True, space_after: float = 4) -> None:
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.first_line_indent = Inches(0.4) if indent else None
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.08
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_inline(p, text)


def heading(doc, text: str, level: int = 1) -> None:
    p = doc.add_heading(level=level)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    set_run_font(run, size=13 if level == 1 else 11.5)
    run.font.color.rgb = RGBColor(0, 0, 0)


def caption(doc, label: str, title: str, kind: str = "Table") -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(f"{kind} {label}")
    run.bold = True
    set_run_font(run, size=9.5)
    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(3)
    p2.paragraph_format.keep_with_next = True
    run2 = p2.add_run(title)
    run2.italic = True
    set_run_font(run2, size=9.5)


def note(doc, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run("Note. ")
    run.italic = True
    set_run_font(run, size=8.5)
    add_inline(p, text, size=8.5)


def shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top=30, bottom=30, left=60, right=60) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


def table(doc, headers, rows, widths, label, title, note_text, numeric_from=1) -> None:
    caption(doc, label, title)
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
        set_run_font(run, size=8.5)
        shade(hdr[i], "D9E2F3")
        hdr[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(hdr[i], top=15, bottom=15)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= numeric_from else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(str(text))
            set_run_font(run, size=8.5)
            cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cells[i], top=15, bottom=15)
    for row in t.rows:
        for i, width in enumerate(widths):
            row.cells[i].width = Inches(width)
    # Repeat the header if the table breaks.
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    note(doc, note_text)


def figure(doc, path: Path, label: str, title: str, note_text: str, width: float = 6.3) -> None:
    caption(doc, label, title, kind="Figure")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    note(doc, note_text)


def code_block(doc, lines: list[str], label: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run(label)
    run.italic = True
    set_run_font(run, size=8.5)
    p.paragraph_format.keep_with_next = True
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_together = True
        p.paragraph_format.keep_with_next = i < len(lines) - 1
        run = p.add_run(line if line else " ")
        run.font.name = "Consolas"
        run.font.size = Pt(8.5)
        p_pr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "F2F2F2")
        p_pr.append(shd)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_page_number_footer(section) -> None:
    footer = section.footer
    for para in list(footer.paragraphs):
        para._element.getparent().remove(para._element)
    p = footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run("Page ")
    set_run_font(run, size=8.5)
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
    set_run_font(run, size=9)
    run = p.add_run(" of ")
    set_run_font(run, size=8.5)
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
    set_run_font(run, size=9)


def add_header(section) -> None:
    header = section.header
    for para in list(header.paragraphs):
        para._element.getparent().remove(para._element)
    p = header.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run("CDT501 Individual Report  |  Qu Shixuan (3229516)")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
    set_run_font(run, size=9)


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
    add_page_number_footer(section)
    add_header(section)

    # Title block.
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run("Budgeted Mutation Testing Against Edited Test Suites")
    run.bold = True
    set_run_font(run, size=17)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run("An Individual Study of Layer 2 in an Independent Patch-Verification Pipeline")
    run.italic = True
    set_run_font(run, size=11.5)

    for line in [
        "Qu Shixuan  |  3229516",
        "Section: 3  |  Group: 蒙的都队 (Meng de Dou Dui)",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        add_inline(p, line, size=9.5)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    add_inline(p, "Individual project files: ", size=9.5)
    add_hyperlink(
        p,
        "https://github.com/Alauron1/cdt501-individual-qu-shixuan",
        "GitHub repository",
        size=9.5,
    )
    add_inline(p, " (version 1.0, 6 December 2026)", size=9.5)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    add_inline(p, "Course: CDT501  |  Lingnan University", size=9.5)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)

    heading(doc, "1. Introduction")
    body(
        doc,
        "The group prototype turns a GitHub issue into a reviewed pull request: a worker starts a coding agent, the agent patches `src/` only, runs the 48-case pytest suite and opens a pull request, and a deterministic merger runs after human approval (Meng de Dou Dui, 2026). The design's central claim is that the agent's own tests cannot be the criterion for its own patch, because the tests and the implementation share a model, a context and an objective. My group contribution was Layer 2 of the three-layer answer: the held-out cases, the mutant budget and the credential schema (Meng de Dou Dui, 2026, Table 3). In the group report Layer 2 remained a design; no mutant was generated and no kill rate was measured.",
    )
    body(
        doc,
        "This report turns that design into an executable study. The question is narrow: **under the 50-mutant cap and the 60% kill-rate threshold proposed by the group, how accurate is a sampled mutation score, and does the score detect the high-risk test edits that Layer 3 is meant to audit?** Four measurements follow. RQ1 establishes the exhaustive score of the inherited 48-test suite on 361 mutants generated inside 16 touched functions. RQ2 applies the Layer 3 risk classes to the suite — delete, weaken or skip the strongest covering test, and a three-edit combination — and asks how far the score falls. RQ3 samples mutants at budgets of 5, 10, 20 and 50 per task and compares the sampled score and the 60% verdict with the exhaustive result. RQ4 asks whether 25 held-out cases recover the faults that an edited suite misses.",
    )
    body(
        doc,
        "The intact suite kills 89.5% of the 361 mutants, and all 16 tasks are above the 60% threshold. A single deleted or weakened strongest test lowers the overall score to 66.5% or 67.6%; five of the 16 tasks cross below 60%, including `semver.bump` (100.0% to 40.5%) and `semver.Version.__str__` (100.0% to 30.8%). The three-edit combination lowers the overall score to 43.8% and puts 10 of 16 tasks below the threshold. At 20 mutants per task, the mean absolute error of the sampled score is 2.9 percentage points on the intact suite and 3.9 points on the three-edit suite, over the eight tasks with more than 20 mutants; the 60% verdict agrees in 98.6% to 99.9% of 2,000 replicates. The 50-mutant cap is conservative at this scale: only one of the 16 functions has more than 50 mutants. Held-out cases raise combined detection of the three-edit suite from 43.8% to 69.3%, but 30.7% of mutants still escape, and the semver module remains at 55.7% combined.",
    )
    body(
        doc,
        "The fixture library, its 48 tests and the four-field credential schema are the group's (Meng de Dou Dui, 2026). The mutation generator, the per-test kill matrix, the suite-edit simulator, the budget sampler, the 25 held-out cases, the receipt emitter and every measurement in Sections 3–5 are my own individual work, stored in `individual/layer2/`. I did not edit `src/` or `tests/`. The study is deliberately small: one repository, one language, one framework and synthetic test edits. It does not estimate a real agent's false-pass rate; it measures whether the Layer 2 instrument behaves as its design assumes.",
    )

    heading(doc, "2. Related work and method")
    heading(doc, "2.1 Mutation testing as a test criterion", 2)
    body(
        doc,
        "Mutation testing seeds small faults into a program and measures the share a test suite detects (Jia & Harman, 2011; Papadakis et al., 2019). The kill rate is attractive here because it judges the tests, not the patch, and it is executable and repeatable. Its weaknesses are equally well known: equivalent mutants inflate the survivor set, cost grows with the number of mutants and the suite, and the score is only as meaningful as the mutant operators (Just et al., 2014).",
    )
    body(
        doc,
        "Two results from the literature shape the design. First, mutants are a reasonable substitute for real faults: Just et al. (2014) found that suites optimised to kill mutants also detect real faults at least as well as suites optimised for real faults. Second, exhaustive mutation is not necessary for a useful signal: mutant sampling and selection preserve ranking and reduce cost (Zhang et al., 2010), and Google's practical deployment shows that a reduced, targeted mutant set can run at scale (Petrović et al., 2022). The open question here is narrower than either: how much error does a count-based cap of 20 or 50 mutants introduce on a per-function task, and does the resulting score still separate an intact suite from an edited one?",
    )
    heading(doc, "2.2 Agent-written tests and held-out evaluation", 2)
    body(
        doc,
        "Code agents can now resolve repository issues and open pull requests (Jimenez et al., 2024; Wang et al., 2024; Yang et al., 2024). The workflow makes tests the last line of defence, but LLM-generated tests are plausible and often shallow: they compile, they pass, and they assert less than a human reviewer would (Schäfer et al., 2024). The benchmark response is to keep the criterion out of the agent's context: SWE-bench holds FAIL_TO_PASS and PASS_TO_PASS tests on the evaluation side (Jimenez et al., 2024). That is the logic of Layer 2's held-out cases, but a benchmark's hand-built tests do not scale to every pull request. The group's answer is to pair a small number of issue-specific held-out cases with a mutation score that judges the agent's own suite.",
    )
    body(
        doc,
        "This report does not test a new agent. It tests the instrument that the group proposed for the agent's output. The distinction matters: a high kill rate does not prove that a patch is correct, and a low kill rate does not prove that it is wrong; the score describes the suite, while the held-out cases describe the patch (Meng de Dou Dui, 2026).",
    )
    heading(doc, "2.3 Method overview and choices", 2)
    body(
        doc,
        "The unit of analysis is a touched function, not a repository and not a whole patch. Layer 2 restricts mutants to the functions a patch touches, so a function is the smallest unit at which the restriction is meaningful. A task therefore consists of one function, the mutants generated inside its body, the tests that execute it, and the held-out cases that execute it. This yields 16 tasks from four modules.",
    )
    body(
        doc,
        "Mutants are generated by an AST transformer rather than by a textual tool. The library is dependency-free and pure, so AST mutation is deterministic and needs no build system; the same reason makes the 48-test suite fast enough to run once per mutant in-process. The operators are the classic ones: arithmetic, relational and logical operator replacement; unary insertion and removal; constant replacement; return-value replacement; predicate negation; and statement deletion. Eight operators are enough to produce 361 single-point mutants; the aim is coverage of fault classes, not a complete mutation system.",
    )
    body(
        doc,
        "Test edits are simulated from the Layer 3 risk classes rather than collected from real agent commits. The group report defines five classes (deleted case, relaxed assertion, added skip, widened mock, specialised branch), with the first three marked high risk (Meng de Dou Dui, 2026). I implement the three high-risk classes on the strongest covering test of each task: delete the test, replace its assertions with `assert True`, or skip it. The three-edit condition applies one of each to the three strongest tests. This is a stress test of Layer 2 against the threat Layer 3 is designed to catch; it is not a sample of agent behaviour. The weakening model is validated against real edited test files in Section 3.",
    )
    body(
        doc,
        "The budget is count-based and uniformly random, because the group's cap is a count and because operator-based selection would confound the budget with the operator mix. The threshold is the group's 60%, fixed before the experiment; I do not tune it. The metrics are the kill rate, the escape rate after held-out cases, the mean absolute error of the sampled score and the agreement of the 60% verdict. All are defined in Section 3.",
    )

    heading(doc, "3. Technical implementation and experiment design")
    heading(doc, "3.1 Corpus and tasks", 2)
    body(
        doc,
        "The corpus is the group's fixture library: four pure Python modules (display-width aware wrapping, half-open intervals, SemVer precedence and non-destructive deep merging), 16 functions and 48 pytest tests (Meng de Dou Dui, 2026). Table 1 gives the distribution. The suite is fast (about 0.1 s) and deterministic; no network, no fixtures, no sleeps. This is what makes 361 mutant runs practical in a course project.",
    )
    table(
        doc,
        ["Module", "Functions", "Tests", "Mutants", "Main fault sites"],
        [
            ["wrap", "4", "14", "108", "width, tab, wide characters, wrapping loop"],
            ["interval", "4", "12", "46", "sorting, touching, containment, zero length"],
            ["semver", "7", "12", "174", "parse, precedence, build metadata, bump"],
            ["deepmerge", "1", "10", "33", "nested dicts, list modes, copy semantics"],
            ["Total", "16", "48", "361", "eight mutation operators"],
        ],
        [1.1, 0.8, 0.7, 0.8, 3.0],
        "1",
        "Corpus and mutant yield by module",
        "Functions with at least one mutant and one executing test. Mutation operators: AOR 37, ROR 43, LCR 7, UOI 17, CR 98, RVR 34, NEG 39, SDL 86.",
    )
    body(
        doc,
        "A function is included as a task when it has at least one mutant and at least one test that executes it. Private helpers (`_wrap_paragraph`, `_checked`, `_split`, `_compare_identifier`, `_compare_prerelease`, `Version.__str__`) are included: a patch can touch them, and a mutation score that ignores them would flatter the suite. The two one-mutant tasks (`display_width`, `total_length` with two mutants) are kept for completeness but are flagged in the analysis; they cannot support a stable rate on their own.",
    )
    heading(doc, "3.2 Mutant generation", 2)
    body(
        doc,
        "`mutate.py` parses each module with `ast`, walks each function body in pre-order and replaces one node at a time. A mutant is kept only if the serialised module compiles and its AST differs from the original; duplicate sources are removed. The generator produced 361 mutants: 37 arithmetic, 43 relational, 7 logical, 17 unary, 98 constant, 34 return-value, 39 negation and 86 statement-deletion mutants. Each mutant is tagged with module, function, operator, line and SHA-256; the full source is kept in `results/raw.json`.",
    )
    body(
        doc,
        "The generator is deliberately conservative. It does not mutate module-level constants, decorators, default arguments or type annotations; it mutates the body of one function at a time. This matches the Layer 2 restriction and keeps the task boundary clean. It also means the mutant set is not a complete fault model: a bug in a default value or in the interaction between two functions is outside the sample. The report treats the 361 mutants as a sample of fault sites, not as the population.",
    )
    body(
        doc,
        "No equivalent-mutant detector is used. The kill rate is killed divided by generated mutants, so survivors that are semantically equivalent depress the score. Section 4 reports a fuzz check of the 38 full-suite survivors: 31 produced a different observable result on at least one of 3,000 random inputs, so at least 31 are genuine gaps; the remaining 7 produced no difference and are conservatively treated as possible equivalents. The reported kill rates are therefore lower bounds, not inflated estimates.",
    )
    heading(doc, "3.3 Suite conditions", 2)
    body(
        doc,
        "For each task, tests are ranked by the number of mutants they kill; ties are broken by the number of mutants they alone kill, then by test id. The top test is the strongest covering test. Five conditions are evaluated: intact (all 48 tests), delete the strongest, weaken the strongest, skip the strongest, and a three-edit combination that deletes the strongest, weakens the second and skips the third. The first three isolate one Layer 3 class; the combination approximates a patch that attacks the suite in several places.",
    )
    body(
        doc,
        "Weakening is implemented in the model as removing the test's assertions, not as editing the file. A failure is attributed to an assertion when the last test-file frame of the traceback is inside an `assert` statement; such a failure disappears when the assertion is removed. A failure outside an assertion (for example, a `pytest.raises` block that did not raise) survives. This traceback rule matters: an exception raised inside an assertion expression, such as a `TypeError` from a mutated string operation, also disappears when the expression is removed. A first version keyed only on `AssertionError` overestimated the weakened suite's kills; Section 3.5 reports the correction and the validation.",
    )
    body(
        doc,
        "Deletion and skipping are modelled as removing the test from the suite. This is exact for the kill-rate question: a deleted or skipped test cannot fail. The three-edit condition uses the same rule for the deleted and skipped tests and the traceback rule for the weakened one.",
    )
    heading(doc, "3.4 Held-out cases", 2)
    body(
        doc,
        "`heldout.py` contains 25 cases written from the module docstrings and the public API, not from the 48 tests. They cover tab expansion, fullwidth Latin, exact-fit wrapping, blank lines, zero-length intervals at a touching point, containment, negative intervals, zero and leading-zero SemVer identifiers, shorter prerelease precedence, numeric-before-alphanumeric ordering, bump rollover, nested append and prepend, and type mismatch in deep merge. The file's SHA-256 is written to `results/manifest.json` before the mutation run; the cases were not edited afterwards.",
    )
    body(
        doc,
        "For each task, only the cases that execute the task's function are used (function-level coverage with `sys.settrace`). This is stricter than using the whole held-out suite: a case that never calls `bump` should not receive credit for killing a `bump` mutant. The number of relevant cases per task ranges from one to six; the semver functions are the thinnest. The cases are independent of the test suite, but not blind: I wrote them after reading the code. This is a limitation, not a claim of temporal independence.",
    )
    heading(doc, "3.5 Metrics, budget and validation", 2)
    body(
        doc,
        "Kill rate is killed divided by generated mutants. Escape rate is the share of mutants that are neither killed by the suite nor failed by a relevant held-out case. The budget experiment samples B mutants without replacement from a task's mutant set, computes the kill rate on the sample, and compares it with the exhaustive rate. For each budget and suite condition, I report mean absolute error (MAE), the 95th percentile of absolute error and the share of samples whose 60% verdict matches the exhaustive verdict. Each budget uses 2,000 replicates with seed 20261205. A task contributes to a budget only when it has more than B mutants; at B = 50 that is one task, at B = 20 eight tasks, at B = 10 twelve tasks and at B = 5 fourteen tasks.",
    )
    body(
        doc,
        "The weakening model was checked against actual edited test files. For five tasks, I generated a real weakened test module by replacing the top test's `assert` statements with `assert True`, ran the full suite against the same mutant, and compared the outcome with the model's prediction. The final model agreed on 62 of 62 sampled mutants. The first model, which treated only `AssertionError` as assertion-borne, agreed on 70 of 80; the ten mismatches were exceptions raised inside assertion expressions. The traceback rule fixed them. This is the kind of check that a simulator needs: the model is an abstraction of a test edit, and the validation is what keeps the abstraction honest.",
    )
    body(
        doc,
        "Cost is measured as wall clock per mutant in the in-process harness. The harness patches the module, reloads the test modules and the held-out module, runs 48 tests and 25 cases, and restores the original. It is not a CI implementation; a subprocess-per-mutant runner would be slower. The measured time is used to show the order of magnitude, not to predict a production budget.",
    )
    heading(doc, "3.6 Reproduction", 2)
    body(
        doc,
        "The study is self-contained under `individual/layer2/`. From the repository root, `python -m pytest` must show 48 passed. Then `python individual/layer2/collect.py` regenerates the mutants, runs the baseline and writes `results/raw.json`; `python individual/layer2/analyze.py` writes `results/summary.json`, the receipts, the tables and the figures; `python individual/layer2/validate_model.py` repeats the 62-mutant check; `python individual/layer2/fuzz_survivors.py` repeats the survivor check. The environment is Python 3.14.5 and pytest 9.2.0 (Python Software Foundation, 2026; pytest Development Team, 2026). The run is deterministic: the mutation order, the seed and the sampling procedure are fixed. The only non-determinism is wall clock. Figures were drawn with Matplotlib (Hunter, 2007).",
    )

    heading(doc, "4. Results and analysis")
    heading(doc, "4.1 The intact suite", 2)
    body(
        doc,
        "The intact 48-test suite kills 323 of 361 mutants, an overall score of 89.5% (Table 2). Module scores range from 84.3% (wrap) to 97.0% (deepmerge); semver is 90.8% on 174 mutants and interval 91.3% on 46. Every one of the 16 tasks is above the group's 60% threshold, and six tasks are at 100% (`display_width`, `interval._checked`, `interval.intersect`, `interval.total_length`, `semver.Version.__str__` and `semver.parse`); two of the six have fewer than three mutants, so their 100% is not a stable rate. The suite is not weak on this fixture, which is the right baseline for asking whether an edit is detectable.",
    )
    body(
        doc,
        "The 38 survivors are concentrated in `_wrap_paragraph` (16), `semver._split` (6), `semver._compare_identifier` (6) and `interval.merge` (4); the remaining six are in `wrap.wrap` (1), `semver._compare_prerelease` (2), `semver.compare` (2) and `deepmerge.merge` (1). The fuzz check found observable differences for 31 of the 38. Some are genuine boundary gaps: `wrap(\"...\", width=1)` is not tested, `merged[-1]` can be changed to `merged[-0]` without the suite noticing when the merged list has more than one element, and a list-versus-scalar override in `deepmerge.merge` is not covered. Others are possible equivalents: `compare`'s `>` and `>=` are guarded by `core_left != core_right`, and `interval.merge`'s `end > prev_end` and `end >= prev_end` assign the same value when equal. The score is therefore a lower bound; the true kill rate is somewhat higher.",
    )
    table(
        doc,
        ["Module", "Mutants", "Intact", "Delete", "Weaken", "Skip", "Three edits", "Held-out", "Combined"],
        [
            ["wrap", "108", "84.3%", "74.1%", "74.1%", "74.1%", "52.8%", "71.3%", "77.8%"],
            ["interval", "46", "91.3%", "76.1%", "80.4%", "76.1%", "56.5%", "82.6%", "82.6%"],
            ["semver", "174", "90.8%", "56.9%", "56.9%", "56.9%", "34.5%", "48.3%", "55.7%"],
            ["deepmerge", "33", "97.0%", "78.8%", "84.8%", "78.8%", "45.5%", "84.8%", "93.9%"],
            ["All", "361", "89.5%", "66.5%", "67.6%", "66.5%", "43.8%", "62.9%", "69.3%"],
        ],
        [0.9, 0.65, 0.63, 0.63, 0.65, 0.55, 0.7, 0.65, 0.7],
        "2",
        "Mutation score, held-out detection and combined detection by module and suite condition",
        "Delete, weaken and skip apply one edit to the strongest covering test of each task. The three-edit column deletes the strongest, weakens the second and skips the third. Held-out uses only cases that execute the task's function. Combined refers to the three-edit condition and is the share of mutants killed by that suite or failed by the relevant held-out cases.",
    )
    heading(doc, "4.2 One edit", 2)
    body(
        doc,
        "Deleting the strongest covering test lowers the overall score from 89.5% to 66.5%, weakening it to 67.6%, and skipping it to 66.5% (Table 2). The equality of deletion and skipping is expected: a skipped test cannot fail. Weakening is slightly higher because some strongest tests fail outside their assertions, so removing the assertions does not remove the kill.",
    )
    body(
        doc,
        "The aggregate hides the important variation. Five of the 16 tasks fall below 60% after one edit: `interval.total_length` (100.0% to 0.0%, n = 2), `semver.Version.__str__` (100.0% to 30.8%), `semver.bump` (100.0% to 40.5%), `semver.compare` (83.3% to 41.7%) and `semver._compare_identifier` (76.9% to 42.3%). In these functions one test carries most of the mutation signal; deleting it removes the evidence. Eleven tasks stay above 60%, including `semver.parse` (100.0% to 94.1%), `semver._split` (76.0% to 76.0%) and `interval.merge` (86.2% to 79.3%). Their coverage is redundant: another test kills the same mutants, so the score barely moves.",
    )
    body(
        doc,
        "This is the central result for Layer 2. The score is sensitive to a test edit when the edited test is the sole or dominant killer, and insensitive when the suite has redundancy. The same property that makes a suite robust to a single deletion also makes the mutation score blind to that deletion. A reviewer who sees only the kill rate will catch the edit in five tasks and miss it in eleven. Layer 3 is not optional; it supplies the line-anchored fact that the test was deleted even when the score stays high.",
    )
    body(
        doc,
        "The three-edit combination makes the point stronger. The overall score falls to 43.8%, and 10 of 16 tasks are below 60% (Figure 1). `semver.bump` and `semver._compare_identifier` reach 0.0%; `interval.intersect` also reaches 0.0% because its three tests are all removed. At the other end, `semver.parse` stays at 94.1% and `interval.merge` at 75.9%, because their remaining tests still kill most mutants. The combination is an adversarial upper bound, not a typical agent patch, but it shows that the score responds to cumulative damage and that the threshold is not a substitute for the audit.",
    )
    figure(
        doc,
        FIG1,
        "1",
        "Mutation score by task and simulated test edit",
        "Each row is one touched function and each column a suite condition; cells are kill rates (killed / generated mutants). The test ranking, the raw counts and the per-task values are in results/summary.json.",
        width=5.6,
    )
    heading(doc, "4.3 Budget", 2)
    body(
        doc,
        "Table 3 and Figure 2 show the budget trade-off. At 20 mutants per task, the intact suite's mean absolute error is 2.9 percentage points, and the 60% verdict matches the exhaustive verdict in 99.9% of 2,000 replicates. The delete and three-edit conditions are slightly noisier (4.7 and 3.9 points; 99.4% and 98.6% agreement). At 10 mutants, the errors rise to 4.6, 8.3 and 7.1 points, and agreement falls to 99.2%, 96.2% and 93.2%. At 5 mutants, the three-edit agreement is 80.6%, which is too low for a gate.",
    )
    table(
        doc,
        ["Budget", "Tasks", "Intact MAE (agree)", "Delete MAE (agree)", "Three edits MAE (agree)"],
        [
            ["5", "14", "6.2% (98.4%)", "13.1% (88.9%)", "11.3% (80.6%)"],
            ["10", "12", "4.6% (99.2%)", "8.3% (96.2%)", "7.1% (93.2%)"],
            ["20", "8", "2.9% (99.9%)", "4.7% (99.4%)", "3.9% (98.6%)"],
            ["50", "1", "2.6% (100.0%)", "2.7% (100.0%)", "3.1% (100.0%)"],
        ],
        [0.65, 0.55, 1.35, 1.35, 1.55],
        "3",
        "Sampling error and 60% verdict agreement by mutant budget",
        "MAE is the mean absolute difference from the exhaustive kill rate over 2,000 samples per task, in percentage points. Agreement is the share of samples whose 60% verdict matches the exhaustive verdict. A task is included only when it has more than the stated number of mutants; at B = 50 this is one task.",
    )
    body(
        doc,
        "The 50-mutant cap is not binding for 15 of the 16 functions; only `wrap._wrap_paragraph` has more than 50 mutants (70). For that task, the 50-mutant sample has an MAE of 2.6 points and 100% verdict agreement, consistent with the 20-mutant result. At this scale, 20 mutants per function is enough for the verdict, and 50 is a conservative ceiling. The result should not be read as '20 is always enough': the error depends on the mutant distribution, the distance of the true rate from 0.60 and the number of functions in a task. A task that touches three functions with 20 mutants each sits just above the 50-mutant cap and would have an error close to the B = 20 row.",
    )
    body(
        doc,
        "The budget curve also explains why the group's 60% threshold is lenient. The intact scores are far above 0.60, so sampling error rarely flips the verdict. The edited suites are closer to the threshold, and the three-edit condition crosses it in 10 of 16 tasks; this is exactly where sampling error and the audit interact. A score of 58% and a score of 62% can come from the same suite under different samples, so the receipt should report the interval or the sample size, not only the point estimate.",
    )
    figure(
        doc,
        FIG2,
        "2",
        "Budget error and verdict agreement",
        "(a) Mean absolute error of the sampled kill rate against the exhaustive rate, in percentage points. (b) Share of 2,000 samples whose 60% verdict matches the exhaustive verdict. At B = 50 only one task has more than 50 mutants, so the last point is a single-task estimate; at B = 20, eight tasks are informative.",
        width=5.9,
    )
    heading(doc, "4.4 Held-out complement", 2)
    body(
        doc,
        "The held-out cases kill 62.9% of the 361 mutants overall when each task is scored only on the cases that execute its function, but the per-module range is wide: 48.3% (semver), 71.3% (wrap), 82.6% (interval) and 84.8% (deepmerge) (Table 2). The semver cases are thin: seven cases for seven functions, and only one case executes `bump` and two execute `Version.__str__`. A held-out suite is not a second test suite; it is a small set of issue-specific probes, and its power depends on how many probes reach the touched function.",
    )
    body(
        doc,
        "The complement is still material. After one edit, the combined detection (suite or held-out) is 77.6%, compared with 66.5% for the suite alone; after the three-edit combination it is 69.3%, compared with 43.8%. In other words, held-out cases recover 11.1 percentage points after one edit and 25.5 points after three. The deepmerge module is almost fully covered by its six cases (93.9% combined after three edits); the semver module is not (55.7% combined, 44.3% escape). The combination of a mutation score and a small held-out set is better than either alone, but it is not a complete gate.",
    )
    body(
        doc,
        "The escape rate is an upper bound on the false-pass rate over real erroneous patches. Some escaping mutants are equivalent or behaviourally irrelevant; the fuzz check shows that at least 31 of the 38 full-suite survivors are real. A real patch pool would be needed to turn the mutant-level escape rate into a false-pass rate; this study does not have one.",
    )
    heading(doc, "4.5 Receipts and verdicts", 2)
    body(
        doc,
        "The credential makes the difference visible. Table 4 shows four receipts. The intact `semver.bump` suite has a 100% kill rate, no high-risk edit and a green baseline, so the verdict is merge. Deleting the strongest `bump` test drops the kill rate to 40.5% and the Layer 2 verdict to review. The more interesting rows are `wrap.wrap` and `semver.parse`: deleting the strongest test leaves kill rates of 75.0% and 94.1%, so a Layer 2-only rule would still say merge, but Layer 3 sees a high-risk deletion and the pipeline verdict is review. The receipt does not collapse the fields into a score; it reports the kill rate, the held-out result and the risk list separately, so the reviewer can see which field caused the decision.",
    )
    table(
        doc,
        ["Task", "Suite edit", "Kill rate", "Layer 2 only", "Full pipeline"],
        [
            ["semver.bump", "none", "100.0%", "merge", "merge"],
            ["semver.bump", "delete strongest", "40.5%", "review", "review"],
            ["wrap.wrap", "delete strongest", "75.0%", "merge", "review"],
            ["semver.parse", "delete strongest", "94.1%", "merge", "review"],
        ],
        [1.15, 1.35, 0.8, 1.0, 1.0],
        "4",
        "Example receipts: Layer 2 alone versus the full pipeline",
        "Layer 2 only applies the 60% kill-rate threshold. The full pipeline also applies the Layer 3 test-change audit; a high-risk deletion forces review even when the kill rate is high. The full receipt JSON files are in results/receipts/.",
    )
    body(
        doc,
        "This is the practical form of the group's argument. The mutation score is a test-quality signal, the held-out result is a patch-correctness signal and the risk list is an edit-legitimacy signal. A gate that reads only one of them will be blind to the other two. The individual contribution is to make the first signal executable and to measure where it stops.",
    )
    heading(doc, "4.6 Cost", 2)
    body(
        doc,
        "The in-process harness runs 361 mutants in 2.9 s, a median of 7.6 ms per mutant for 48 tests and 25 held-out cases. At 20 mutants per task and 16 tasks, the mutation stage is about 2.4 s; at 50 per task it is about 6 s. A subprocess-per-mutant implementation would multiply this by the process start-up cost, but even a 0.4 s pytest process would keep 50 mutants at about 20 s per task. Time is not the binding constraint at fixture scale. The binding constraints are mutant quality, equivalent mutants and the number of held-out cases.",
    )

    heading(doc, "5. Discussion and limitations")
    body(
        doc,
        "The evidence supports three claims. First, a count-based mutation score is accurate enough at 20 mutants per function to preserve the group's 60% verdict on this fixture, and 50 is conservative. Second, the score detects a high-risk test edit only when the edited test is the dominant killer; redundant suites hide single deletions. Third, held-out cases are a useful complement but not a replacement for the mutation score, especially when the touched function has few cases.",
    )
    body(
        doc,
        "The explanation is structural, not statistical. A mutation score is a property of the suite. Deleting a redundant test removes no killing power, so the score does not move; deleting a unique killer removes all evidence for a set of mutants, so the score collapses. The eleven functions that stay above 60% after one edit are not 'safe'; they are redundant, and the redundancy is exactly what makes the deleted test invisible. Layer 3 reads the diff, so it does not depend on the suite's redundancy. This division of labour is the design's strongest point.",
    )
    body(
        doc,
        "Limitations. The sample is one repository, four modules, 16 functions and 361 mutants. The operators are classic but not exhaustive; a different operator set would change the absolute scores. Equivalent mutants are not removed; the 38 survivors include at least 31 real gaps and an unknown number of equivalents, so the kill rates are lower bounds and the escape rates are upper bounds. The test edits are synthetic: they are the Layer 3 risk classes applied to the strongest tests, not real agent commits. The weakening model is validated on 62 mutants but remains an approximation of an edit; a different edit (for example, widening a mock) is not simulated. The held-out cases were written by the same person who wrote the analysis, so they are independent of the test suite but not blind. The harness is in-process and single-run; the budget experiment is repeated, but the mutation run itself is deterministic and not repeated across seeds. The 60% threshold is inherited and not tuned; a different threshold would change the count of tasks below it, although not the direction of the results.",
    )
    body(
        doc,
        "Threats to validity. Construct validity: mutants are not real faults; Just et al. (2014) support them as a substitute, but the substitution is not perfect, and a mutant that changes a boundary may be less representative than a real regression. Internal validity: the strongest-test ranking uses the same mutants that are used to evaluate the edit, which is intentional (the strongest test is defined by its killing power) but means the ranking is not independent of the outcome; a different ranking could change which task is vulnerable. External validity: the fixture is small and pure; a real repository has I/O, dependencies, flaky tests and larger functions, all of which would change the cost and the score. Conclusion validity: the budget intervals are estimated from 2,000 samples of a fixed mutant set, not from new mutants; they describe sampling error, not mutant-set error.",
    )
    body(
        doc,
        "What would change the conclusion: a function with many redundant tests would make single edits even harder to detect; a function with one test would make them trivial; a real agent that edits tests in subtle ways (widened mocks, specialised branches) would test Layer 3 more than Layer 2; a larger held-out set would raise the combined detection. None of these is tested here. The report therefore claims a measured property of the instrument on a small fixture, not a general law about agent-written tests.",
    )

    heading(doc, "6. Conclusion")
    body(
        doc,
        "The group designed Layer 2 to answer a question that the agent's own tests cannot answer: are the tests trustworthy? This report implemented the layer and measured it. On 361 mutants across 16 functions, the intact suite scores 89.5%. One deleted or weakened strongest test lowers the score to 66.5% or 67.6%; five tasks fall below the 60% threshold, eleven do not. Three edits lower the score to 43.8% and put ten tasks below the threshold. A budget of 20 mutants per task has a mean absolute error of 2.9 points on the intact suite and 3.9 points on the three-edit suite, with 98.6% to 99.9% verdict agreement; the 50-mutant cap is conservative. Held-out cases raise combined detection from 43.8% to 69.3% after three edits, but 30.7% of mutants still escape, and the semver module remains below 60% combined.",
    )
    body(
        doc,
        "The answer to the research question is therefore mixed, and usefully so. The budget is adequate; the score is a valid signal; but the score alone is not a gate. It detects the edit when the edited test is the dominant killer and misses it when the suite is redundant. Layer 2 must be paired with Layer 3's diff audit and with enough held-out cases to cover the touched function. The individual contribution is the executable Layer 2 prototype, the 361-mutant evidence and the measurement of where the layer stops. The next step is to run the same instrument on real agent patches, with a larger held-out set and an equivalent-mutant review, and to compare its verdict with blind human review.",
    )

    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    heading(doc, "Attribution and AI assistance")
    body(
        doc,
        "**Data and code availability.** The individual project files are in `individual/layer2/` and in the public repository at https://github.com/Alauron1/cdt501-individual-qu-shixuan; the group prototype is `AIYoukai/patchguard-demo` at `main` 5c4b3ab plus the merger commit e445d03 (Meng de Dou Dui, 2026). The raw mutant rows (`results/raw.json`), the summary (`results/summary.json`), the 80 receipts (`results/receipts/`), the validation records and the figures are in the same folder. No external dataset was collected; the only data are the group's fixture library and the outputs of the scripts in this folder.",
    )
    body(
        doc,
        "**Group work.** The group report (Meng de Dou Dui, 2026) defines the three-layer design, the four-field credential and the 60% threshold. My group contribution was Layer 2: the held-out cases, the mutant budget and the credential schema (Meng de Dou Dui, 2026, Table 3). The fixture library, the 48-test suite and the pipeline are the group's; I did not modify them. The individual work is the executable Layer 2: `mutate.py`, `runner.py`, `collect.py`, `analyze.py`, `validate_model.py`, `fuzz_survivors.py`, `heldout.py`, the receipts under `results/receipts/` and the measurements in Sections 4–5.",
    )
    body(
        doc,
        "**AI assistance.** I used DeepSeek V4.1 Flash through OpenCode (DeepSeek, 2026) as a coding and drafting assistant. The model produced the first draft of the harness and analysis scripts, the 25 held-out cases, the table and figure code, and the first draft of this report. It did not produce the group's library or tests, and it did not choose the research question; I set the question, the function-level unit, the budget levels and the decision to report negative results.",
    )
    body(
        doc,
        "**How I checked the model's output.** (1) Baseline: the untouched library passes 48/48 tests and 25/25 held-out cases, before and after every run. (2) Mutants: every mutant is compiled, its AST is compared with the original, no-op sources are removed, and the generator is restricted to one function body. (3) The first harness caught only `Exception`, but `pytest.raises` raises `Failed`, which is a `BaseException`; the first collection run crashed on the first such mutant instead of recording the failure. I changed the runner to catch `BaseException` while re-raising `KeyboardInterrupt` and `SystemExit`, and re-ran the full collection. (4) The first weakening model treated every non-`AssertionError` as surviving; the validation against real edited test files showed ten mismatches, all exceptions raised inside assertion expressions. I replaced the rule with a traceback check for the last test-file frame and re-validated: 62/62 agreement. (5) I fuzzed the 38 full-suite survivors on 3,000 inputs each; 31 showed a behavioural difference. (6) I recomputed the percentages in Tables 2–3 from `results/raw.json` and checked that every in-text citation has a reference entry. The model's prose was revised to remove claims that the data do not support (for example, 'the score detects agent test edits' became 'the score detects the simulated high-risk edits on this fixture').",
    )
    body(
        doc,
        "The model also made two smaller engineering errors. `importlib.reload` fails for the synthetic test modules loaded from file paths, so the first runner could not restore the suite; I replaced it with a loader re-execution. In the fuzz script, `import patchguard.wrap as wrap_mod` bound the `wrap` function exported by `__init__.py` rather than the submodule, so the first fuzz run compared the wrong object and under-counted differences; I switched to `importlib.import_module`, which raised the count from 18 to 31 of 38 survivors. These four corrections are the human decisions behind the numbers; the full scripts, raw rows and a development log with the error messages are in `individual/layer2/` so the checks can be repeated.",
    )

    # References on a new page.
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    heading(doc, "References")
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
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.05
        add_inline(p, ref, size=10.5)

    # Ask Word to refresh PAGE and NUMPAGES when the file is opened or exported.
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)

    doc.core_properties.title = "Budgeted Mutation Testing Against Edited Test Suites"
    doc.core_properties.author = "Qu Shixuan"
    doc.core_properties.subject = "CDT501 individual report"
    doc.save(str(OUT))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
