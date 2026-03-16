"""
╔══════════════════════════════════════════════════════════════╗
║  DEEP RESEARCH AGENT                                        ║
║  Uses Claude API + Web Search for multi-pass research       ║
║  Exports to PDF and/or Word                                 ║
╚══════════════════════════════════════════════════════════════╝

Setup:
  pip install anthropic reportlab python-docx rich
  export ANTHROPIC_API_KEY=sk-ant-...

Usage:
  python research_agent.py
"""

import anthropic
import json
import os
import sys
import re
import time
from datetime import datetime
from pathlib import Path

# ── Rich for pretty terminal output ──────────────────────────
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Prompt, IntPrompt, Confirm
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
    from rich.markdown import Markdown
    from rich.table import Table
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    class FallbackConsole:
        def print(self, *args, **kwargs):
            text = str(args[0]) if args else ""
            # Strip rich markup
            text = re.sub(r'\[.*?\]', '', text)
            print(text)
        def rule(self, *args, **kwargs): print("─" * 60)
    console = FallbackConsole()


# ══════════════════════════════════════════════════════════════
#  CONFIG
# ══════════════════════════════════════════════════════════════

MODEL = "claude-sonnet-4-20250514"
OUTPUT_DIR = Path("./research_output")
OUTPUT_DIR.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════
#  CLAUDE API CLIENT
# ══════════════════════════════════════════════════════════════

def get_client():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        console.print("[red]ERROR: Set ANTHROPIC_API_KEY environment variable[/red]")
        console.print("  export ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)
    return anthropic.Anthropic(api_key=api_key)


def call_claude(client, system_prompt, user_prompt, use_web_search=True, max_tokens=16000):
    """Call Claude with optional web search. Returns the full text response."""
    
    tools = []
    if use_web_search:
        tools.append({
            "type": "web_search_20250305",
            "name": "web_search",
            "max_uses": 20
        })

    messages = [{"role": "user", "content": user_prompt}]
    
    full_text = ""
    search_count = 0
    
    # Agentic loop — let Claude keep searching until it's done
    while True:
        kwargs = {
            "model": MODEL,
            "max_tokens": max_tokens,
            "system": system_prompt,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools
        
        response = client.messages.create(**kwargs)
        
        for block in response.content:
            if hasattr(block, "text"):
                full_text += block.text
            if block.type == "tool_use":
                search_count += 1

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": "Search completed. Continue with your analysis."
                    })
            
            messages.append({"role": "user", "content": tool_results})
        else:
            break
    
    return full_text, search_count


# ══════════════════════════════════════════════════════════════
#  INTERVIEW — GATHER RESEARCH REQUIREMENTS
# ══════════════════════════════════════════════════════════════

