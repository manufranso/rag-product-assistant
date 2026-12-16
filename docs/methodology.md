# Methodology: how I start an AI project

This document sums up the method I follow in any data or AI project, using this assistant as the example for each step. [Versión en español](metodologia.md).

**Problem → Data → Risks → Pilot → Measure → Scale**

---

## 1. Problem and goal

Before choosing any technology: what hurts, for whom, and how we will know it works (one metric).

- **In this project:** technicians lose time looking up dosages in the catalogue, and a generic chatbot can make up a dosage that damages a crop.
- **Measurable goal:** correct, cited dosages in every answer, and **zero made-up answers**.

## 2. Data

Where it comes from, whether it is reliable, who owns it, which permissions are needed and how it stays up to date.

- Public product sheets, downloaded respecting `robots.txt` and pausing between requests.
- Cleaning before indexing: the HTML included a form with ~190 countries that polluted search results.
- Idempotent loading (the URL is the key), so extraction can be re-run without duplicates.
- **Retrieval is validated separately from the model:** the right sheet must come first before blaming the model for an error.

## 3. Risks

Security, personal data, regulation and cost, discussed with IT from the start, not at the end.

- **EU AI Act:** limited risk (chatbot) → AI disclosure from the first message and a channel to report answers.
- **GDPR:** no personal data in the knowledge base; users are told not to type it; search index in an EU region.
- **Security:** least privilege (query-only key in the assistant), allow-list on Telegram, the assistant informs but never takes actions.
- **Cost:** cost per query measured from day one.
- Full detail in [`governance.md`](governance.md).

## 4. Small pilot

The minimum version that solves the case, with few users and no licence dependency.

- Free tools (n8n, free tiers of Gemini and Azure AI Search) and a modular design, so each piece can be swapped (for example, Gemini for Azure OpenAI) without rebuilding the rest.
- **Critical rules live in code, not only in the prompt:** product-name check before the model and an output guard after it (no dosage without a source).

## 5. Measure

Compare against the metric from step 1, with data rather than impressions.

- Questions with known answers: dosages, search by need, traps (missing data, non-existent products) and *prompt injection*.
- **Automated tests** of the output guard (`evals/test_guardrails.py`) that run the real workflow code. They found a real bug: dosages written in words ("3 and 4 litres per hectare") were not detected.
- Synthetic questions generated from the sheets and **validated before use** (`evals/validate_questions.py`): almost half of the "need" questions named the product and would have inflated the metric.
- Every failure leads to a specific fix and a new measurement. Every model change requires re-running the evaluation.

## 6. Scale or stop

If it meets the goal: training, adoption and maintenance. If not: fix it or drop it.

- **Operations:** email alerts with the cause and what to do, retries when the provider is down, and a log of every query.
- **Next steps:** automatic evaluation on every change, voice for field queries and, in a company, moving it to the corporate stack (Azure OpenAI, Teams, Entra ID identity) connected to internal documentation with permissions.

---

**Key idea:** don't ship anything you haven't measured, and don't leave to AI what code can guarantee.
