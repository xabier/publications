# Transforming agency: On the mode of existence of large language models

- **Authors:** Xabier E. Barandiaran, Lola S. Almendros
- **Year:** 2025
- **Type:** Journal Article
- **Published in:** Phenomenology and the Cognitive Sciences
- **DOI:** [10.1007/s11097-025-10094-3](https://doi.org/10.1007/s11097-025-10094-3)
- **Language:** English
- **Keywords:** Transformers, Large language models, Agency, Autonomy, Interlocutor automata, Human machine interaction
- **Topics (this site’s classification):** Autonomy, Agency, Normativity & function, Sensorimotor & habits, AI & LLMs
- **Licence of the publication:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Highlighted:** yes (one of the author’s featured publications)
- **Landing page:** https://publications.barandiaran.net/p/2025-transforming-agency-on-the-mode-of/
- **Open full text:** [PDF](https://publications.barandiaran.net/pdfs/2025-transforming-agency-on-the-mode-of.pdf) · [HTML](https://publications.barandiaran.net/html/2025-transforming-agency-on-the-mode-of.html) · [Markdown](https://publications.barandiaran.net/p/2025-transforming-agency-on-the-mode-of/fulltext.md)

## Abstract

This paper investigates the ontological characterization of Large Language Models (LLMs) like ChatGPT. Between inflationary and deflationary accounts, we pay special attention to their status as agents. This requires explaining in detail the architecture, processing, and training procedures that enable LLMs to display their capacities, and the extensions used to turn LLMs into agent-like systems. After a systematic analysis we conclude that a LLM fails to meet necessary and sufficient conditions for autonomous agency in the light of embodied theories of mind: the individuality condition (it is not the product of its own activity, it is not even directly affected by it), the normativity condition (it does not generate its own norms or goals), and, partially the interactional asymmetry condition (it is not the origin and sustained source of its interaction with the environment). If not agents, then… What are LLMs? We argue that ChatGPT should be characterized as an interlocutor or linguistic automaton, a library-that-talks, devoid of (autonomous) agency, but capable to engage performatively on non-purposeful yet purpose-structured and purpose-bounded tasks. When interacting with humans, a “ghostly” component of the human-machine interaction makes it possible to enact genuine conversational experiences with LLMs. Despite their lack of sensorimotor and biological embodiment, LLMs textual embodiment (the training corpus), digital extended interface embodiments, and resource-hungry computational embodiment, significantly transform existing forms of machine automatism and human agency. Beyond assisted and extended agency, the LLM-human coupling can produce midtended forms of agency, closer to the production of intentional agency than to the extended instrumentality of any previous technologies.

## Figures and tables

![Flow diagram of the GPT-3 architecture with the example input “Elephants don’t play”: (1) tokenization and encoding into numbers, (2) embedding and (3) positional encoding, added together, then 96 attention heads (4) and a feed-forward neural network (5), repeated through 96 blocks, then (6) output projection and sampling of the next token, “chess”, which (7) auto-regression adds back to the input. Matrices change colour from yellow to blue along the processing; parameter matrices are purple.](https://publications.barandiaran.net/html/2025-transforming-agency-on-the-mode-of-fig1.png)

Figure 1. Schematic of the GPT-3 processing architecture as a standardized reference for LLM functioning. Computation flows from the top of the diagram to the bottom: the input string (shown in yellow) is progressively transformed into intermediate matrices whose colour shifts from yellow to green to blue, culminating in the selection of a single blue output token. Parameter matrices (marked in purple) act on these intermediate matrices (they remain fixed during processing but are configured and updated during pre-training and training, see sect. 3.2). (1) The input string is tokenised and numerically encoded. (2) Tokens are embedded as 12288-dimensional vectors or "semantic space" defined for a 50257 token (word) vocabulary. (3) A positional encoding is added to each vector to preserve word order. The resulting matrix passes iteratively through 96 sequential transformer blocks, each involving the processing through (4) 96 parallel self-attention heads and (5) a high dimensional feed-forward neural network. (6) A projection back into vocabulary space followed by softmax normalisation yields a probability distribution over the 50257 possible tokens, from which the next token is sampled. (7) The sampled token is added to the original input (returning to step 1), and the procedure repeats auto-regressively until an end-of-sequence token is produced or the maximum length is reached. The text body provides a detailed explanation of each processing step. (p. 9)

Table 1. Conceptual divide between machine and human types of identities, properties, and types of behavior. The middle column captures a common vocabulary that permits both humans and machines to share an interactive conceptual space. Note that systems can combine machine-individual hybrids to become individuals and individuals are (also) systems and can perfectly be interpretable as performing automatically. (p. 26)

| LLM | either | Human |
|---|---|---|
| Machine | System | Individual |
| Operation | Performation/Task | Action |
| Automata | Performer | Agent |
| Automatic | Performant | Autonomous |
| End state | Goal Calculator Writer Painter Interlocutor | Purpose |

## Extended summary

Extended summary of the article’s argument and its own proposals. The quotations, verbatim from the open-access article, are its key definitions and claims, ready to copy and cite as Barandiaran & Almendros (2025). Pages refer to the article PDF.

### Between hype and dismissal

Large language models are usually described either in inflationary terms (sentient persons, genuine authors, human-brain equivalents) or in deflationary ones (stochastic parrots, blurry JPEGs of the web, autocomplete). The authors argue that both miss what matters. Deflationary views in particular assume that the risks of LLMs vanish once the hype is debunked, and so leave their real transformative power, harmful and beneficial, unexamined. Benchmarks no longer settle the question either: LLMs pass or saturate most tests of conversation, common sense and professional knowledge, while still failing in pockets of planning and compositional reasoning. What is needed is the right ontological category, what Simondon called the *mode of existence* of a technical system, and agency is the pivotal category to examine.

### How a transformer works

The article walks step by step through the GPT-3 architecture, taken as the reference case for the whole family: tokenization, embedding into a 12,288-dimensional space, positional encoding, 96 blocks of attention heads and feed-forward networks, projection back onto the vocabulary and sampling, and auto-regression, which feeds each output token back as input. Training is described in the same detail: pre-training by back-propagation on next-token prediction, fine-tuning, reinforcement learning from human feedback, and newer AI-supervised methods (process reward models, distillation, Constitutional AI). The point of the exercise is that “stochastic” or “statistical” are partial descriptions: LLMs build compressed, structured models of language.

> “As their name indicates, LLMs create models of language. That is, they do not simply store statistical relations or conditional probabilities but instead constitute compressed and structured engines that process and transform text input in non-linear, highly interrelated and complex forms.”
> — Barandiaran & Almendros 2025, pp. 7–8

The scale also defeats intuition. Done by hand, the arithmetic for one summary of an essay would take about 500 million years of human labour, so John Searle would have to live and die a few million times before producing the first symbol from his Chinese room. And the model is already anthropomorphized from the inside, by the human texts and human feedback that shape it.

### Towards “agents”

The bare architecture has nothing like agency: it is driven by the prompt, keeps no internal state, and retains no trace of what it processes except through its own fed-back outputs, like the amnesic protagonist of *Memento*. Engineers try to make up for this with five kinds of extension: extended memory, planning (chain or tree of thought), reflexive self-evaluation, tool use, and multi-agent set-ups. Results remain fragile: without humans in the loop errors accumulate, and LLMs still score far below humans on agentic benchmarks.

### Why LLMs are not autonomous agents

From a computationalist or informationalist standpoint, such as Floridi’s “agency without intelligence”, LLMs qualify easily as agents. The authors instead apply the enactive definition of agency (Barandiaran, Di Paolo & Rojas 2009), with its three necessary and sufficient conditions, and examine them one by one.

> “an agent system is an autonomous organization capable of adaptively regulating its coupling with the environment in order to sustain itself according to the rules set by its own conditions of viability”
> — Barandiaran & Almendros 2025, p. 22

*Individuality* fails: the LLM does not produce or sustain itself, and it is not even clear what the system is (the input matrix, the operator blocks, or the indifferent hardware). *Normativity* fails: its goals come from an externally defined loss function, and it never notices its own mistakes unless prompted. *Interactional asymmetry* fails only partly: the model is reactive, but auto-regression, especially in agent-like extensions, lets it rewrite part of the landscape it rolls down.

> “Instead of purposeful action (behavior that is imbued with purpose all along its unfolding) transformers are somehow partially purpose-structured as a result of the pre-training on the massive purpose-expressive texts, and purpose-bounded, that is, statistically falling within “humanly interpretable normative” bounds, as a result of fine-tuning and supervised learning procedures.”
> — Barandiaran & Almendros 2025, p. 24

### Interlocutor automata

The constructive proposal starts from a distinction between *operations* (externally defined, carried out by mechanisms), *actions* (defined by the agent that carries them out) and *tasks*, which can be described either way (Table 1). Transformers are automata rather than autonomous systems; more precisely, digital language automata, and, when coupled with human users, phantasmic ones.

> “it is possible to characterize ChatGPT as an interlocutor automaton in a double sense that mirrors the twofold meaning of the term “interlocutor”: (a) as a system capable of performatively interacting in effective conversations with humans (and with other machines traditionally designed to take human produced text as input, e.g., programming, database queries, etc.); and (b) as an intermediary between (practically all digitized textual) human knowledge and other humans or machines.”
> — Barandiaran & Almendros 2025, p. 26

ChatGPT is thus a *library-that-talks*, bringing digitized human knowledge “ready-to-chat” and, by the same token, ready-to-command. The conversation is experienced as real because the human partner completes the missing other: we have *excorporated* the phantom we otherwise imagine when we rehearse a conversation with someone absent.

### Transformer embodiments

LLMs lack a sensorimotor and a living body, but they have other, neglected forms of embodiment: the written *corpus* they are trained on, the “embodiments of care” of underpaid data curation and moderation work, and a resource-hungry computational infrastructure. They are better seen as a proxy of collective human intelligence than as a self-bootstrapped mind.

> “No LLM is an island. And their performative power, and derived agentive capacities (if any), inherently rest on human and planetary scale life.”
> — Barandiaran & Almendros 2025, p. 29

This embodiment brings a new power asymmetry. In the PC era a teenage hacker and a corporation had comparable computing capacities; training and deploying LLMs is now concentrated in very few hands, and language automata remove humans, with their capacity for disobedience, from the sources of power.

### Assisted, extended and midtended agency

LLMs extend human agency as assistants, much as teams and subordinates do, opening new master–slave dialectics in which we command machines and may also be commanded by them. But they also offer something new. In writing with an LLM-powered autocomplete, the text found on the screen can feel like one’s own without having been written by oneself; the environment starts delivering the very predictions the writer was about to make.

> “There is a form of extended agency that LLMs already offer that becomes more intentionally intimate than any previous known form. In fact, this extensional character is closer to the intentional character of the mind that deserves a proper name: midtentional.”
> — Barandiaran & Almendros 2025, p. 31

### Conclusions

Humans are autonomous agents, enmeshed in nested attention–intention loops that care for their own precarious identity; LLMs are not, but they perform unprecedented tasks and will keep transforming how we act. The authors warn against both the “stochastic parrot” metaphor (parrots are living agents, and LLMs do far more than recombine tokens statistically) and the “agency without intelligence” formula, which reverses the right order.

> “They are better understood as (collective) intelligence without agency.”
> — Barandiaran & Almendros 2025, p. 35

The “deep digitality” of LLMs may yet reveal new forms of agency, but depth alone does not bring matter or code to life. Since their mode of existence depends on human and planetary life, transparency and openness about how they work become a collective political concern.

## Talks and video

- [Transformar la Humanidad: El modo de existencia de la IA generativa en la sociedad](https://www.youtube.com/watch?v=PczZ4_L-cQ0) — 2024-12-16 · ES
- [Transforming Agency: LLMs in a human world](https://youtu.be/i_0fmzIBsyU?si=q6uvjEXogKcXhnTT&t=169) — 2025-11-16
- [Transforming agency through generative midtended cognition. Digital thinging with thinging things](https://sussex.cloud.panopto.eu/Panopto/Pages/Viewer.aspx?id=f6d678b6-14d1-47e0-a708-b42c0122f316) — 2026-04-14 · University of Sussex

## Cite

Barandiaran, X. E., & Almendros, L. S. (2025). Transforming agency: On the mode of existence of large language models. *Phenomenology and the Cognitive Sciences*. https://doi.org/10.1007/s11097-025-10094-3

```bibtex
@article{barandiaran2025transforming,
  author = {Barandiaran, Xabier E. and Almendros, Lola S.},
  title = {Transforming agency: On the mode of existence of large language models},
  year = {2025},
  journal = {Phenomenology and the Cognitive Sciences},
  issn = {1572-8676},
  doi = {10.1007/s11097-025-10094-3},
  url = {https://doi.org/10.1007/s11097-025-10094-3},
  langid = {english},
  abstract = {This paper investigates the ontological characterization of Large Language Models (LLMs) like ChatGPT. Between inflationary and deflationary accounts, we pay special attention to their status as agents. This requires explaining in detail the architecture, processing, and training procedures that enable LLMs to display their capacities, and the extensions used to turn LLMs into agent-like systems. After a systematic analysis we conclude that a LLM fails to meet necessary and sufficient conditions for autonomous agency in the light of embodied theories of mind: the individuality condition (it is not the product of its own activity, it is not even directly affected by it), the normativity condition (it does not generate its own norms or goals), and, partially the interactional asymmetry condition (it is not the origin and sustained source of its interaction with the environment). If not agents, then… What are LLMs? We argue that ChatGPT should be characterized as an interlocutor or linguistic automaton, a library-that-talks, devoid of (autonomous) agency, but capable to engage performatively on non-purposeful yet purpose-structured and purpose-bounded tasks. When interacting with humans, a “ghostly” component of the human-machine interaction makes it possible to enact genuine conversational experiences with LLMs. Despite their lack of sensorimotor and biological embodiment, LLMs textual embodiment (the training corpus), digital extended interface embodiments, and resource-hungry computational embodiment, significantly transform existing forms of machine automatism and human agency. Beyond assisted and extended agency, the LLM-human coupling can produce midtended forms of agency, closer to the production of intentional agency than to the extended instrumentality of any previous technologies.},
  keywords = {Transformers, Large language models, Agency, Autonomy, Interlocutor automata, Human machine interaction}
}
```

BibTeX file: https://publications.barandiaran.net/citations/2025-transforming-agency-on-the-mode-of.bib · RIS: https://publications.barandiaran.net/citations/2025-transforming-agency-on-the-mode-of.ris