def run_interview():
    """Interactive interview to gather research parameters."""
    
    console.print(Panel(
        "[bold cyan]DEEP RESEARCH AGENT[/bold cyan]\n\n"
        "I'll ask you a few questions, then run a multi-pass\n"
        "research process using Claude + web search.\n"
        "The more specific you are, the better the output.",
        border_style="cyan"
    ))
    
    # 1. Topic
    console.print("\n[bold yellow]1/6 — WHAT DO YOU WANT TO RESEARCH?[/bold yellow]")
    console.print("[dim]Be specific. Not 'AI' but 'how to use AI agents for customer support in SaaS'[/dim]")
    topic = Prompt.ask("  [green]Topic[/green]") if HAS_RICH else input("  Topic: ")
    
    # 2. Category
    console.print("\n[bold yellow]2/6 — WHAT CATEGORY?[/bold yellow]")
    categories = [
        "Learning / Exam Prep / Study Guide",
        "Deep Knowledge / Religion / Philosophy / History",
        "Market Research / Business / Industry",
        "Technology / How Things Work",
        "Personal Decision / Life Choice",
        "Current Events / Policy / Geopolitics",
        "General Deep Dive"
    ]
    for i, cat in enumerate(categories, 1):
        console.print(f"  [white]{i}. {cat}[/white]")
    
    if HAS_RICH:
        cat_num = IntPrompt.ask("  [green]Pick a number[/green]", default=7)
    else:
        cat_num = int(input("  Pick a number (1-7): ") or "7")
    cat_num = max(1, min(7, cat_num))
    category = categories[cat_num - 1]
    
    # 3. Specific questions
    console.print("\n[bold yellow]3/6 — WHAT SPECIFIC QUESTIONS DO YOU WANT ANSWERED?[/bold yellow]")
    console.print("[dim]Enter one per line. Type 'done' when finished. Aim for 3-7.[/dim]")
    
    questions = []
    q_num = 1
    while True:
        if HAS_RICH:
            q = Prompt.ask(f"  [green]Q{q_num}[/green] [dim](or 'done')[/dim]")
        else:
            q = input(f"  Q{q_num} (or 'done'): ")
        
        if q.strip().lower() == "done":
            if questions:
                break
            console.print("  [red]Need at least one question.[/red]")
            continue
        if q.strip():
            questions.append(q.strip())
            q_num += 1
    
    # 4. Perspective
    console.print("\n[bold yellow]4/6 — WHO ARE YOU?[/bold yellow]")
    console.print("[dim]This shapes the tone and depth of the research.[/dim]")
    if HAS_RICH:
        perspective = Prompt.ask("  [green]Your perspective[/green]",
            default="Curious person who wants deep understanding")
    else:
        perspective = input("  Your perspective (or Enter for default): ") or "Curious person who wants deep understanding"
    
    # 5. Depth
    console.print("\n[bold yellow]5/6 — HOW DEEP?[/bold yellow]")
    depths = [
        "Comprehensive — leave no stone unturned (5000+ words, more API calls)",
        "Thorough — solid depth, well-rounded (2000-4000 words)",
        "Focused — key points with real depth (1000-2000 words)"
    ]
    for i, d in enumerate(depths, 1):
        console.print(f"  [white]{i}. {d}[/white]")
    
    if HAS_RICH:
        depth_num = IntPrompt.ask("  [green]Pick depth[/green]", default=1)
    else:
        depth_num = int(input("  Pick depth (1-3): ") or "1")
    depth_num = max(1, min(3, depth_num))
    
    # 6. Export format
    console.print("\n[bold yellow]6/6 — EXPORT FORMAT?[/bold yellow]")
    formats = ["PDF", "Word (.docx)", "Both", "Markdown only"]
    for i, f in enumerate(formats, 1):
        console.print(f"  [white]{i}. {f}[/white]")
    
    if HAS_RICH:
        fmt_num = IntPrompt.ask("  [green]Pick format[/green]", default=3)
    else:
        fmt_num = int(input("  Pick format (1-4): ") or "3")
    fmt_num = max(1, min(4, fmt_num))
    export_format = ["pdf", "docx", "both", "md"][fmt_num - 1]
    
    return {
        "topic": topic,
        "category": category,
        "questions": questions,
        "perspective": perspective,
        "depth": depth_num,
        "export_format": export_format,
    }


# ══════════════════════════════════════════════════════════════
#  RESEARCH PHASES
# ══════════════════════════════════════════════════════════════

ANALYST_SYSTEM = """You are a senior research analyst. You produce institutional-grade research.

RULES:
- Use web search extensively — search for EVERY major claim before writing
- Use SPECIFIC data: numbers, dates, names, percentages — never vague language
- Cross-reference claims across multiple sources
- If sources disagree, state both views
- If evidence is thin, say so honestly
- Prioritize primary sources: official docs, papers, expert analysis
- Find the most recent information (2025-2026 preferred)
- Include contrarian/minority views, not just consensus
- Be direct and clear — no filler, no fluff"""


