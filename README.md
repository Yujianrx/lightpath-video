English · [简体中文](README.zh-CN.md)

# Lightpath Video · 光迹科普

**Turn a question into an animated explanation that viewers can test for themselves.**

Start with a café receipt, a geometry puzzle or a table of results. Plan the story with **Claude, Gemini, DeepSeek, ChatGPT, Codex** or another assistant. Lightpath renders the storyboard locally with animation, subtitles and Mandarin or English narration. You can use both languages in one film.

[Download Lightpath](https://github.com/Yujianrx/lightpath-video/archive/refs/heads/main.zip) · [Start with your assistant](docs/quickstart.md) · [Listen in English](docs/showcase/lightning-en.mp3?raw=true) · [Listen in Mandarin](docs/showcase/lightning-zh.mp3?raw=true)

## Two ¥30 receipts. Why does one earn the café ¥4 more and the other bring in ¥10 less?

[![The cat café manager shows how the same half-price offer changes two orders. One gains ¥4 in contribution and one loses ¥10.](docs/showcase/cafe.webp)](docs/showcase/cafe.mp4?raw=true)

[Watch the 28.5 s short](docs/showcase/cafe.mp4?raw=true) · [Download the cost experiment](docs/showcase/cafe.html?raw=true) · [Storyboard](assets/cafe/episode.json) · [Character and gestures](docs/cafe.md)

In this example, a drink sells for ¥20 and costs ¥6 to make. The second drink is half price. The key question is **how many drinks the customer would have bought at full price**.

Someone who planned to buy one drink adds a second. The café takes in another ¥10 and spends ¥6, leaving ¥4 in extra contribution. Someone who planned to buy two drinks pays ¥10 less for the same order. It takes three genuine extra sales to cover that discount. Raise the cost per drink to ¥8 and it takes five.

## What belongs on screen depends on the subject

Lightpath started with food service. A manager wants to see the receipt. A customer wants to know what was in the basket before the offer. A cashier needs to see two transactions on either side of a discount threshold.

| Subject | What to show | What to check |
| --- | --- | --- |
| Food service | Follow one order, ingredient or kitchen step | Revenue, variable cost and preparation conditions |
| Mathematics | Hold one quantity fixed and move, divide or rearrange the rest | Try another value. Supply a proof for a general claim. |
| Natural science | Invite a prediction, then follow one object through a process | Distinguish observation from a model. State the scale and its limits. |
| History and culture | Place an object or a decision alongside sources on a timeline | Distinguish records, interpretations and reconstructions |
| Business and data | Compare the same group over the same period | Check denominators, baselines and counterexamples |
| General education | Carry a familiar object from question to outcome | Can the viewer apply the idea to a new situation? |

The [planning tool](docs/editorial.md) suggests a subject guide from the topic. You can override it and link claims to sources, assumptions or calculations. After a rewrite, Lightpath checks whether the lines linked to the evidence still exist. The author checks the sources and the scope of each claim.

## How much more land can the same rope enclose?

[![A light traces a rectangle changing from two by eight metres to five by five. The perimeter stays at 20 metres as the area grows from 16 to 25 square metres.](docs/showcase/perimeter.webp)](docs/showcase/perimeter.mp4?raw=true)

[Watch the geometry film](docs/showcase/perimeter.mp4?raw=true) · [Download the perimeter experiment](docs/showcase/perimeter.html?raw=true) · [Math and storyboard](assets/perimeter/episode.json)

Follow the light around the edge, then count the squares. A 20-metre rope encloses 9 more square metres when a 2 × 8 rectangle becomes a 5 × 5 square. Save the HTML file and open it in a browser. What happens if you lengthen one side by another metre?

Both experiments work offline. Add `--web` to export the film, chapters, line-by-line navigation and an experiment in one page. Moving the slider pauses the original narration and updates the drawing and figures.

## Motion and voice

- **Direct the viewer’s eye.** The cat manager reacts with ears, paws and tail, then points to the figure that matters. Five actions come in 220 ready-to-use frames. Rebuild the character from the [Blender source](art/creamcat/README.md) to change the performance.
- **Show the change.** The [Ember style](docs/ember.md) traces a path with light and pairs colour with signs to show gains and losses. Choose from [36 animated layouts](docs/layouts.md) with separate arrangements for portrait and landscape.
- **Give each speaker a voice.** Hear two narrators explain [lightning and thunder](docs/showcase/bilingual.mp4?raw=true) in Mandarin and English. Write spoken lines and captions separately, time a gesture to a stressed word or [retake one line](docs/takes.md).

## Plan for attention, sharing and understanding

[50 creative prompts in 10 groups](presets/editorial.json) cover opening hooks, emotional detail, practical value, unexpected angles, creator identity, visual rhythm, discussion, remixing, distribution and follow-up services. Pick the ones that suit your goal.

| Stage | What to try |
| --- | --- |
| First three seconds | Try an action, a line of dialogue, a contrast, a prediction or a boundary case. [Compare openings without sound](docs/shotplan.md), then [reorder recorded lines](docs/retention.md) in a separate cut. |
| A reason to finish or share | Show the first piece of evidence early. Leave viewers with a calculation they can repeat, a checklist worth saving or a question they can answer. |
| A different audience | Keep the evidence and numbers consistent as you plan a vertical short, a landscape walkthrough, a post or an interactive exercise. [Prepare a delivery](docs/publish.md). |
| The next episode | [Test cuts offline](docs/blindtest.md) to separate interest from understanding. [Log real observations](docs/creatorlog.md) of retention, completion, saves, shares and comprehension for comparable audiences and time windows. |

Reuse [series colours, characters and voices](docs/series.md) or save a preference like “hold the figures longer.” You choose what feedback to enter. Lightpath does not collect viewer data or predict reach.

## Use your preferred assistant

**With local file and terminal access**, open the project folder and ask the assistant to read [SKILL.md](SKILL.md) first. Try this prompt.

> Use the cat manager to explain a half-price second drink to a first-time café owner. Open on the two receipts. Make a vertical short with English narration and an offline experiment where I can change the cost per drink.

**With a chat window**, use the [storyboard prompt](docs/quickstart.md) and save the response as `episode.json` or paste it into the local editor. The storyboard is the handoff between tools. Local rendering requires no API key for the writing assistant. Returning a Windows editor revision to its [original Codex conversation](docs/windows.md) is a separate Codex integration.

[Install, preview and export](docs/quickstart.md) · [Voice setup](docs/voices.md) · [Review a film](docs/screencheck.md) · [Revise a project](docs/projects.md) · [Roadmap](docs/roadmap.md)
