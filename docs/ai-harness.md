## Agent Harness

| Agent Harness | Best Mode | AI Model                      | Can Be Used for Free                                | Description                                                                    |
| ------------- | --------- | ----------------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------ |
| Codex         | App       | GPT                           | Yes, with limits                                    | OpenAI's coding agent for repo-wide tasks, edits, and PRs.                     |
| Claude Code   | App       | Claude                        | No (requires paid plan/API; free tier is chat only) | Anthropic's agentic coding tool built for deep reasoning and multi-file edits. |
| Antigravity   | CLI       | Gemini                        | Yes, with limits                                    | Google's agentic coding CLI with built-in subagents, workflows, and skills.    |
| OpenCode      | CLI       | Frontier Models + Open-Weight | Yes, for free models                                | Open-source, provider-agnostic coding CLI with flexible model routing.         |
| Copilot       | IDE       | Frontier Models + Others      | Yes, with limits                                    | GitHub's IDE-native coding assistant with inline completions and agent chat.   |

## Inference Providers

Inference providers host or route requests to AI models so harnesses like OpenCode can call them over an API. Below is how **Ollama Cloud**, **OpenRouter**, and **Hugging Face Inference Providers** compare with **OpenCode's own offerings** (**OpenCode Zen** and **OpenCode Go**).

| Provider                             | Model Type                                                                               | Pricing                                                   | Free Tier / Credits                                                                | Model Catalog                                             | Best For                                                                                        |
| ------------------------------------ | ---------------------------------------------------------------------------------------- | --------------------------------------------------------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| **Ollama Cloud**                     | Managed open-weight cloud host (same tooling as local Ollama)                            | Monthly plans or pay-as-you-go                            | Small monthly starter credits (1 concurrent request); local Ollama stays 100% free | Curated open-weight models (`:cloud` tag)                 | Seamless hybrid local-to-cloud open-weight workflows.                                           |
| **OpenRouter**                       | Independent multi-model aggregator & router                                              | Pay-per-token (list price + ~5.5% credit fee)             | 25+ `$0` free models (rate-limited) + `openrouter/free` auto-router                | 500+ models across 80+ providers (frontier + open-weight) | Prototyping for free, maximum model variety, and automatic failover across harnesses.           |
| **Hugging Face Inference Providers** | Zero-markup broker to third-party serverless hosts (e.g., Together, Cloudflare, Bedrock) | Direct provider pricing (zero markup)                     | Monthly included platform credits (no permanently free models)                     | Broad open-weight catalog tied to the HF Hub              | Running open-weight models at raw provider cost with control over which host runs them.         |
| **OpenCode Zen**                     | Curated coding-focused gateway (OpenCode Console)                                        | Pay-per-token (at-cost + card/gateway fee)                | Rotating trial/free models                                                         | ~80 coding-vetted models (incl. frontier flagships)       | Pay-as-you-go frontier & vetted coding models natively in OpenCode with no silent down-routing. |
| **OpenCode Go**                      | Flat-rate coding subscription                                                            | Monthly subscription (e.g., $10–$40/mo) with rolling caps | Included in subscription (not free)                                                | ~30 curated open-weight & mid-tier coding models          | Predictable budgeting for heavy daily OpenCode usage.                                           |

### Quick Mental Model

- **Ollama Cloud** → Managed catalog of hosted open-weight models (`:cloud`) with monthly plans or pay-as-you-go. You do **not** upload custom-trained weights to Ollama Cloud—custom/fine-tuned models run **locally** via Ollama for free.
- **OpenRouter** → Single-API marketplace for frontier + open-weight models. Default is **pay-as-you-go** via OpenRouter credits (no separate provider keys required), with **optional BYOK** if you want to route through your own keys.
- **Hugging Face** → Community model-sharing Hub + zero-markup serverless cloud inference brokered to **3rd-party compute partners** (Together, Cloudflare, Bedrock, etc.) using your HF account/credits.
- **OpenCode Zen / Go** → Coding-first providers built for OpenCode: **Zen** is pay-as-you-go (billed via OpenCode) for ~80 coding-vetted models; **Go** is a flat monthly subscription with rolling caps for ~30 curated open-weight & mid-tier models. **BYOK** is a feature of the **OpenCode harness** itself (plugging in your own Anthropic, OpenAI, OpenRouter, Ollama Cloud, or HF key), not Zen or Go.

### How They Stand Relative to OpenCode

- **OpenCode is both a harness and a provider**: You can run OpenCode with its native **Zen** (pay-as-you-go) or **Go** (flat subscription) tiers, or plug in **Ollama Cloud**, **OpenRouter**, or **Hugging Face** as external providers.
- **OpenRouter vs. OpenCode Zen**: OpenRouter wins on sheer model breadth (500+ models), always-available free models, failover/auto-routing, and cross-harness compatibility. OpenCode Zen focuses on fewer, coding-vetted models with transparent direct routing.
- **Ollama Cloud vs. Hugging Face**: Both focus on open-weight models. Ollama Cloud is simplest if you already use local Ollama and want a drop-in `:cloud` fallback; Hugging Face is stronger for Hub integration, zero-markup pass-through pricing, and picking the underlying compute provider.
- **OpenCode Go vs. Pay-As-You-Go**: Go is usually cheaper for daily high-volume coding on mid-tier/open-weight models, while pay-as-you-go (Zen, OpenRouter, HF, Ollama Cloud) avoids rolling session caps and unlocks top frontier flagships.

## Notes for Students

- Use **GitHub Education** and **Google's discounted student tier** to access AI models and coding tools for free or at a reduced cost.
