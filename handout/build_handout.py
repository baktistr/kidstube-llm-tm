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
        "stage, use DARE (`dare.cmu.edu`) as the LLM, and finish with a reflection:"),
      bullets(["**Stage A, naive prompting.** One prompt, one request, the redacted documentation attached. "
               "Notebook: `notebooks/stage_a_naive.ipynb`.",
               "**Stage B, structured prompting with RAG.** One DFD interaction at a time, with retrieved excerpts of the "
               "KidsTube documentation and the LINDDUN threat trees. "
               "Notebook: `notebooks/stage_b_structured.ipynb`.",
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
               "Run `python -m tm check`. It validates your DFD and prints how many messages Stage B needs, "
               "at no cost.",
               "Log in to DARE at `dare.cmu.edu` and check your wallet balance.",
               "Run all three notebooks once with `provider: mock` in `config.yaml`. It costs nothing and "
               "tests your whole setup."], kind="check")]

h += [H2("Which LLM: DARE"),
      P("Use **DARE** (`dare.cmu.edu`), the Dietrich College platform that gives you many models in one chat app. "
        "DARE has no API, so the notebooks prepare what you send and process what you paste back. In `config.yaml`, "
        "set `provider: dare` and `model:` to the model name as DARE shows it. Use these settings in every "
        "conversation:"),
      table([["DARE setting", "Stage A", "Stage B"],
             ["Model", "One single model. No panel or council", "**The same model as in Stage A**"],
             ["System prompt", "None", "The Stage B system prompt, saved once in your prompt library"],
             ["Files", "The redacted documentation, attached as a **full file**, not embeddings",
              "None. The excerpts are already in each message"],
             ["Memory, web search, tools, MCP servers", "Off", "Off"],
             ["Temperature", "0.2, if the model allows it", "The same as in Stage A"],
             ["Output limit", "16,000 tokens, or the model's maximum", "8,000 tokens or more"],
             ["Conversations", "One new conversation, one message", "A new conversation for every interaction"]],
            [1.6, 2.45, 2.45]),
      Spacer(1, 5),
      P("**Watch your wallet.** Student budgets on DARE are small, typically about $5. Check what one Stage B message "
        "costs before you send the rest, and pick a cheaper model if you need to. A weaker model does not cost you "
        "points. Note the tokens and cost DARE reports for each stage; you need them in Stage C."),
      P("**Alternative.** If you have your own Anthropic, OpenAI or Gemini API key, or run a local model with Ollama, the "
        "notebooks can make the calls for you; see the README. Use one route and one model for both stages, and "
        "say which. Never put an API key in `config.yaml`, in `inputs/` or in a notebook cell you submit.")]

h += [H2("LLM settings"),
      P("All settings live in `config.yaml`. Leave them at their defaults; only the provider and model "
        "are yours to choose. DARE does not read this file, so set the model, temperature and output limit there too."),
      table([["Setting", "Default", "What it controls"],
             ["`llm.provider`, `llm.model`", "mock", "Which LLM is called"],
             ["`llm.temperature`", "0.2", "Sampling randomness; `null` for models that reject it"],
             ["`llm.max_tokens`", "2000", "API route only: maximum length of each answer (16000 for Stage A)"],
             ["`llm.params`", "none", "API route only: any other provider parameter, e.g. `top_p` or `seed`"],
             ["`retrieval.enabled`, `top_k_system`, `top_k_trees`", "on, 5, 4",
              "Whether and how much documentation and threat-tree text each question includes"],
             ["`run.out_dir`", "outputs/baseline", "Where Stage B results go"]],
            [2.2, 1.1, 3.2]),
      Spacer(1, 5),
      P("Every Stage B run (or import from DARE) saves `config_used.yaml` and `run_stats.json` next to its results, so each result can "
        "be traced to its settings.")]

h += [H2("Data handling"),
      P("The KidsTube documentation contains test-account passwords, six-digit codes and VM credentials. Sending "
        "them to a third-party LLM is itself a data disclosure, so:"),
      bullets(["Only send redacted material. The Stage A notebook redacts the documentation and shows you what "
               "it will send; `python -m tm redact <file>` does the same from the command line.",
               "Never upload VM credentials, `.env` files or database exports.",
               "DARE passes your messages on to the company behind the model you pick. Find out what applies to that "
               "model (retention, training) and say so in your report."])]