def phase_research_plan(client, params):
    """Phase 1: Create a research plan with specific search queries."""
    
    console.print("\n[bold cyan]━━━ PHASE 1: RESEARCH PLANNING ━━━[/bold cyan]")
    
    questions_text = "\n".join(f"  {i+1}. {q}" for i, q in enumerate(params["questions"]))
    
    prompt = f"""I need to research this topic thoroughly:

TOPIC: {params["topic"]}
CATEGORY: {params["category"]}
PERSPECTIVE: {params["perspective"]}

SPECIFIC QUESTIONS:
{questions_text}

Create a research plan. For each question, list 2-4 specific web searches you would run to find authoritative answers. Also identify 2-3 BROADER searches for context and background.

Format your plan as a clear numbered list. Think about what primary sources, data, and expert views we need."""

    with console.status("[bold green]Planning research strategy..."):
        plan, searches = call_claude(client, ANALYST_SYSTEM, prompt, use_web_search=False)
    
    console.print(f"  [green]✓[/green] Research plan created")
    return plan


def phase_broad_research(client, params, plan):
    """Phase 2: Broad landscape research with web search."""
    
    console.print("\n[bold cyan]━━━ PHASE 2: BROAD RESEARCH ━━━[/bold cyan]")
    
    questions_text = "\n".join(f"  {i+1}. {q}" for i, q in enumerate(params["questions"]))
    
    prompt = f"""Execute broad research on this topic. Search the web extensively.

TOPIC: {params["topic"]}
CATEGORY: {params["category"]}

QUESTIONS TO ANSWER:
{questions_text}

RESEARCH PLAN:
{plan}

Search the web for background, context, key players, recent developments, and foundational information about this topic. Cast a wide net. I want you to search for at least 8-10 different queries to build a comprehensive picture.

Write up your findings as detailed research notes — include specific data, sources, dates, and any contradictions you find. This is raw research, not a final report."""

    with console.status("[bold green]Searching the web broadly... (this takes a few minutes)"):
        broad_research, search_count = call_claude(client, ANALYST_SYSTEM, prompt, use_web_search=True)
    
    console.print(f"  [green]✓[/green] Broad research complete ({search_count} web searches)")
    return broad_research


def phase_deep_dives(client, params, broad_research):
    """Phase 3: Deep dive into each specific question."""
    
    console.print("\n[bold cyan]━━━ PHASE 3: DEEP DIVES ━━━[/bold cyan]")
    
    deep_findings = []
    total_searches = 0
    
    for i, question in enumerate(params["questions"]):
        console.print(f"\n  [yellow]Diving deep into Q{i+1}:[/yellow] {question}")
        
        prompt = f"""You are researching this specific question in depth:

QUESTION: {question}

BROADER TOPIC: {params["topic"]}
MY PERSPECTIVE: {params["perspective"]}

WHAT WE ALREADY KNOW (from broad research):
{broad_research[:4000]}

Now go DEEPER on this specific question. Search the web for:
- The most authoritative and recent sources on this exact question
- Specific data, evidence, and expert opinions
- Practical, actionable information
- Contrarian views or common misconceptions
- Primary sources (official docs, papers, expert interviews)

Search for at least 4-5 different queries targeting this specific question.

Write detailed research notes with specific findings, data, and source references."""

        with console.status(f"[bold green]Deep diving Q{i+1}..."):
            findings, search_count = call_claude(client, ANALYST_SYSTEM, prompt, use_web_search=True)
        
        deep_findings.append({"question": question, "findings": findings})
        total_searches += search_count
        console.print(f"  [green]✓[/green] Q{i+1} complete ({search_count} searches)")
    
    console.print(f"\n  [green]✓[/green] All deep dives complete ({total_searches} total searches)")
    return deep_findings


