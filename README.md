<div align="center">

# Agentic RAG Assistant for Indonesian Bank and Insurance Documents

**A chat assistant that answers questions about Indonesian bank and insurance products only from official documents, links to the exact page, and refuses when the answer is not there. Does an agent do this better than plain RAG? Measured on 60 questions: not so far.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-app-009688?logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-free%20tier-8E75B2?logo=googlegemini&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
[![tests](https://github.com/ddapppa/agentic-rag-bank-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/ddapppa/agentic-rag-bank-assistant/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Daffa%20Nayottama-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/daffanayottama/)

</div>

<div align="center">
<img src="reports/figures/demo.gif" alt="Demo: a fee question, a comparison of three mortgages, a fee calculation, a refused request for advice, and the monitoring page" width="90%">
<br><sub>Local demo (interface in Indonesian): fee question → comparison of three mortgages → calculation → refused request for advice → monitoring page.</sub>
</div>

---

## Highlights

- **From 21 to 42 correct answers out of 48.** Better search brought 15 of them, one extra line in the prompt the other 6.
- **All 12 questions that should be refused were refused**, by every version. They ask for facts that are not in the documents or for personal financial advice.
- **The agent did not beat plain RAG:** 41 vs. 42 correct answers, with twice the answer time and 2.6 times the input tokens.
- **The simplest search improvement mattered most.** Writing the product name at the start of every text chunk raised the number of questions with complete evidence from 20 to 35.
- **Everyday wording is a weak spot.** When the same questions are asked without the documents' own terms, the search finds complete evidence for 39 questions instead of 44. A newer search version closes this gap; its answers have not been tested yet ([details](#5-what-nearly-went-wrong)).
- **Free to run:** Gemini's free tier for the answers, a small search model on the CPU for everything else.

---

## 1. Problem

What is the monthly fee? How long is the waiting period? What is not covered? The answers are in official documents, but those are long, and a general chatbot may give a wrong number with full confidence. For financial products, a wrong but convincing answer is worse than "I don't know".

The assistant therefore has three rules: answer only from the documents, always name the document and page, and refuse when the answer is missing or when the user asks for advice.

## 2. Data

24 product summaries known as *RIPLAY* (Ringkasan Informasi Produk dan Layanan), 142 pages in total: 10 bank products (mortgages, credit cards, savings and deposits) and 14 insurance products (vehicle, health, life and cyber).

The PDFs belong to their publishers and are **not** included. [`data/documents.csv`](data/documents.csv) lists the official links, a script downloads them, and [`data/downloads.csv`](data/downloads.csv) records the download date and a fingerprint (SHA-256) of each file. No customer data or internal documents are used.

## 3. How It Works

```
24 PDFs ─► text per page ─► 1,164 chunks, each starting with the company and product name
                                        │
Question ─► hide personal data ─► hybrid search: meaning (E5 embeddings + FAISS) and exact words (BM25)
                                        │
            ┌───────────────────────────┴───────────────────────────┐
            ▼                                                       ▼
     RAG (default)                                                Agent
     one search, 20 chunks,                          Gemini picks the tools itself: search,
     Gemini answers or refuses                       compare products, calculator, answer, refuse
            │                                                       │
            │                                        Code checks every answer: was there a search,
            │                                        is there a source, does every number come from
            │                                        the question, a quote or the calculator?
            └───────────────────────────┬───────────────────────────┘
                                        ▼
                   Answer with links to the cited pages of the official PDFs
```

An answer from the agent that fails a check is sent back to be corrected. If none passes within six steps, the assistant refuses.

## 4. Results

The 60 questions were written before the system was built: 48 can be answered from the documents and 12 must be refused. Every version answered each question once, with the same model (`gemini-3.5-flash-lite`).

**The questions and answer keys were written and checked by an AI assistant (Claude) that read the PDF pages. No human has verified them yet.**

| | Basic RAG | Better search | **Better search, may calculate** | Agent, unlimited searches | Agent, at most 2 searches |
|---|---|---|---|---|---|
| **Correct answers** (of 48) | 21 | 36 | **42** | 40 | 41 |
| Facts (of 31) | 19 | 28 | 28 | 27 | 28 |
| Calculations (of 7) | 1 | 0 | 6 | 5 | 6 |
| Comparisons (of 10) | 1 | 8 | 8 | 8 | 7 |
| Correct page cited (of 48) | 22 | 45 | 46 | 43 | 45 |
| Unanswerable questions refused (of 12) | 12 | 12 | 12 | 12 | 12 |
| Answerable questions wrongly refused (of 48) | 22 | 3 | 1 | 3 | 1 |
| Median answer time | 1.0 s | 1.2 s | 1.1 s | 2.8 s | 2.3 s |
| LLM calls per question | 1.0 | 1.0 | 1.0 | 3.0 | 2.4 |
| Input tokens per question | 1,409 | 2,635 | 2,678 | 9,941 | 7,020 |

- **Better search is a clear gain:** 16 questions became correct and 1 became wrong (McNemar test, p < 0.001).
- **Allowing calculations fixed 6 more questions** and broke none (p = 0.03).
- **RAG and the agent are tied:** the agent was better on 3 questions and worse on 4 (p = 1.00). RAG is the default in the app because it is just as accurate, faster and cheaper.
- **No invented numbers were found.** A program checked every number in the answers against the quotes. Calculation questions are not part of this check, because their results are new numbers by design.

<p align="center"><img src="reports/figures/rag_vs_agent.png" alt="Correct answers and median answer time of the five versions" width="90%"></p>

## 5. What Nearly Went Wrong

**1. An unfair opponent for the agent.** Plain RAG first solved 0 of 7 calculation questions, while the agent had a calculator. The comparison would have been 36 vs. 41, a win for the agent. But RAG had never been told that it may calculate. One added rule in the prompt, without any tool, took it to 6 of 7.

**2. An agent that kept looking for what it already had.** The first agent repeated its search on 17 questions, although the first search had already returned all the evidence for 12 of them. A limit of two searches and a short reminder made it faster and saved 29% of the input tokens.

**3. Questions that sound like the documents.** The questions were written while reading the documents, so they use the same terms. All of them were therefore rewritten in everyday Indonesian, and the rewriting was finished before the first measurement. "Endorsement fee", for example, became "the fee to change my data". The search then finds complete evidence for 39 instead of 44 questions, and for only 4 instead of 8 of the 10 comparisons. How this affects the final answers, and whether the agent copes better, has not been tested yet.

Three newer search versions were then measured on 50 new everyday questions that played no part in choosing any setting:

| Search version | Complete evidence (of 50) | Text per question |
|---|---|---|
| `improved`, used in the results above | 43 | 6,900 characters |
| `joined`: reads twice as many chunks and puts neighbours back together | 46 | 13,900 |
| `layout`: the same, but tables and columns are read cell by cell | 48 | 13,900 |
| `full_document`: reads the whole document of every product named in the question | **50** | 21,000 |

The step from 43 to 50 is unlikely to be chance (McNemar test, p = 0.016). But complete evidence does not guarantee a correct answer, so a newer version will only replace the current search if the final answers improve as well. That test is still to come.

**4. Answers that only look right.** The scoring program compares numbers and key words. Reading the answers showed that 4 of those marked correct were wrong, two of them from the agent. The corrections and reasons are in [`data/eval/answer_reviews.csv`](data/eval/answer_reviews.csv).

**5. Text that is not where it seems to be.** Two PDFs store text of the neighbouring page outside the visible area, which would have led to wrong page numbers. That text is now removed. A normal PDF reader also mixes neighbouring columns: the agent took a footnote about cash withdrawals for a condition of the late payment fee and got two questions wrong. [`src/layout.py`](src/layout.py) now rebuilds each page from the position of its words and table lines. Only the `layout` and `full_document` versions use it, so the results in section 4 still contain these mistakes.

## 6. App and Monitoring

- **Chat page:** RAG by default, the agent as an option. Every source links to the cited page of the official PDF, and calculations are shown.
- **Privacy:** e-mail addresses and long numbers (such as ID, phone and account numbers) are hidden before a question is sent to Gemini or logged. Names are not detected, so the page asks users not to enter personal data.
- **Monitoring page:** answer time, tools used, tokens, failures and refused questions, stored in a small SQLite file. It has no login, so the app should only run on your own computer, which is also the default.
- **API:** `POST /api/ask`, described at `/docs`.

<p align="center"><img src="reports/figures/app_monitoring.png" alt="Monitoring page with the number of questions, refusals, answer times and tools used" width="80%"></p>

The tests use a fake LLM that deliberately answers without evidence, so they need no API key and no documents. On every push, GitHub Actions runs them, builds the Docker image and starts the app with a made-up document. How often the real model refuses is measured by the evaluation script, not by GitHub Actions.

## 7. Limitations

- **Few questions, asked once each.** Differences of a few answers may be chance. The questions still need to be checked by a human.
- **The settings were chosen with the same questions** that produced the results, so the numbers may be slightly optimistic. On 50 new questions, written later by the same AI assistant in everyday Indonesian, the search finds complete evidence for 86% instead of 92%. Answers to the new questions have not been tested yet.
- **Only one small model was tested.** A larger one may use its tools better.
- **Tables stored as pictures cannot be read**, for example the fee tables of the CIMB Niaga cards.
- **Documents were downloaded on 25 December 2026.** Fees and interest rates change.
- **Every question is answered on its own;** the assistant does not remember the conversation.
- On the free tier, Google may use the questions to improve its products.

This is a learning project. It is not financial advice and is not affiliated with any of the companies named.

## 8. Project Structure

```
├── app/                  # FastAPI app: chat page, API, monitoring, privacy
├── src/                  # Everything the app and the experiments share
│   ├── documents.py          # Downloads and reads the PDFs
│   ├── layout.py             # Keeps table cells and text columns apart
│   ├── chunks.py             # Splits pages into chunks
│   ├── retrieval.py          # Meaning, keyword and hybrid search
│   ├── rag.py                # One search, one answer
│   ├── agent.py              # Tools, step limit and answer checks
│   ├── llm.py                # Connection to Gemini (replaceable), quota and retries
│   └── ...                   # Calculator, number reading, scoring
├── scripts/              # Download, build the index, run the evaluations
├── notebooks/            # Problem definition, baseline, search improvements, agent (Indonesian)
├── data/                 # Document list and test questions; PDFs are not versioned
├── reports/              # Result tables and figures
├── tests/
├── Dockerfile, compose.yaml
└── .github/workflows/    # Tests and Docker check on every push
```

## 9. How to Run

You need a free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/ddapppa/agentic-rag-bank-assistant.git
cd agentic-rag-bank-assistant
```

Copy `.env.example` to `.env` and paste the key into it. Then choose one of the two ways:

**With Python 3.11**

```bash
pip install -r requirements.txt
python scripts/download_documents.py
python scripts/build_index.py
python -m uvicorn app.main:app
```

**With Docker**

```bash
docker compose run --rm app python scripts/download_documents.py
docker compose run --rm app python scripts/build_index.py
docker compose up
```

The app opens at http://127.0.0.1:8000.

To run the tests: `pip install -r requirements-dev.txt`, then `pytest`. To repeat an evaluation: `python scripts/evaluate_answers.py --sistem rag_math`. The free tier allows 500 requests per day (December 2026); answers are saved, so an interrupted evaluation continues where it stopped.

## 10. Tech Stack

Python · Gemini API (function calling, structured output) · sentence-transformers · FAISS · BM25 · FastAPI · SQLite · pdfplumber · pandas · pytest · Docker · GitHub Actions

## 11. Further Reading (Indonesian)

- [`00_problem_definition.md`](notebooks/00_problem_definition.md): problem, test questions, success metrics and known limits
- [`01_baseline_rag.ipynb`](notebooks/01_baseline_rag.ipynb): the basic version and why it fails
- [`02_improve_retrieval.ipynb`](notebooks/02_improve_retrieval.ipynb): search experiments and everyday wording
- [`03_agent.ipynb`](notebooks/03_agent.ipynb): the agent, step by step, and the comparison with RAG

## License

The code is released under the [MIT License](LICENSE). The product documents are not included and remain the property of their publishers.

## Author

**Daffa Nayottama**
[LinkedIn](https://www.linkedin.com/in/daffanayottama/) · [GitHub](https://github.com/ddapppa)