h += [H1("Stage A: naive prompting"),
      P("Stage A shows what a typical practitioner gets from one well-meant prompt. Do not coach the model; the "
        "point is to see its unaided behaviour. Work in `notebooks/stage_a_naive.ipynb`."),
      bullets(["Run the redaction cell and read its preview and redaction count before anything is sent.",
               "Send the Stage A prompt exactly as written (`prompts/stage_a_naive.md`; the notebook prints it) in **one "
               "new DARE conversation**, with `outputs/stageA/kidstube_redacted.txt` attached as a full file and no "
               "system prompt. Do not edit the prompt and do not send follow-up turns, not even \u201ccontinue\u201d.",
               "Paste the whole answer into the notebook's `PASTED_RESPONSE` cell, as markdown so the table survives. "
               "Enter the tokens and cost DARE shows. Keep a PDF or screenshot of the chat as well.",
               "The notebook saves the transcript to `outputs/stageA/transcript.md` for your appendix.",
               "It extracts the model's threat table into `stageA_threats_raw.csv`. Fix by hand anything the "
               "parser could not read, and say so.",
               "Map the model's interactions onto your DFD's interaction numbers in `INTERACTION_MAP`. Where a "
               "threat fits none of your interactions, use `none` and keep it. The result is "
               "`outputs/stageA/stageA_threats.csv`."], kind="number"),
      P("Also answer in 2\u20133 sentences, in the notebook: how did the model's DFD differ from yours? Which "
        "elements or flows did it add, merge or miss?")]

h += [H1("Stage B: structured prompting"),
      P("Stage B follows the LINDDUN Pro procedure instead of asking one big question. The notebook writes **one message "
        "per DFD interaction**. Each message holds the interaction from your DFD, the LINDDUN categories and positions "
        "(source, data flow, destination) to consider, and the most relevant excerpts of the KidsTube documentation "
        "and the threat trees. The model answers in JSON with node IDs and cited evidence. Work in "
        "`notebooks/stage_b_structured.ipynb`."),
      bullets(["Run the DFD check. Note the number of messages: one per interaction.",
               "**Trial.** Export one interaction to `outputs/stageB_trial/`. Save `chat/system_prompt.txt` in DARE's "
               "prompt library, start a new conversation with it, and paste the message from `chat/messages/`. Save the "
               "whole answer under the same file name in `chat/answers/`, then run the import cell.",
               "Read the trial's log in the notebook: what was retrieved, and what the model answered. If the excerpts "
               "look wrong, fix your DFD's `data` and `notes` fields; they drive retrieval. Rerun the trial if you "
               "change them. Check the cost of the trial message.",
               "**Full run.** Export all interactions to `outputs/baseline/` and do the same for each, every one in its "
               "own new conversation. This is the Stage B output you evaluate in Stage C.",
               "**Import.** The notebook reports answers that are missing, cut off or in the wrong file. Ask those "
               "again in a new conversation; do not repair threats by hand.",
               "Report the settings from `config_used.yaml` and the messages, tokens and cost. The notebook builds "
               "this table once you enter the numbers from DARE's usage page."], kind="number"),
      P("**Stage B uses retrieval-augmented generation (RAG).** For each interaction, the notebook searches the redacted "
        "documentation and the threat trees, puts the best-matching excerpts into the message, and the model answers "
        "from them. The search is BM25, which matches keywords, not meaning: if your DFD says \u201cbirthday\u201d and "
        "the documentation says \u201cdate of birth\u201d, it can miss the passage. Retrieval runs on your computer, so "
        "leave DARE's own RAG (embeddings) off."),
      P("RAG is not the only difference from Stage A. Stage B also gets your DFD, the threat trees, one interaction at a "
        "time, and a fixed answer format. If Stage B does better, do not credit RAG alone."),
      P("**Granularity.** One message covers all categories and positions of an interaction. The API route asks about "
        "each category and position separately, as you did by hand, which is finer but takes hundreds of calls. Say "
        "which route you used. You may edit the prompts in `prompts/`, but keep the original run's output and describe "
        "every change."),
      H2("Optional: DARE's workflow builder"),
      P("DARE also has a visual workflow builder that chains prompts, models and files, and can run them manually or in "
        "batches. It may let you run the Stage B messages without pasting each one. **We have not tested it for this "
        "homework, and you do not need it**: pasting earns the same credit. If you want to try it:"),
      bullets(["Build **one** step: the Stage B system prompt, the same model and temperature, no tools, no memory.",
               "Give it one message file from `chat/messages/` per run or batch item, so interactions stay independent.",
               "Do not add a second model, a judge, a panel or council, or a step that edits the answers. That would be "
               "a different method, and Stage C could no longer compare A and B fairly.",
               "Try it on the trial interaction first. Compare the answer with the pasted one, and check the cost before "
               "you run the full batch.",
               "Save each raw answer in `chat/answers/` under the message's file name and import it as usual. In your "
               "report, say that you used a workflow and include a screenshot of it."])]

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
               "a metric applies to it, and the cost of each stage (messages or calls, tokens, approximate cost).",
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
      bullets(["**A vs. B.** Which real threats appeared only with structured prompting, and which only with the "
               "naive prompt? Stage B cost more messages, tokens and effort than Stage A. Was it worth it?",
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
               "**Data handling.** Stage A sent the whole redacted document; Stage B sent chunks of it again with every "
               "message. What did you send, who received it, and what would a privacy review of your own pipeline say?",
               "**Practice.** How would you use an LLM in a real privacy review at a company, and where would you "
               "forbid it?"])]