def phase_synthesis(client, params, broad_research, deep_findings):
    """Phase 4: Synthesize all research into a final polished report."""
    
    console.print("\n[bold cyan]━━━ PHASE 4: SYNTHESIZING FINAL REPORT ━━━[/bold cyan]")
    
    findings_text = ""
    for i, df in enumerate(deep_findings):
        findings_text += f"\n\n--- DEEP DIVE: {df['question']} ---\n{df['findings']}"
    
    depth_labels = {
        1: "5,000-8,000 words. Leave no stone unturned. This should be the single best resource on this topic.",
        2: "2,500-4,000 words. Cover all major angles with real depth.",
        3: "1,200-2,000 words. Hit the most important points with genuine depth.",
    }
    depth_instruction = depth_labels[params["depth"]]
    
    category_extras = {
        "Learning / Exam Prep / Study Guide": """
Include: learning roadmap (beginner→advanced), core concepts breakdown, best resources (free then paid),
exam strategy if applicable, a week-by-week study plan, and a quick-reference cheat sheet.""",
        "Deep Knowledge / Religion / Philosophy / History": """
Include: multiple scholarly perspectives and schools of thought, original-language terms where relevant,
primary text references, historical development of the ideas, and practical application/relevance today.""",
        "Market Research / Business / Industry": """
Include: market sizing with specific numbers, competitive landscape, key players analysis,
revenue/funding data, SWOT or similar framework, and strategic recommendations.""",
        "Technology / How Things Work": """
Include: architecture or system overview, comparison of approaches/alternatives,
real-world case studies, performance data/benchmarks, and practical implementation guidance.""",
        "Personal Decision / Life Choice": """
Include: specific data relevant to the decision, decision framework, scenario analysis
(optimistic/pessimistic), cost-benefit breakdown, and common regrets others report.""",
        "Current Events / Policy / Geopolitics": """
Include: timeline of events, multiple analytical perspectives, key actors and motivations,
historical precedents, and likely scenarios going forward.""",
        "General Deep Dive": ""
    }
    extra = category_extras.get(params["category"], "")
    
    prompt = f"""You have completed extensive research. Now synthesize EVERYTHING into a polished, publication-quality report.

TOPIC: {params["topic"]}
PERSPECTIVE: {params["perspective"]}
TARGET LENGTH: {depth_instruction}

BROAD RESEARCH:
{broad_research[:6000]}

DEEP DIVE FINDINGS:
{findings_text[:12000]}

Write the final report with this structure:

# EXECUTIVE SUMMARY
5-7 sentences. The key takeaways if someone reads nothing else.

# BACKGROUND & CONTEXT
What someone needs to know to understand this topic.

# DETAILED ANALYSIS
Address each research question as its own section with a clear heading.
For each: direct answer first, then deep evidence/context/nuance.
Use specific data, numbers, dates, names throughout.

# WHAT MOST PEOPLE GET WRONG
Common misconceptions and outdated information that still circulates.

# ACTIONABLE NEXT STEPS
Concrete, numbered list of what to do next. Be specific.

# KEY SOURCES & FURTHER READING
The most important resources, organized by: Start Here / Go Deeper / Stay Current.
{extra}

QUALITY RULES:
- Write in clear, direct language — like a brilliant expert friend, not a textbook
- Every claim backed by evidence from your research
- Specific numbers and dates, never "many experts" or "significant growth"
- Admit gaps honestly
- Make it ACTIONABLE — reader should know exactly what to do next"""

    with console.status("[bold green]Synthesizing final report... (this takes a few minutes)"):
        report, _ = call_claude(client, ANALYST_SYSTEM, prompt, use_web_search=False, max_tokens=16000)
    
    console.print(f"  [green]✓[/green] Final report synthesized")
    return report


# ══════════════════════════════════════════════════════════════
#  EXPORT — PDF, DOCX, MARKDOWN
# ══════════════════════════════════════════════════════════════

def sanitize_filename(topic):
    """Create a safe filename from the topic."""
    safe = re.sub(r'[^\w\s-]', '', topic)[:50].strip()
    safe = re.sub(r'\s+', '_', safe)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    return f"research_{safe}_{timestamp}"


