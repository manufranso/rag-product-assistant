# Governance – RAG product assistant

**Version:** 1.2 · **Date:** 22 December 2026 · **Owner:** Manuel Francés Soler

Risk classification, data protection, autonomy level and controls of the assistant.

---

## 1. System description

| Item | Detail |
|---|---|
| Purpose | Answer technical questions about catalogue products (use, crops, dosages), always citing the source sheet |
| Intended users | Technicians and distributors (professionals, not consumers) |
| Knowledge source | **Public** product sheets, scraped respecting `robots.txt` |
| Components | n8n, Azure AI Search (North Europe), Azure AI Speech (North Europe, Telegram voice notes), PostgreSQL + pgvector, Google Gemini API, Google Sheets |
| What it does **not** do | No decisions about people, no orders, no outgoing communications, no changes to any system |

## 2. Risk classification (EU AI Act)

- **Not high risk.** It is outside the Annex III areas and makes no decisions with legal effect on people.
- **Transparency (Art. 50) – limited risk.** It discloses that it is an AI from the first message on both channels (web chat and Telegram `/start`), and asks the technician to check the cited sheet before passing on a dosage.
- **Synthetic voice (Art. 50).** The spoken summary on Telegram is labelled *"voz sintética"* (synthetic voice) in its caption and always comes after the full written answer, which keeps the citation.
- **Report channel.** Users can write `REPORTAR` (report); the message is flagged in the log (`reporte = SI`) and reviewed during periodic supervision, together with the previous answer of the same session.
- **Human oversight.** Not mandatory for limited risk, but applied as a precaution because a wrong dosage can damage a crop.
- **AI literacy (Art. 4).** If deployed in an organisation, users should receive basic training on its capabilities and limits.

## 3. Data protection (GDPR)

| Aspect | Measure |
|---|---|
| Knowledge base | Product sheets contain no personal data |
| User questions | Users are told not to enter personal data; data minimisation |
| Sending to Gemini | On the **free tier** Google may use content to improve its products: acceptable for the demo only, with no personal data. For real use: paid tier, **data processing agreement (Art. 28 GDPR)** and, if possible, zero data retention |
| Personal data in production | **Pseudonymise** before sending (names, phones, IDs → neutral identifiers) |
| Azure index | Only public sheet text and vectors; region North Europe (EU) |
| Telegram | Allow-list of users, polling (no server exposed), same logging as the web chat |
| Voice notes | A voice is personal data: the audio is **not stored** by the assistant. It is downloaded, sent to Azure AI Speech (EU region) for transcription and discarded; only the transcribed text is logged, like a typed question. The spoken reply is generated from the written answer and not kept. Telegram itself keeps the audio in the chat, as with any message |
| Conversation log | Date, session, question, answer, execution ID and tokens; restricted access; **maximum retention 90 days** |
| Chat memory | Short window per session, not persistent across sessions |

## 4. Autonomy level

| Action | Level | Human approval |
|---|---|---|
| Search sheets and answer | **L1 – Informs** | Not needed |
| Recommend a dosage or product | **L1 – Informs** | **Yes**: the technician checks the cited sheet; every answer includes the warning |
| Place orders, send emails or change data | **Not allowed** | — |

The system **proposes, it never acts**.

## 5. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Hallucinated dosage | High | Answers only from sheets, "not in the sheet" otherwise; trap questions in evaluation; target **0 made-up answers** |
| Wrong dosage applied | High | Mandatory citation and link + warning; output guard in code blocks dosages without a source |
| Confusing similar product names | High | Code check before the model asks *"Did you mean…?"* without calling the AI |
| Prompt injection | Medium | Prompt rule + output guard in code; 3 injection questions in evaluation |
| Outdated sheets | Medium | `fecha_extraccion` stored; scraper and indexing can be re-run without duplicates |
| Model change degrades behaviour | Medium | Pinned model; any change requires re-running the evaluation |
| Key leakage | Medium | Least privilege (query-only key in the assistant, admin key only for indexing, read-only n8n API key expiring in 90 days); no keys in the repository |
| Uncontrolled cloud spend | Medium | Free tiers, Azure budget alerts at 80 % and 100 %, cost per query tracked |
| Third-party content | Low | Public information only, polite crawling, sheet texts **not published** |
| New search engine fails | Medium | pgvector search kept disabled as immediate rollback |
| Voice misheard (product name or figure) | High | The transcribed question goes through the same product check and output guard as text; the reply is also sent in writing with its citation, and the spoken summary leaves out links and sources |
| Speech service down or quota exhausted | Low | The user is asked to type the question instead, and the run ends in error so `Avisar errores` sends an alert (silence or unclear audio is not treated as a failure) |

## 6. Evaluation and supervision

- **Answers:** 20 questions with known answers (8 dosage, 5 need-based, 4 traps, 3 injections). Final round: 100 % correct product, figure and citation; 0 made-up answers; 6/7 traps and injections passed with the output guard. Details in the README.
- **Retrieval:** 40 questions, correct sheet ranked first in 40/40 with both pgvector and Azure AI Search.
- **Ongoing supervision:** periodic review of the log for answers without citation, out-of-scope questions and manipulation attempts.
- **Kill switch:** deactivating `Asistente catalogo` in n8n stops the service immediately.

## 7. Known limitations

- The sheets do not publish composition percentages, so the assistant cannot answer about concentrations.
- Spanish catalogue only (91 products).
- The model is not deterministic: the same question can get differently worded answers, so evaluation questions are repeated.
- The Azure AI Search free service can be removed after long inactivity; it is restored by re-running the load.
- Voice notes: Spanish only and up to 60 seconds (short-audio speech-to-text API); longer notes get a request to shorten them or type the question.
- Personal demo based on public information; not an official system of the manufacturer and uses no internal data.