h += [H1("Deliverables"),
      P("Submit one PDF with your answers to Canvas, and upload a zip of your notebooks and output folders "
        "alongside it."),
      table([["Item", "Where"],
             ["Provider, model, date and data settings used (DARE or API; what applies to that model's data)", "PDF"],
             ["Stage A transcript and how its DFD differed from yours", "PDF appendix"],
             ["Stage B settings and run stats (messages, tokens, cost); prompt edits and workflow screenshot, if any", "PDF"],
             ["Stage C: metric definitions and justification, results table, three annotated examples, "
              "limitations", "PDF"],
             ["Updated HW2 risk table with LLM-found threats", "PDF"],
             ["Reflection, 400\u2013600 words, covering Stages A, B and C", "PDF"],
             ["The three notebooks, **executed with their outputs**, and the `outputs/` folders: "
              "`stageA/`, `stageB_trial/`, `baseline/` (with `config_used.yaml`, `run_stats.json`, "
              "`structured_log.jsonl` and, with DARE, `chat/`) and `stageC/` (your judgement CSVs and `metrics.csv`); `my_dfd.yaml`",
              "zip"]],
            [5.1, 1.4]),
      Spacer(1, 6),
      P("You may use LLMs to help with setup and code, including the metric code in Stage C, but not to make the "
        "Stage C judgements or to write the reflection. The judgment is the assignment. Remove API keys from "
        "notebooks before you zip them.")]

h += [H1("Appendix: starter prompts"),
      P("The same prompts are in the repo's `prompts/` folder. The API route of Stage B uses "
        "`structured_system.md` and `structured_user.md` instead."),
      H2("Stage A: naive prompt"),
      P("Send it exactly as written, with the redacted documentation attached."),
      box(wrap(prompt_text("stage_a_naive.md")))]

h += [H2("Stage B: system prompt"),
      P("Save it once in DARE's prompt library. The notebook also writes it to `chat/system_prompt.txt`."),
      box(wrap(prompt_text("stage_b_dare_system.md"))),
      KeepTogether([H2("Stage B: message template"),
                    P("The notebook fills in the braces and writes one finished message per interaction."),
                    box(wrap(prompt_text("stage_b_dare_message.md")))])]

build(ROOT / "HW - LLM-Assisted Threat Modeling.pdf", "HW: LLM-Assisted Threat Modeling of KidsTube", SHORT, h)

# =============================================================================== rubric
r = [Paragraph("HW: Grading Rubric", S["title"]),
     P("LLM-Assisted Threat Modeling of KidsTube", "sub"), Spacer(1, 8),
     P("This homework is graded out of 100 points. Points reward your judgment, not the quality of the LLM's "
       "output, so using a weaker model costs you nothing."),
     table([["Component", "Pts", "Full credit", "Common deductions"],
            ["Setup and data handling", "5", "Provider, model, date and data settings stated; same model for Stages A and B; redacted inputs "
             "used; no API keys in submitted notebooks", "Unredacted credentials sent (\u22125); model not named "
             "(\u22122); API key left in a notebook (\u22122)"],
            ["Stage A", "15", "Notebook executed with outputs and the answer pasted in; prompt sent verbatim "
             "as one request; transcript attached; CSV mapped to own DFD; 2\u20133 sentence DFD comparison",
             "Prompt coached, edited or followed up (\u22125); no transcript (\u22123); no DFD comparison (\u22123); "
             "interactions not mapped (\u22122)"],
            ["Stage B", "20", "Notebook executed with outputs; trial run inspected; full DFD run with default "
             "settings; one new conversation per interaction; settings, messages, tokens and cost reported; prompt edits "
             "and any workflow described",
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