def export_markdown(report, topic, filepath):
    """Export report as Markdown."""
    header = f"""---
title: "Research Report: {topic}"
date: {datetime.now().strftime("%Y-%m-%d %H:%M")}
generated_by: Deep Research Agent (Claude)
---

"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(header + report)
    console.print(f"  [green]✓[/green] Markdown: {filepath}")


def export_pdf(report, topic, filepath):
    """Export report as PDF using reportlab."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib.enums import TA_LEFT, TA_CENTER
        from reportlab.lib.colors import HexColor
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, PageBreak,
            Table as RLTable, TableStyle, KeepTogether
        )
    except ImportError:
        console.print("  [red]✗ Install reportlab: pip install reportlab[/red]")
        return
    
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=letter,
        rightMargin=72, leftMargin=72,
        topMargin=72, bottomMargin=72
    )
    
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        "ReportTitle", parent=styles["Title"],
        fontSize=22, spaceAfter=6, textColor=HexColor("#1a1a2e"),
        fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "ReportSubtitle", parent=styles["Normal"],
        fontSize=11, spaceAfter=20, textColor=HexColor("#666666"),
        fontName="Helvetica"
    ))
    styles.add(ParagraphStyle(
        "SectionHead", parent=styles["Heading1"],
        fontSize=16, spaceBefore=24, spaceAfter=12,
        textColor=HexColor("#1a1a2e"), fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "SubHead", parent=styles["Heading2"],
        fontSize=13, spaceBefore=18, spaceAfter=8,
        textColor=HexColor("#2d3436"), fontName="Helvetica-Bold"
    ))
    styles.add(ParagraphStyle(
        "BodyText2", parent=styles["Normal"],
        fontSize=10.5, leading=15, spaceAfter=8,
        fontName="Helvetica"
    ))
    styles.add(ParagraphStyle(
        "BulletText", parent=styles["Normal"],
        fontSize=10.5, leading=15, spaceAfter=4,
        leftIndent=20, fontName="Helvetica"
    ))
    
    story = []
    
    story.append(Spacer(1, 2 * inch))
    story.append(Paragraph(f"Research Report", styles["ReportTitle"]))
    story.append(Paragraph(topic, styles["SectionHead"]))
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph(
        f"Generated {datetime.now().strftime('%B %d, %Y at %I:%M %p')}<br/>"
        f"Deep Research Agent — powered by Claude",
        styles["ReportSubtitle"]
    ))
    story.append(PageBreak())
    
    lines = report.split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 6))
            continue
        
        stripped = stripped.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        
        if stripped.startswith("# "):
            text = stripped[2:].replace("*", "")
            story.append(Paragraph(text, styles["SectionHead"]))
        elif stripped.startswith("## "):
            text = stripped[3:].replace("*", "")
            story.append(Paragraph(text, styles["SubHead"]))
        elif stripped.startswith("### "):
            text = stripped[4:].replace("*", "")
            story.append(Paragraph(f"<b>{text}</b>", styles["BodyText2"]))
        elif stripped.startswith("- ") or stripped.startswith("• "):
            text = stripped[2:]
            text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
            story.append(Paragraph(f"• {text}", styles["BulletText"]))
        elif re.match(r'^\d+\.', stripped):
            text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', stripped)
            story.append(Paragraph(text, styles["BulletText"]))
        else:
            text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', stripped)
            story.append(Paragraph(text, styles["BodyText2"]))
    
    doc.build(story)
    console.print(f"  [green]✓[/green] PDF: {filepath}")


