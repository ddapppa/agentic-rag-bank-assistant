<div align="center">

# Agentic RAG Assistant for Indonesian Bank and Insurance Documents

**A chat assistant that answers questions about Indonesian bank and insurance products only from official documents, links to the source page, and refuses when the answer is not there. In the final test it answered 48 of 50 new questions correctly. Does an agent do this better than plain RAG? With the same search, only when comparing products.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-app-009688?logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-free%20tier-8E75B2?logo=googlegemini&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
[![tests](https://github.com/ddapppa/agentic-rag-bank-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/ddapppa/agentic-rag-bank-assistant/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Daffa%20Nayottama-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/daffanayottama/)

</div>

<div align="center">
<img src="reports/figures/demo.gif" alt="Demo: a fee question, a comparison of two savings accounts, a fee calculation, a refused request for advice, and the monitoring page" width="90%">
<br><sub>Local demo in Indonesian, with the real answer times: late payment fee → which savings account is cheaper to close → loan fee calculated by the agent → refused request for advice → monitoring page.</sub>
</div>

---

## Highlights

- **48 of 50 new questions answered correctly (96%).** The target of 92% was set before the test. All 10 questions that the documents cannot answer were refused.
- **Same small model, better reading.** On the first 48 questions, correct answers went from 21 to 48 with the same LLM. What changed is what it reads, plus one line in the prompt that lets it calculate.
- **The agent helped only when comparing products.** With the same search and everyday wording, it got 19 vs. 10 of 22 comparisons right. Overall it was not clearly better than plain RAG (46 vs. 43 of 50 new questions) and took three times as long. Reading whole documents, without an agent, got 20 comparisons right.
- **The simplest search improvement mattered most.** Writing the product name at the start of every text chunk raised the number of questions with complete evidence from 20 to 35.
- **Everyday wording hardly matters any more.** When the same questions are asked without the documents' own terms, the current version still answers 47 of 48 correctly. The previous one fell from 42 to 36 ([details](#5-what-nearly-went-wrong)).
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
24 PDFs ─► text per page ─► chunks, each starting with the company and product name ─► search index:
                                                meaning (E5 embeddings + FAISS) and exact words (BM25)

Question ─► hide personal data
                        │
            ┌───────────┴───────────────────────────────────────────┐
            ▼                                                       ▼
     RAG (default)                                                Agent
     Is a product or company named?                  Gemini picks the tools itself: search,
     Yes: read its whole documents.                  compare products, calculator, answer, refuse
     No: search and read 40 chunks.                                 │
     Gemini answers or refuses                       Code checks every answer: was there a search,
            │                                        is there a source, does every number come from
            │                                        the question, a quote or the calculator?
            └───────────────────────────┬───────────────────────────┘
                                        ▼
                   Answer with links to the cited pages of the official PDFs
```

An answer from the agent that fails a check is sent back to be corrected. If none passes within six steps, the assistant refuses.

## 4. Results

### Final test: 60 new questions

50 of these questions can be answered from the documents and 10 must be refused. They are in everyday Indonesian and were written after the first versions had been tested. The version, the target (46 of 50) and the order of the tests were fixed before the model answered any of them; only the search had been measured on them earlier (section 5). Both versions answered each question once, with the same model (`gemini-3.5-flash-lite`).

**The questions and answer keys were written and checked by an AI assistant (Claude) that read the PDF pages. It also read all answers and corrected the scores. No human has verified this work yet.**

| | Previous version | **Whole documents, now in the app** |
|---|---|---|
| **Correct answers** (of 50) | 43 (86%) | **48 (96%)** |
| Facts (of 38) | 35 | 38 |
| Comparisons (of 12) | 8 | 10 |
| Unanswerable questions refused (of 10) | 10 | 10 |
| Answerable questions wrongly refused (of 50) | 4 | 1 |
| Correct page cited (of 50) | 40 | 43 |
| Median answer time | 1.1 s | 1.0 s |
| Input tokens per question | 2,653 | 6,144 |

- **The target was reached, but 50 questions are few.** With other questions of the same kind, the score would most likely be between 87% and 99% (95% confidence interval).
- **These questions alone do not prove the gain over the previous version:** 6 became correct and 1 became wrong (McNemar test, p = 0.125). The first set of questions points the same way: from 42 to 48 of 48 (p = 0.03), and from 36 to 47 in everyday wording (p = 0.003).
- **Both mistakes are in comparisons.** One answer gives the fee for a lost passbook as the fee for a lost card, because the table has no lines between its rows. The other takes a comparison of two amounts for a request for advice and refuses. Both were left as they are: a system that is changed after seeing the test can no longer be judged by it.
- **The cited page is not always exact.** 49 of the 50 answers name every page that is needed, but 6 of them also name an extra page that was not needed. On one of the first questions, the longest term of three mortgages, the numbers are right but the link for J Trust Bank leads to page 1 instead of page 2.

<p align="center"><img src="reports/figures/final_test.png" alt="Correct answers of the previous and the current version on three groups of questions" width="85%"></p>

### Step by step: the first 60 questions

These questions were written before the system was built: 48 can be answered and 12 must be refused. They were also used to find and fix mistakes, so the scores of the later versions are too optimistic.

| | Basic RAG | Better search | Better search, may calculate | Agent, unlimited searches | Agent, at most 2 searches | **Whole documents** |
|---|---|---|---|---|---|---|
| **Correct answers** (of 48) | 21 | 36 | 42 | 40 | 41 | **48** |
| Facts (of 31) | 19 | 28 | 28 | 27 | 28 | 31 |
| Calculations (of 7) | 1 | 0 | 6 | 5 | 6 | 7 |
| Comparisons (of 10) | 1 | 8 | 8 | 8 | 7 | 10 |
| Correct page cited (of 48) | 22 | 45 | 46 | 43 | 45 | 46 |
| Unanswerable questions refused (of 12) | 12 | 12 | 12 | 12 | 12 | 12 |
| Answerable questions wrongly refused (of 48) | 22 | 3 | 1 | 3 | 1 | 0 |
| Median answer time | 1.0 s | 1.2 s | 1.1 s | 2.8 s | 2.3 s | 1.2 s |
| LLM calls per question | 1.0 | 1.0 | 1.0 | 3.0 | 2.4 | 1.0 |
| Input tokens per question | 1,409 | 2,635 | 2,678 | 9,941 | 7,020 | 6,166 |

"Better search, may calculate" is the previous version in the final test.

- **Better search is a clear gain:** 16 questions became correct and 1 became wrong (McNemar test, p < 0.001).
- **Allowing calculations fixed 6 more questions** and broke none (p = 0.03).
- **With the same search, RAG and the agent are tied on these questions:** the agent was better on 3 questions and worse on 4 (p = 1.00). RAG is the default in the app because it was just as accurate, faster and cheaper. The agent still uses the older search, so its score cannot be compared with the last column.
- **No invented numbers were found.** A program checked every number in the answers against the quotes. Calculation questions are not part of this check, because their results are new numbers by design.

<p align="center"><img src="reports/figures/rag_vs_agent.png" alt="Correct answers and median answer time of the first five versions" width="90%"></p>

### Plain RAG or an agent?

The agent and the previous version use the same search, so they can be compared directly. Both also answered questions in everyday Indonesian: the first 60, reworded ([why](#5-what-nearly-went-wrong)), and the 60 of the final test. The agent answered the last group a day after the final test, and the rules for judging it were written down first.

| | Previous version (plain RAG) | Agent, same search | **Whole documents, now in the app** |
|---|---|---|---|
| **First questions, reworded:** correct (of 48) | 36 | 39 | **47** |
| Comparisons among them (of 10) | 2 | 8 | 10 |
| **New questions:** correct (of 50) | 43 | 46 | **48** |
| Comparisons among them (of 12) | 8 | 11 | 10 |
| Unanswerable questions refused (of 22) | 22 | 22 | 22 |
| Median answer time | 1.0 s | 3.1 s | 0.9 s |
| LLM calls per question | 1.0 | 2.3 | 1.0 |
| Input tokens per question | 2,656 | 6,720 | 6,214 |

- **Overall, the agent's lead may still be chance:** on the new questions, 4 answers became correct and 1 became wrong (McNemar test, p = 0.375).
- **The agent is better at comparing products in everyday wording:** 9 comparisons became correct and none became wrong. This was first noticed in the reworded questions and held on the new ones (11 vs. 8 of 12), although 12 questions are too few to prove it on their own (p = 0.25). In 7 of the 9, plain RAG had missed part of the evidence: it searches once for all products, while the agent searches the documents of each product separately.
- **Whole documents do the same without an agent.** The app recognizes the product names in the question and reads the documents of each product. That got 20 of the 22 comparisons right, against 19 for the agent, in a third of the time. An agent that also reads whole documents has not been tested.

## 5. What Nearly Went Wrong

**1. An unfair opponent for the agent.** Plain RAG first solved 0 of 7 calculation questions, while the agent had a calculator. The comparison would have been 36 vs. 41, a win for the agent. But RAG had never been told that it may calculate. One added rule in the prompt, without any tool, took it to 6 of 7.

**2. An agent that kept looking for what it already had.** The first agent repeated its search on 17 questions, although the first search had already returned all the evidence for 12 of them. A limit of two searches and a short reminder made it faster and saved 29% of the input tokens.

**3. Questions that sound like the documents.** The first questions were written while reading the documents, so they use the same terms. All of them were therefore rewritten in everyday Indonesian, and the rewriting was finished before the first measurement. "Endorsement fee", for example, became "the fee to change my data". The previous version then answered only 36 instead of 42 questions correctly, and only 2 instead of 8 of the 10 comparisons. The agent, which writes its own search text, only went from 41 to 39.

Three newer search versions were built to close this gap and measured on the 50 new questions, which played no part in designing them:

| Search version | Complete evidence (of 50) | Text per question |
|---|---|---|
| `improved`: 20 chunks, used by the previous version and the agent | 43 | 6,900 characters |
| `joined`: reads twice as many chunks and puts neighbours back together | 46 | 13,900 |
| `layout`: the same, but tables and columns are read cell by cell | 48 | 13,900 |
| `full_document`: reads the whole document of every product named in the question | **50** | 20,100 |

The step from 43 to 50 is unlikely to be chance (McNemar test, p = 0.016). But complete evidence does not guarantee a correct answer, so the app only switched after the final test had also shown better answers.

**4. Answers that only look right.** The scoring program compares numbers and key words. Reading the answers showed that 11 of those marked correct were wrong, in old and new versions alike. In the final test this took one point from the current version and two from the previous one. The corrections and reasons are in [`data/eval/answer_reviews.csv`](data/eval/answer_reviews.csv).

**5. Text that is not where it seems to be.** Two PDFs store text of the neighbouring page outside the visible area, which would have led to wrong page numbers. That text is now removed. A normal PDF reader also mixes neighbouring columns: the agent took a footnote about cash withdrawals for a condition of the late payment fee and got two questions wrong, in both wordings. [`src/layout.py`](src/layout.py) now rebuilds each page from the position of its words and table lines. Only the `layout` and `full_document` versions use it, so the results of the older versions and the agent still contain these mistakes.

**6. The right number from the wrong product.** Asked about the fee for closing a Tabungan Raya account, the `full_document` version read the fee of Tabungan Kerjasama, another savings product of the same bank. The answer counted as correct, because both fees happen to be Rp0. Only the cited page gave it away. A product whose full name is in the question now comes first. This was fixed before the final test.

## 6. App and Monitoring

- **Chat page:** RAG by default, the agent as an option. Every source links to the cited page of the official PDF, and calculations are shown.
- **Privacy:** e-mail addresses and long numbers (such as ID, phone and account numbers) are hidden before a question is sent to Gemini or logged. Names are not detected, so the page asks users not to enter personal data.
- **Monitoring page:** answer time, tools used, tokens, failures and refused questions, stored in a small SQLite file. It has no login, so the app should only run on your own computer, which is also the default.
- **API:** `POST /api/ask`, described at `/docs`.

<p align="center"><img src="reports/figures/app_monitoring.png" alt="Monitoring page with the number of questions, refusals, answer times and tools used" width="80%"></p>

The tests use a fake LLM that deliberately answers without evidence, so they need no API key and no documents. On every push, GitHub Actions runs them, builds the Docker image and starts the app with a made-up document. How often the real model refuses is measured by the evaluation script, not by GitHub Actions.

## 7. Limitations

- **Few questions, asked once each.** Differences of a few answers may be chance. The questions, keys and corrected scores still need to be checked by a human.
- **Every answerable test question names a product or company.** Without a name, the assistant falls back to the `layout` search, which was right on 47 of the first 48 questions. Questions without a name have not been tested.
- **Reading whole documents works because they are short,** 2 to 13 pages. Long documents would need another approach.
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
├── notebooks/            # Problem definition, baseline, search improvements, agent, final test (Indonesian)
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

To run the tests: `pip install -r requirements-dev.txt`, then `pytest`. To repeat an evaluation: `python scripts/evaluate_answers.py --sistem rag_full_document --soal-baru`. The free tier allows 500 requests per day (December 2026); answers are saved, so an interrupted evaluation continues where it stopped.

## 10. Tech Stack

Python · Gemini API (function calling, structured output) · sentence-transformers · FAISS · BM25 · FastAPI · SQLite · pdfplumber · pandas · pytest · Docker · GitHub Actions

## 11. Further Reading (Indonesian)

- [`00_problem_definition.md`](notebooks/00_problem_definition.md): problem, test questions, success metrics and known limits
- [`01_baseline_rag.ipynb`](notebooks/01_baseline_rag.ipynb): the basic version and why it fails
- [`02_improve_retrieval.ipynb`](notebooks/02_improve_retrieval.ipynb): search experiments and everyday wording
- [`03_agent.ipynb`](notebooks/03_agent.ipynb): the agent, step by step, and the comparison with RAG
- [`04_final_test.ipynb`](notebooks/04_final_test.ipynb): the final test on new questions and everyday wording

## License

The code is released under the [MIT License](LICENSE). The product documents are not included and remain the property of their publishers.

## Author

**Daffa Nayottama**
[LinkedIn](https://www.linkedin.com/in/daffanayottama/) · [GitHub](https://github.com/ddapppa)
