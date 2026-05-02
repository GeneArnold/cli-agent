# Terminal CLI Libraries — reference

Notes from a research dive on Python libraries for fancy terminal output. Captured 2026-04-30. Most of the libraries listed here are **not yet wired into cli-agent** — keep this as a pick-list for future polish, demos, and tasteful eye candy.

---

## Currently used in cli-agent

| Library | Where it lives | What we use it for |
|---|---|---|
| **Rich** | everywhere in `app.py` and `commands.py` | console output, Panels, Tables, Markdown rendering of assistant replies, syntax highlighting for tool-call args, status spinners |
| **prompt_toolkit** | `app.py` REPL + `_prompt_keybindings` | the input prompt, slash autocomplete, custom Enter/Esc bindings, bottom toolbar |
| **pyfiglet** | `app.py::_print_banner` (launch) and `commands.py::_about` | ASCII title banners. `slant` font on launch, `small` font on /about |
| **python-dotenv** | `app.py::_load_dotenv_if_present` | auto-load `.env` on startup (transitive but pinned explicit) |

These are the four we depend on day-to-day. Everything below is stuff we *could* add for polish.

---

## Animation libraries — not yet integrated

### TerminalTextEffects (TTE)

`pip install terminaltexteffects`

A visual-effects engine for animating console output. Effects include:

- `fireworks` — text materializes as scattered chars that converge
- `burn` — text appears to ignite line by line
- `decrypt` — Hollywood-style decoding animation
- `rain`, `bouncyballs`, `bubbles`, `rowslide`, `scattered`, `slide`, `expand`, `errorcorrect`, `crumble`, `pour`, `print`

Can be invoked as a CLI: `python -m terminaltexteffects.effects.decrypt "Hello"`. Integrates with Rich strings — pass styled text in, get animated text out.

**Where it would fit in cli-agent:**
- `/about` decrypt animation on first invocation (cache a flag in state.json so repeat calls are static)
- A `--animate` startup flag that runs the launch banner through `fireworks` once
- A subtle effect on `/mcp` table render

**Why it's deferred:** every animation adds latency. Welcome on rare commands (/about), unwelcome on every launch. Pair with a flag.

### Rich-Pyfiglet / Textual-Pyfiglet

Sits on top of pyfiglet + Rich. Adds gradient coloring, fade-ins, and shimmer effects to ASCII banners. If we wanted the cli-agent banner to fade in on launch with a gradient, this is the package.

### Colorama

Basic ANSI color support. Mostly superseded by Rich for new code; useful when you need plain ANSI escape codes without Rich's overhead. Probably not worth adding to cli-agent.

---

## Image → terminal art

If we ever want an actual genie illustration rendered in the terminal instead of handcrafted ASCII art:

| Library | Strengths |
|---|---|
| **ASCII Magic** | image → ASCII; supports TrueColor and 256-color; can output to HTML; well-maintained |
| **Pywhatkit** | utility kit; includes a one-shot `image_to_ascii_art()` |
| **To-ASCII** | converts images, videos, **and webcam feeds** to ASCII; CLI tool |
| **Art** | text-to-ASCII (FIGlet wrapper) **and** image-to-ASCII in one library |
| **Image-to-ASCII** | simple converter; resizing options for aspect-ratio correction |
| **ASCII Colorizer** | high-performance with GPU acceleration via PyTorch / CUDA. Overkill for a chatbot but stunning for video/webcam art |
| **Pyxelate** | 8-bit pixel-art generator. Renderable in terminal with a limited palette |

### DIY — no extra deps

If you don't want an image-conversion dependency, hand-roll with Pillow:

1. Resize image to terminal width (usually 80 chars)
2. Convert to grayscale (PIL `'L'` mode) for brightness 0–255
3. Map brightness ranges to characters: `@%#*+=-:. ` (dark to light)
4. Multiply height by ~0.55 to compensate for terminal cells being taller than wide

~30 lines of Python with Pillow. Output is monochrome but works anywhere.

---

## Concrete ideas for cli-agent

| Idea | Effort | Library |
|---|---|---|
| `/about` decrypt animation on first call | low | TerminalTextEffects |
| Launch banner shimmer | low | Rich-Pyfiglet |
| Pre-rendered genie illustration in `/about` | medium (image + render once + paste output) | ASCII Magic |
| Animated tool-call panel "open" effect | medium | TTE `expand` or `pour` |
| `console.status("thinking…")` replaced with TTE effect | low | TTE |
| Webcam → ASCII as a goofy easter egg `/mirror` command | high | To-ASCII |

---

## Dependency cost

Rough install size and latency:

| Library | Install size | Notes |
|---|---|---|
| terminaltexteffects | small | pure Python, no compile |
| rich-pyfiglet | small | depends on rich + pyfiglet (already installed) |
| ascii-magic | small | pulls Pillow if not present |
| pywhatkit | medium | bundles many unrelated utilities; only worth it if using more than the ASCII function |
| to-ascii | small | OpenCV dep for video — heavy if not needed |
| art | small | pure Python |
| ascii-colorizer | large | PyTorch + CUDA; only if you really want GPU acceleration |

**If we add one library next, it should be `terminaltexteffects`.** Most flexibility, smallest cost. The `/about` command is a natural target (run a decrypt animation the first time it's invoked, then static after).

---

## Quick reference — key facts

- **Rich vs TTE**: Rich is for *structure* (tables, panels, markup), TTE is for *motion* (characters move). Both work on standard Xterm 256 / TrueColor terminals.
- **Rich supports markup**: `[bold red]Hello[/bold red] World`. TTE does not.
- **Animations don't compose**: don't try to animate Rich Panel borders by piping through TTE — the box-drawing characters look weird mid-animation. Animate the *contents*, not the frame.
- **Aspect ratio matters for image art**: terminal characters are taller than wide. Multiply image height by ~0.55 before converting, otherwise the result looks vertically squished.
- **TrueColor support**: most modern macOS terminals (Terminal.app, iTerm2, Ghostty, kitty) support 24-bit color. If the user is on a stripped-down SSH session, TTE and Rich both gracefully fall back to 256-color or 16-color modes.

---

## When to revisit

When the project graduates from "personal tool" to "demo-able to others," fold one or two TTE effects into `/about` and the launch banner. Until then, keep the harness fast and quiet — flair on every keystroke gets old.