def export_docx(report, topic, filepath):
    """Export report as Word document."""
    try:
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        console.print("  [red]✗ Install python-docx: pip install python-docx[/red]")
        return
    
    doc = Document()
    
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Calibri"
    font.size = Pt(11)
    
    title = doc.add_heading("Research Report", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run(topic)
    run.font.size = Pt(14)
    run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
    
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run(
        f"Generated {datetime.now().strftime('%B %d, %Y at %I:%M %p')}\n"
        f"Deep Research Agent — powered by Claude"
    )
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
    
    doc.add_page_break()
    
    lines = report.split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        
        if stripped.startswith("# "):
            text = stripped[2:].replace("*", "")
            doc.add_heading(text, level=1)
        elif stripped.startswith("## "):
            text = stripped[3:].replace("*", "")
            doc.add_heading(text, level=2)
        elif stripped.startswith("### "):
            text = stripped[4:].replace("*", "")
            doc.add_heading(text, level=3)
        elif stripped.startswith("- ") or stripped.startswith("• "):
            text = stripped[2:]
            p = doc.add_paragraph(style="List Bullet")
            _add_formatted_text(p, text)
        elif re.match(r'^(\d+)\.\s', stripped):
            text = re.sub(r'^\d+\.\s*', '', stripped)
            p = doc.add_paragraph(style="List Number")
            _add_formatted_text(p, text)
        else:
            p = doc.add_paragraph()
            _add_formatted_text(p, stripped)
    
    doc.save(str(filepath))
    console.print(f"  [green]✓[/green] Word: {filepath}")


def _add_formatted_text(paragraph, text):
    """Add text with **bold** markdown to a docx paragraph."""
    from docx.shared import Pt
    parts = re.split(r'(\*\*.+?\*\*)', text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)


# ══════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════

def main():
    client = get_client()
    
    # Interview
    params = run_interview()
    
    # Confirm
    console.print("\n")
    console.rule("[bold cyan]RESEARCH PLAN[/bold cyan]")
    console.print(f"  [bold]Topic:[/bold]    {params['topic']}")
    console.print(f"  [bold]Category:[/bold] {params['category']}")
    console.print(f"  [bold]Questions:[/bold] {len(params['questions'])}")
    for i, q in enumerate(params["questions"], 1):
        console.print(f"    {i}. {q}")
    console.print(f"  [bold]Depth:[/bold]    {['','Comprehensive','Thorough','Focused'][params['depth']]}")
    console.print(f"  [bold]Export:[/bold]   {params['export_format'].upper()}")
    console.print()
    
    if HAS_RICH:
        go = Confirm.ask("  [yellow]Start research?[/yellow]", default=True)
    else:
        go = input("  Start research? (Y/n): ").strip().lower() != "n"
    
    if not go:
        console.print("  Cancelled.")
        return
    
    start_time = time.time()
    
    # ── Phase 1: Plan ──
    plan = phase_research_plan(client, params)
    
    # ── Phase 2: Broad Research ──
    broad_research = phase_broad_research(client, params, plan)
    
    # ── Phase 3: Deep Dives ──
    deep_findings = phase_deep_dives(client, params, broad_research)
    
    # ── Phase 4: Synthesis ──
    report = phase_synthesis(client, params, broad_research, deep_findings)
    
    elapsed = time.time() - start_time
    minutes = int(elapsed // 60)
    seconds = int(elapsed % 60)
    
    console.print(f"\n[bold green]━━━ RESEARCH COMPLETE ({minutes}m {seconds}s) ━━━[/bold green]")
    
    # ── Export ──
    console.print("\n[bold cyan]━━━ EXPORTING ━━━[/bold cyan]")
    
    base_name = sanitize_filename(params["topic"])
    
    md_path = OUTPUT_DIR / f"{base_name}.md"
    export_markdown(report, params["topic"], md_path)
    
    fmt = params["export_format"]
    if fmt in ("pdf", "both"):
        pdf_path = OUTPUT_DIR / f"{base_name}.pdf"
        export_pdf(report, params["topic"], pdf_path)
    
    if fmt in ("docx", "both"):
        docx_path = OUTPUT_DIR / f"{base_name}.docx"
        export_docx(report, params["topic"], docx_path)
    
    # Done
    console.print("\n")
    console.print(Panel(
        f"[bold green]DONE![/bold green]\n\n"
        f"Files saved to: [cyan]{OUTPUT_DIR.absolute()}[/cyan]\n"
        f"Research time: {minutes}m {seconds}s",
        border_style="green",
        title="Research Complete"
    ))


if __name__ == "__main__":
    main()
