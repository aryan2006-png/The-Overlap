# The Overlap — Talk About This (Domain 02 · PS 04)

> *"Two strangers always share more than they think. Build tools that discover, visualise and celebrate what two people have in common."*

A classy, deeply animated **Full-Stack Web Application** built for **PS 04: Talk About This** using Python, SQLite, Server-Sent Events (SSE), and an interactive HTML5 Canvas Constellation Visualizer.

## Key Features & PS 04 Checklist

- **Both Enter Their Interests**:
  - **Side-by-Side Mode**: Instant dual input studio with smart category autocomplete, quick-add suggestions, and 1-click curated demo personas.
  - **Live Two-Device Sync Room (SSE)**: Create a 6-character room code (`OVL-XXXX`) and share an invite link so two strangers can add interests live from separate devices/tabs.
- **Exact & Related Overlaps (`cricket` & `football` = `Sports`)**:
  - Multi-tier **Semantic Overlap Engine** spanning 14+ interest domains, sub-clusters, alias normalization, fuzzy matching, and cross-domain bridges.
  - **Interactive Overlap Constellation Canvas**: High-DPI animated Venn & node-bridge graph with traveling light pulses, hover inspection tooltips, and draggable physics nodes.
- **10 Personalised Conversation Starters**:
  - Always generates **10 tailored prompts** referencing both names and their specific exact/related bridges.
  - Switch between **Bento Grid (10 cards)** with 3D hover tilt and **Focus Deck** (keyboard/arrow card spotlight).
  - Star favorites, mark prompts as *Talked About* (with sparkle burst), and save personal memory notes directly to SQLite.
- **Bonus — Light & Deep Modes**:
  - **Conversation Depth**: Toggle seamlessly between **Light Mode** (playful icebreakers & friendly debates) and **Deep Mode** (thoughtful, values-driven stories).
  - **Visual Theme**: Switch between **Porcelain Daylight** and **Midnight Velvet** dark mode.
- **Bonus — AI-Generated Starters**:
  - Works 100% offline/locally via the built-in Semantic Bridge Engine, and supports live **Gemini** or **OpenAI** API enhancement via environment variables (`GEMINI_API_KEY` / `OPENAI_API_KEY`) or the in-app **AI Studio** drawer.

## Quick Start

```bash
cd /Users/aryan/.gemini/antigravity/scratch/the-overlap-ps04
python3 server.py
```

Open `http://127.0.0.1:8040` in your browser.

## Project Structure

- `server.py` — Threaded HTTP + REST API + real-time SSE server
- `db.py` — SQLite persistence (`rooms`, `sessions`, `starter_interactions`)
- `overlap_engine.py` — Semantic taxonomy, bridge discovery, 10-starter synthesizer & optional LLM enhancer
- `static/index.html`, `static/styles.css`, `static/constellation.js`, `static/app.js` — Editorial UI, animated Canvas Venn Constellation, 3D starter cards, Focus Deck & Live Room sync
