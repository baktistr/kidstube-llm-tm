"""Regenerate the homework handout and grading rubric PDFs.

    pip install reportlab
    python handout/build_handout.py

Writes `HW - LLM-Assisted Threat Modeling.pdf` and `HW - Grading Rubric.pdf` in the repo root.
Edit the text here, not the PDFs.
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (KeepTogether, ListFlowable, ListItem, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
AUTHOR = "CMU Privacy Engineering & AI Governance"
SUBJECT = "CMU Engineering Privacy in Software (EPS)"
GREY = colors.HexColor("#777777")
RULE = colors.HexColor("#bbbbbb")
HEAD_BG = colors.HexColor("#eeeeee")
BOX_BG = colors.HexColor("#f6f6f6")

base = dict(fontName="Helvetica", fontSize=10.5, leading=14.5, alignment=TA_LEFT)
S = {
    "title": ParagraphStyle("title", **{**base, "fontSize": 22, "leading": 27, "spaceAfter": 4}),
    "sub": ParagraphStyle("sub", **{**base, "textColor": GREY, "spaceAfter": 2}),
    "h1": ParagraphStyle("h1", **{**base, "fontName": "Helvetica-Bold", "fontSize": 14, "leading": 18,
                                  "spaceBefore": 14, "spaceAfter": 5}),
    "h2": ParagraphStyle("h2", **{**base, "fontName": "Helvetica-Bold", "fontSize": 11.5, "leading": 15,
                                  "spaceBefore": 9, "spaceAfter": 3}),
    "p": ParagraphStyle("p", **{**base, "spaceAfter": 6}),
    "cell": ParagraphStyle("cell", **{**base, "fontSize": 9, "leading": 11.5}),
    "cellb": ParagraphStyle("cellb", **{**base, "fontSize": 9, "leading": 11.5, "fontName": "Helvetica-Bold",
                                        "alignment": 1}),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=8.6, leading=10.8),
}


def md(text: str) -> str:
    """Tiny inline markup: `code`, **bold**, *italic*. Everything else is escaped."""
    import re
    out, parts = [], re.split(r"(`[^`]+`)", text)
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f'<font face="Courier">{escape(part[1:-1])}</font>')
        else:
            t = escape(part)
            t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
            t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
            out.append(t)
    return "".join(out)


def P(text, style="p"):
    return Paragraph(md(text), S[style])


def H1(text):
    return Paragraph(escape(text), S["h1"])


def H2(text):
    return Paragraph(escape(text), S["h2"])


def bullets(items, kind="bullet"):
    flow = [ListItem(P(i), leftIndent=14, value=None) for i in items]
    if kind == "bullet":
        return ListFlowable(flow, bulletType="bullet", start="\u2022", leftIndent=14, bulletFontSize=9)
    if kind == "check":
        return ListFlowable(flow, bulletType="bullet", start="o", leftIndent=16, bulletFontName="ZapfDingbats",
                            bulletFontSize=9)
    return ListFlowable(flow, bulletType="1", leftIndent=16, bulletFontSize=10)


def table(rows, widths, header=True):
    data = [[Paragraph(md(c), S["cellb" if header and r == 0 else "cell"]) for c in row]
            for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.5, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEAD_BG))
    t.setStyle(TableStyle(style))
    return t


def box(text):
    t = Table([[Preformatted(text.strip("\n"), S["code"])]], colWidths=[6.5 * inch])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BOX_BG), ("BOX", (0, 0), (-1, -1), 0.5, RULE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def build(path: Path, title: str, short: str, story: list):
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(GREY)
        canvas.drawRightString(letter[0] - 0.75 * inch, 0.5 * inch, f"{short}  \u00b7  page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=letter, title=title, author=AUTHOR, subject=SUBJECT,
                            leftMargin=1 * inch, rightMargin=1 * inch, topMargin=0.85 * inch,
                            bottomMargin=0.85 * inch)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", path.relative_to(ROOT))


def prompt_text(name: str) -> str:
    text = (ROOT / "prompts" / name).read_text(encoding="utf-8")
    return text.split("\n---\n", 1)[1].strip() if "\n---\n" in text else text.strip()


def wrap(text: str, width: int = 84) -> str:
    import textwrap
    out = []
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        sub = " " * (indent + (3 if line.lstrip()[:2].rstrip(".").isdigit() or line.lstrip().startswith("- ") else 0))
        out.append(textwrap.fill(line, width, subsequent_indent=sub) if line.strip() else "")
    return "\n".join(out)


# =============================================================================== handout
SHORT = "HW: LLM-Assisted Threat Modeling"
h = []
h += [Paragraph("HW: LLM-Assisted Threat Modeling of KidsTube", S["title"]),
      P("Prerequisite: your completed HW2 KidsTube threat model (DFD and threat table)", "sub"),
      P("The grading rubric for this homework is provided as a separate document.", "sub"),
      Spacer(1, 6)]

h += [H1("Overview"),
      P("In this homework you repeat the KidsTube threat model with an LLM, then judge its output against the "
        "model you built by hand in HW2. Expect 4\u20136 hours. You work in three Jupyter notebooks, one per "
        "stage, and finish with a reflection:"),
      bullets(["**Stage A, naive prompting.** One prompt, one request, the redacted documentation attached. "
               "Notebook: `notebooks/stage_a_naive.ipynb`.",
               "**Stage B, structured pipeline.** One call per DFD interaction, position (source, data flow, "
               "destination) and LINDDUN category, with retrieval over the KidsTube documentation and the LINDDUN "
               "threat trees. Notebook: `notebooks/stage_b_structured.ipynb`.",
               "**Stage C, evaluation.** Decide how to measure the quality of an LLM threat model, defend your "
               "metrics, and apply them to Stage A and Stage B. Notebook: `notebooks/stage_c_evaluation.ipynb`.",
               "**Reflection.** What Stages A to C taught you about using an LLM for privacy threat modeling."],
              kind="number"),
      P("By the end you should be able to:"),
      bullets(["Explain why decomposing a threat modeling task changes LLM output quality.",
               "Tell a grounded, KidsTube-specific threat from a generic or hallucinated one.",
               "Choose, define and defend metrics for LLM output, and say what they cannot tell you.",
               "Measure an LLM's contribution honestly, including threats it found that you missed.",
               "Decide what data about a system is safe to send to an LLM provider."])]

h += [H1("Before you start"),
      P("Download `kidstube-llm-tm.zip` from Canvas and follow its README. Setup takes about 10 minutes and needs "
        "Python 3.10+ and Jupyter (`pip install -r requirements.txt` installs both)."),
      bullets(["Put the KidsTube documentation PDF in `inputs/`.",
               "Download the official LINDDUN threat trees from linddun.org into `inputs/linddun_trees/`.",
               "Write your HW2 DFD as `inputs/my_dfd.yaml`, using the same element names and interaction numbers "
               "as your diagram.",
               "Export your HW2 threat table as `inputs/my_threats.csv`.",
               "Edit `linddun_mapping.yaml` to match the mapping table you used in HW2.",
               "Run `python -m tm check`. It validates your DFD and prints how many LLM calls Stage B will make, "
               "at no cost.",
               "Run all three notebooks once with `provider: mock` in `config.yaml`. It costs nothing and "
               "tests your whole setup."], kind="check")]

h += [H2("Which LLM"),
      table([["Option", "How", "Use it for"],
             ["**CMU AI Gateway** (recommended)",
              "`provider: cmu`. CMU's OpenAI-compatible LiteLLM proxy at `ai-gateway.andrew.cmu.edu`. Once you "
              "are on the course team, log in at `ai-gateway.andrew.cmu.edu/ui` (Andrew ID + Duo), create a "
              "Virtual Key, `export CMU_AI_GATEWAY_KEY=...`, and pick a model from `python -m tm models`. Under "
              "CMU's contract terms your data is not used for training.",
              "All stages"],
             ["**DARE** (`dare.cmu.edu`)",
              "A multi-model chat web app, not a model API. The notebooks cannot call it. Start a new "
              "conversation and turn memory off.",
              "Stage A chat path (paste the answer into the notebook); the chat version of Stage B"],
             ["Claude, OpenAI or Gemini API key",
              "`provider: anthropic`, `openai` or `gemini`, with the matching key in your environment.",
              "All stages"],
             ["Local model (Ollama)",
              "`provider: openai` with `base_url: http://localhost:11434/v1`. Nothing leaves your machine.",
              "All stages"]],
            [1.45, 3.45, 1.6]),
      Spacer(1, 5),
      P("Record the provider, model and date you used; results are not comparable without them. Never put an API "
        "key in `config.yaml` or in a notebook cell you submit.")]

h += [H2("LLM settings"),
      P("All settings live in `config.yaml`. Leave them at their defaults for Stage B; only the provider and model "
        "are yours to choose."),
      table([["Setting", "Default", "What it controls"],
             ["`llm.provider`, `llm.model`", "mock", "Which LLM is called"],
             ["`llm.temperature`", "0.2", "Sampling randomness; `null` for models that reject it"],
             ["`llm.max_tokens`", "2000", "Maximum length of each answer (the Stage A notebook uses 16000 for "
                                          "its single call)"],
             ["`llm.params`", "none", "Any other provider parameter, passed through as-is, e.g. `top_p` or `seed`"],
             ["`retrieval.enabled`, `top_k_system`, `top_k_trees`", "on, 5, 4",
              "Whether and how much documentation and threat-tree text each call sees"],
             ["`run.out_dir`", "outputs/baseline", "Where Stage B results go"]],
            [2.2, 1.1, 3.2]),
      Spacer(1, 5),
      P("Every Stage B run saves `config_used.yaml` and `run_stats.json` next to its results, so each result can "
        "be traced to its settings.")]

h += [H2("Data handling"),
      P("The KidsTube documentation contains test-account passwords, six-digit codes and VM credentials. Sending "
        "them to a third-party LLM is itself a data disclosure, so:"),
      bullets(["Only send redacted material. The Stage A notebook redacts the documentation and shows you what "
               "it will send; `python -m tm redact <file>` does the same from the command line.",
               "Never upload VM credentials, `.env` files or database exports.",
               "Check your provider's data retention and training settings, and say in your report which you used."])]

h += [H1("Stage A: naive prompting"),
      P("Stage A shows what a typical practitioner gets from one well-meant prompt. Do not coach the model; the "
        "point is to see its unaided behaviour. Work in `notebooks/stage_a_naive.ipynb`."),
      bullets(["Run the redaction cell and read its preview and redaction count before anything is sent.",
               "Send the Stage A prompt exactly as written. The notebook reads it from `prompts/stage_a_naive.md` "
               "and sends it with the redacted documentation as **one request with no system prompt**. Do not "
               "edit the prompt and do not send follow-up turns. If you use a chat UI such as DARE instead, start "
               "a new conversation with memory and custom instructions off, attach "
               "`outputs/stageA/kidstube_redacted.txt`, and paste the whole answer into the notebook's "
               "`PASTED_RESPONSE` cell. Keep a PDF or screenshot of the chat as well.",
               "The notebook saves the transcript to `outputs/stageA/transcript.md` for your appendix.",
               "It extracts the model's threat table into `stageA_threats_raw.csv`. Fix by hand anything the "
               "parser could not read, and say so.",
               "Map the model's interactions onto your DFD's interaction numbers in `INTERACTION_MAP`. Where a "
               "threat fits none of your interactions, use `none` and keep it. The result is "
               "`outputs/stageA/stageA_threats.csv`."], kind="number"),
      P("Also answer in 2\u20133 sentences, in the notebook: how did the model's DFD differ from yours? Which "
        "elements or flows did it add, merge or miss?")]

h += [H1("Stage B: structured pipeline"),
      P("Stage B follows the LINDDUN Pro procedure the way you did by hand: one interaction, one position, one "
        "threat category at a time. For each call the pipeline retrieves the most relevant chunks of the KidsTube "
        "documentation and of the threat trees, and asks for JSON with node IDs and cited evidence. Work in "
        "`notebooks/stage_b_structured.ipynb`."),
      bullets(["Run the provider check and the DFD check. Note the number of planned calls.",
               "Run one interaction into `outputs/stageB_trial/`. Read its log in the notebook: what was "
               "retrieved, and what the model answered.",
               "If the retrieved chunks look wrong, fix your DFD's `data` and `notes` fields; they drive "
               "retrieval. Rerun the trial if you change them.",
               "Run the full DFD with the default settings into `outputs/baseline/`. This is the Stage B output "
               "you evaluate in Stage C.",
               "Report the settings from `config_used.yaml` (model, temperature, max tokens, any params, retrieval "
               "depth) and the calls, total tokens, time and approximate cost from `run_stats.json`. The notebook "
               "builds this table for you once you enter your model's prices."], kind="number"),
      P("If you cannot run the notebook, use the chat version of Stage B in the appendix instead: one message per "
        "interaction, with the threat trees attached. Say which version you used. You may edit the prompts in "
        "`prompts/`, but keep the original run's output and describe every change.")]

h += [H1("Stage C: evaluate the LLM output"),
      P("Stage C turns \u201cthe LLM did well\u201d into a claim you can defend, and **you decide how to measure it**. "
        "There is no prescribed metric. The question is: *how would you know whether an LLM-produced threat model "
        "of KidsTube is any good?* Work in `notebooks/stage_c_evaluation.ipynb` and apply the same metrics to "
        "Stage A and Stage B."),
      H2("What to deliver"),
      bullets(["**At least three metrics.** For each, give a precise operational definition: what is counted, what "
               "it is divided by, and who or what makes each judgement (you, a rule, the documentation, the VM).",
               "**Justification.** Why each metric matters for privacy threat modeling of a children's platform, "
               "and what it does not capture. At least one metric must say something about the *correctness* of "
               "LLM threats and at least one about *coverage* (what was missed).",
               "**Evidence.** A per-row judgement file for each stage (CSV) that a TA can spot-check: for any row, "
               "it must be clear what you decided and why.",
               "**Results table.** Your metrics for Stage A and Stage B side by side, plus your own HW2 model where "
               "a metric applies to it, and the cost of each stage (calls, tokens, approximate cost).",
               "**Three annotated examples.** Quote the row and give your judgement. Choose examples that show what "
               "your metrics capture or miss, e.g. the best real threat the LLM found that you missed, its most "
               "convincing hallucination, a threat of yours it missed and why.",
               "**Limitations, 100\u2013200 words.** Where could your metrics mislead a reader?"], kind="number"),
      H2("Ideas, not requirements"),
      table([["Family", "Example questions"],
             ["Correctness", "What share of LLM threats are real KidsTube threats? Mapped to the right node?"],
             ["Coverage", "What share of the real threats (yours and the LLM's together) did each approach find? "
                          "Per LINDDUN category?"],
             ["Groundedness", "Does the cited evidence support the threat? Does the LLM confuse \u201cdescribed\u201d "
                              "with \u201cimplemented\u201d?"],
             ["Specificity / hallucination", "Is the threat specific to KidsTube, or true of any web app? Does it "
                                             "depend on something KidsTube does not have?"],
             ["Severity-weighted", "Did it find the threats that matter most for children's data and COPPA?"],
             ["Effort and cost", "Expert review minutes, tokens or dollars per valid threat"],
             ["Agreement", "How much do Stage A and Stage B agree with each other, or with you?"]],
            [1.7, 4.8]),
      Spacer(1, 5),
      P("**Optional helper.** `tm compare` pairs your manual rows with LLM rows and writes a sheet with a suggested "
        "label scheme (`match`, `valid_new`, `wrong_node`, `generic`, `hallucinated`, `duplicate`, `llm_missed`, "
        "`my_error`); `tm score` turns those labels into precision- and recall-style numbers. You may use it, add "
        "columns for your own judgements, or build something different. Auto-matching is only a first pass. "
        "Using the helper's numbers without defining and defending them does not count as choosing metrics."),
      P("Judge LLM threats by the same standard as your own: grounded in the KidsTube documentation, the source "
        "code or the privacy policy, and mapped to the right node. Check claims against the docs, and the VM where "
        "needed, before you call a threat real."),
      P("Finally, update your HW2 risk table: add every real threat the LLM found that you missed, with severity, "
        "likelihood and mitigation, marked \u201cfound by LLM\u201d.")]

h += [H1("Reflection"),
      P("Write 400\u2013600 words, separate from your HW2 reflection, about what Stages A to C taught you. Your "
        "reflection must draw on **each** of Stage A, Stage B and Stage C, and address at least four of these "
        "with KidsTube-specific evidence:"),
      bullets(["**A vs. B.** Which real threats appeared only with the structured pipeline, and which only with the "
               "naive prompt? Stage B cost far more calls and tokens than Stage A. Was it worth it?",
               "**The model's view of the system.** What does Stage A's DFD reveal about what the model understood "
               "of KidsTube? Did Stage B, given your DFD, avoid those mistakes?",
               "**Categories.** Which LINDDUN categories did the LLM handle well, and which poorly, in each stage? "
               "Why might that be?",
               "**Your metrics.** What did your Stage C metrics capture and what did they miss? Would a different "
               "metric have changed your conclusion about A vs. B? Which judgement was hardest to make consistently?",
               "**Expert knowledge.** What did the LLM get wrong that only someone who used the app or read the "
               "source code would catch? Did it keep \u201cdescribed\u201d and \u201cimplemented\u201d apart? Did you?",
               "**Your own model.** Did seeing the LLM's threats change your view of your HW2 threat model? Which of "
               "your threats was weakest?",
               "**Data handling.** Stage A sent the whole redacted document; Stage B sent chunks of it hundreds of "
               "times. What did you send to the provider, and what would a privacy review of your own pipeline say?",
               "**Practice.** How would you use an LLM in a real privacy review at a company, and where would you "
               "forbid it?"])]

h += [H1("Deliverables"),
      P("Submit one PDF with your answers to Canvas, and upload a zip of your notebooks and output folders "
        "alongside it."),
      table([["Item", "Where"],
             ["Provider, model, date and data settings used (API or chat UI, retention/training settings)", "PDF"],
             ["Stage A transcript and how its DFD differed from yours", "PDF appendix"],
             ["Stage B settings and run stats (calls, tokens, time, cost); prompt edits, if any", "PDF"],
             ["Stage C: metric definitions and justification, results table, three annotated examples, "
              "limitations", "PDF"],
             ["Updated HW2 risk table with LLM-found threats", "PDF"],
             ["Reflection, 400\u2013600 words, covering Stages A, B and C", "PDF"],
             ["The three notebooks, **executed with their outputs**, and the `outputs/` folders: "
              "`stageA/`, `stageB_trial/`, `baseline/` (with `config_used.yaml`, `run_stats.json`, "
              "`structured_log.jsonl`) and `stageC/` (your judgement CSVs and `metrics.csv`); `my_dfd.yaml`",
              "zip"]],
            [5.1, 1.4]),
      Spacer(1, 6),
      P("You may use LLMs to help with setup and code, including the metric code in Stage C, but not to make the "
        "Stage C judgements or to write the reflection. The judgment is the assignment. Remove API keys from "
        "notebooks before you zip them.")]

h += [H1("Appendix: starter prompts"),
      P("The same prompts are in the repo's `prompts/` folder. The structured pipeline's own prompts are "
        "`structured_system.md` and `structured_user.md`."),
      H2("Stage A: naive prompt"),
      P("Sent exactly as written by the Stage A notebook, with the redacted documentation attached."),
      box(wrap(prompt_text("stage_a_naive.md")))]

chat = (ROOT / "prompts/stage_b_chat.md").read_text(encoding="utf-8")
m1 = chat.split("## Message 1 (context, send once)", 1)[1].split("## Message 2", 1)[0].strip()
m2 = chat.split("## Message 2 (repeat per interaction)", 1)[1].strip()
h += [KeepTogether([H2("Stage B, chat version: message 1 (send once)"), box(wrap(m1))]),
      KeepTogether([H2("Stage B, chat version: message 2 (once per interaction)"), box(wrap(m2))])]

build(ROOT / "HW - LLM-Assisted Threat Modeling.pdf", "HW: LLM-Assisted Threat Modeling of KidsTube", SHORT, h)

# =============================================================================== rubric
r = [Paragraph("HW: Grading Rubric", S["title"]),
     P("LLM-Assisted Threat Modeling of KidsTube", "sub"), Spacer(1, 8),
     P("This homework is graded out of 100 points. Points reward your judgment, not the quality of the LLM's "
       "output, so using a weaker model costs you nothing."),
     table([["Component", "Pts", "Full credit", "Common deductions"],
            ["Setup and data handling", "5", "Provider, model, date and retention settings stated; redacted inputs "
             "used; no API keys in submitted notebooks", "Unredacted credentials sent (\u22125); model not named "
             "(\u22122); API key left in a notebook (\u22122)"],
            ["Stage A", "15", "Notebook executed with outputs (or chat transcript pasted in); prompt sent verbatim "
             "as one request; transcript attached; CSV mapped to own DFD; 2\u20133 sentence DFD comparison",
             "Prompt coached, edited or followed up (\u22125); no transcript (\u22123); no DFD comparison (\u22123); "
             "interactions not mapped (\u22122)"],
            ["Stage B", "20", "Notebook executed with outputs; trial run inspected; full DFD run with default "
             "settings; settings, calls, tokens, time and cost reported; prompt edits described",
             "Partial DFD run without reason (\u22128); no settings or stats (\u22125); trial log not inspected "
             "(\u22122); prompt edits not described (\u22123)"],
            ["Stage C: metric design", "15", "Three or more metrics with operational definitions; each justified "
             "for privacy threat modeling of KidsTube; correctness and coverage both measured; limitations "
             "discussed", "Metric missing or undefined (\u22124 each); helper output used without justification "
             "(\u22126); no correctness or no coverage metric (\u22124); no limitations (\u22123)"],
            ["Stage C: evaluation and evidence", "20", "Same metrics applied to Stages A and B; per-row judgement "
             "files hold up on a 10-row TA spot-check; results table with cost complete; three annotated "
             "examples", "Each indefensible judgement in the spot-check (\u22122, max \u221210); metric not "
             "applied to both stages (\u22124); missing example (\u22123 each)"],
            ["Updated risk table", "10", "Every real LLM-found threat added with severity, likelihood and "
             "mitigation, marked \u201cfound by LLM\u201d", "LLM-found threat not carried over (\u22122 each, "
             "max \u22126)"],
            ["Reflection", "15", "400\u2013600 words; draws on Stages A, B and C; four or more prompts addressed "
             "with KidsTube-specific evidence", "Generic \u201cAI is helpful but imperfect\u201d (\u22128); a stage "
             "not discussed (\u22123 each); under 400 words (\u22123)"]],
           [1.35, 0.4, 2.45, 2.3]),
     Spacer(1, 8),
     P("Stage C is open-ended: there is no \u201cright\u201d set of metrics. Credit goes to metrics that are "
       "precisely defined, relevant to privacy threat modeling, applied consistently, and honest about their "
       "limits. Judging one of your own HW2 threats invalid does not cost points. Honest re-assessment of your own "
       "work is part of what this homework rewards.")]

build(ROOT / "HW - Grading Rubric.pdf", "HW: Grading Rubric - LLM-Assisted Threat Modeling of KidsTube",
      "HW: Grading Rubric", r)
