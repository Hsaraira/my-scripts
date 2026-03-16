# Deep Research Agent

An interactive CLI tool that uses Claude API + web search to run multi-pass deep research on any topic, then exports a polished report as PDF, Word, or Markdown.

## How It Works

```
You (topic + questions)
        │
        ▼
┌─────────────────────┐
│  PHASE 1: PLANNING  │  Claude creates a research strategy
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  PHASE 2: BROAD     │  Claude + web search — 8-10 searches
│  RESEARCH           │  mapping the landscape
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  PHASE 3: DEEP      │  Claude + web search — 4-5 searches
│  DIVES              │  PER question (runs in a loop)
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  PHASE 4: SYNTHESIS  │  Claude combines everything into
│                      │  a polished, structured report
└────────┬────────────┘
         ▼
   PDF / Word / Markdown
```

Total: ~20-50 web searches per research session depending on depth and number of questions.

## Setup (One Time)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your API key
#    Windows PowerShell:
$env:ANTHROPIC_API_KEY = "sk-ant-your-key-here"

#    Mac/Linux:
export ANTHROPIC_API_KEY=sk-ant-your-key-here

#    Or add it permanently to your shell profile
```

## Usage

```bash
python research_agent.py
```

The script will ask you:
1. **What to research** — your topic
2. **Category** — exam prep, religion, market research, tech, etc.
3. **Specific questions** — the exact questions you want answered (3-7)
4. **Who you are** — shapes tone and depth
5. **How deep** — comprehensive / thorough / focused
6. **Export format** — PDF, Word, both, or Markdown

Then it runs 4 phases of research automatically and exports to `./research_output/`.

## Example Topics

- "How to study for the Okta Certified Professional exam"
- "The concept of Tawakkul in Islam — Quranic references and scholarly interpretations"
- "Why octopuses are considered the most intelligent invertebrates"
- "Should I switch from IT helpdesk to cloud engineering in 2026"
- "State of the electric vehicle market in the US — key players and investment opportunities"
- "How does mRNA vaccine technology work and what's the pipeline beyond COVID"

## Cost Estimate

Each research run uses roughly:
- **Focused depth**: ~50K-80K tokens → ~$0.50-$1.00
- **Thorough depth**: ~100K-150K tokens → ~$1.00-$2.00
- **Comprehensive depth**: ~150K-250K tokens → ~$2.00-$4.00

(Based on Claude Sonnet pricing. Actual cost varies by topic complexity.)

## Cursor Integration

Open this folder in Cursor. You can:
- Run `python research_agent.py` from the terminal
- Edit the prompts in the `phase_*` functions to customize behavior
- Add new export formats
- Modify the interview questions

## Customization

- **Change the model**: Edit `MODEL` at the top of `research_agent.py`
- **More/fewer searches**: Adjust `max_uses` in the web search tool config
- **Custom report structure**: Edit the synthesis prompt in `phase_synthesis()`
- **Add phases**: The architecture is modular — add a `phase_fact_check()` or `phase_counter_arguments()` easily
