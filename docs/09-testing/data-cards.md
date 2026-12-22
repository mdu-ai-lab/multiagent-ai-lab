# Data cards

| Field | Value |
|---|---|
| Purpose | Source, licence, size, content and use of every public evaluation dataset |
| Status | Proposed |
| Last updated | 2026-12-22 |
| Source of truth | [WORK_PLAN.md](../WORK_PLAN.md) v1.10 |
| Related documents | [Test plan](../09-testing/test-plan.md), [configs/eval/datasets.yaml](../../configs/eval/datasets.yaml) |

> Implementation status: see docs/WORK_PLAN.md, section 1 (current state). Test results are in docs/HANDOVER.md.

## How the datasets are fetched

- configs/eval/datasets.yaml pins every file by its address, size and SHA-256. Hugging Face addresses name a fixed revision.
- `uv run python -m mrag.eval_data download` fetches the files into data/public/ (not in Git) and unpacks the archives. `uv run python -m mrag.eval_data verify` checks every file again.
- A hash marked "source" is published by Hugging Face. A hash marked "measured" was measured once by streaming the file on 20 November 2026, because the source publishes no SHA-256.
- Only the files the evaluation needs are fetched: no training splits (the plan does no training) and no ready-made page images (step 3.4 renders them). The speech sets come with their official dev splits, so their test sets stay whole.
- Downloaded on 20 November 2026: 40 files of 15 datasets, 9.51 GB. With the unpacked archives the folder holds 15 GB.
- Licences were read at their sources on 20 November 2026. The counts below were counted in the downloaded files on the same day.
- 2.2 builds the dev and test sets from the pools named below, split by document. The two multi-hop sets are split by shared supporting articles (see their cards).
- Each dataset is held out on its own. Some datasets share sources: Belebele passages and FLEURS sentences both come from FLORES and 2WikiMultihopQA, MuSiQue and ScandiQA use Wikipedia articles. A dev text of one of them can be a test text of another. The plan does no training and examples shown to a model come only from the dev set of the same dataset, so this does not leak answers. MKQA and ScandiQA share their questions and are split together (see the MKQA card).

## LongDocURL

| Item | Detail |
|---|---|
| Source | Hugging Face dengchao/LongDocURL at revision 5c96dbe9055f |
| Licence | Apache 2.0 (Hugging Face card). The PDFs are web documents that the authors took from Common Crawl (crawl CC-MAIN-2021-31, through digitalcorpora.org, paper section 3.2.1). The dataset licence covers the questions and labels. Each PDF keeps the copyright of its owner, which was not checked one by one |
| Files | 2 question files (16.4 MB) and pdf_files.tar.gz (2.63 GB) |
| Content | 2,325 questions over 396 English PDFs of 51 to 149 pages (median 78) of 8 types, for example research reports, manuals, books, theses and meeting minutes. Each question has its answer, answer format, evidence pages and evidence types (text, layout, figure, table) |
| Use | Document Q&A, retrieval, figures and tables (steps 4.3, 5.5) |
| Pool for 2.2 | All 2,325 questions (one public set, no official split) |
| Official scorer | utils/utils_score_v3.py of GitHub dengc2023/LongDocURL at commit df8f044d84cb. The repo states no licence, so the file is downloaded for the check and not copied. It reads list answers with eval(), which runs the answer text as code, so it is never run on model answers. eval_metrics.py follows its rules and reads lists without running them. It gives the same scores on 4,005 answers made from the dev references (checked 5 December 2026). The repo also holds a step that shortens answers with a model before scoring (eval/extract_concise_answer_from_vllm.py). That step is not part of the check |
| Limits | English only. The questions and answers were made by a semi-automated pipeline and then checked automatically and by people (paper sections 3.2 and 3.3) |

## QASPER

| Item | Detail |
|---|---|
| Source | AllenAI's download server, version 0.3 (the address in the loader of Hugging Face allenai/qasper) |
| Licence | CC BY 4.0 (Hugging Face card) |
| Files | qasper-train-dev-v0.3.tgz (10.8 MB) and qasper-test-and-evaluator-v0.3.tgz (3.9 MB) |
| Content | Dev: 1,005 questions over 281 research papers. Test: 1,451 questions over 416 papers. Each answer has its evidence paragraphs. 60 dev and 79 test questions are marked unanswerable by every annotator |
| Use | Document Q&A and refusal (steps 5.5, 6.1, 6.4) |
| Pool for 2.2 | Dev and test |
| Official scorer | qasper_evaluator.py in the test archive. eval_metrics.py gives the same answer F1 on 12,070 answers made from the dev references and the same reference answers for all 1,005 dev questions (checked 5 December 2026) |
| Limits | Research papers only. The full text comes as parsed paragraphs. The PDFs are not part of the download |

## TAT-DQA

| Item | Detail |
|---|---|
| Source | Google Drive folder of the authors (linked from GitHub NExTplusplus/TAT-DQA) |
| Licence | CC BY 4.0 (README of the authors' GitHub repo) |
| Files | tatdqa_dataset_dev.json, tatdqa_dataset_test_gold.json and the PDF pages of both (332 MB) |
| Content | Dev: 1,644 questions over 274 financial report documents. Test (with the answers released in January 2024): 1,663 questions over 277 documents. Answer types: arithmetic, span, multi-span and count |
| Use | Tables and calculations (steps 11.1, 11.4) |
| Pool for 2.2 | Dev and test. The official dev and test sets hold pages of the same 98 annual reports. The official test set stays whole (1,663 questions) and dev keeps only the 216 questions from the 22 reports that are not in test |
| Official scorer | None in the TAT-DQA repo. Its README points to Doc2SoarGraph as the source code for the dataset, so its scorer is used: tatqa_metric.py and tatqa_utils.py of GitHub fengbinzhu/Doc2SoarGraph at commit 71a027158499 (MIT licence). It scores the answer together with its scale (thousand, million, billion, percent). It differs from the older TAT-QA scorer: a plain number is not also read as a percentage and (12%) counts as negative. eval_metrics.py gives the same scores on 1,829 answers made from the dev references (checked 5 December 2026). Whether the TAT-DQA paper used exactly this file was not checked |
| Limits | Financial reports only. Google Drive addresses can change. The pinned SHA-256 shows any change |

## CORD

| Item | Detail |
|---|---|
| Source | Hugging Face naver-clova-ix/cord-v2 at revision 7f0115a4b758 |
| Licence | CC BY 4.0 (Hugging Face card and the authors' GitHub repo) |
| Files | validation and test Parquet files (476 MB) |
| Content | 100 validation and 100 test receipt images, each with its ground truth JSON (items, prices, totals) |
| Use | Extraction and OCR (steps 3.3, 10.2, 10.3) |
| Pool for 2.2 | Validation (dev and the few-shot examples) and test |
| Official scorer | None in the authors' GitHub repo clovaai/cord (checked 5 December 2026). Field accuracy with its Wilson interval comes from eval_metrics.py |
| Limits | Indonesian receipts. 100 test receipts give wide confidence intervals |

## GovReport

| Item | Detail |
|---|---|
| Source | Hugging Face launch/gov_report at revision 32feeaede49f (the authors' lab) |
| Licence | CC BY 4.0 (Hugging Face card of the authors' lab) |
| Files | valid and test files of the GAO and CRS parts (124 MB) |
| Content | GAO: 612 valid and 611 test reports with their highlights pages. CRS: 362 valid and 362 test reports with expert summaries. Each report has its title and dates |
| Use | Long-document summary (steps 9.1, 9.3) |
| Pool for 2.2 | Valid and test |
| Official scorer | None. Coverage and FSCR come from eval_metrics.py (2.3) |
| Limits | US government reports only |

## PeerSum

| Item | Detail |
|---|---|
| Source | Hugging Face oaimli/PeerSum at revision 08f657c7b181 (the authors) |
| Licence | Apache 2.0 (Hugging Face card of the authors). The reviews, meta-reviews and ratings come from OpenReview, whose terms release every comment, review and rating under CC BY 4.0 (openreview.net/legal/terms) |
| Files | peersum_huggingface.jsonl (476 MB) |
| Content | 14,993 papers from ICLR 2018 to 2022 and NeurIPS 2021 and 2022: 11,992 train, 1,496 val and 1,505 test. Each paper has its meta-review (the summary), its title and abstract, the acceptance result and a median of 11 comments: official reviews with a rating from 1 to 10 and a confidence, author answers and public comments (rating -1) |
| Use | Review summary (steps 9.2, 9.3). Replaces SPACE (Q4) |
| Pool for 2.2 | Val and test. Nine papers are in val and in test with different ids, because they were sent again to a later conference: three with the same title, five with different titles detected by abstract overlap (for example NUQ, RainNet and LOCo) and one with a new title and a rewritten abstract (shared filter bases for ConvNets). Detection rule: a val paper is left out when it has the title of a test paper, when the shared distinct five-word runs of its abstract and a test abstract reach a tenth of the smaller run count or when it is on the list of copies found by reading (the filter bases pair, 2.7%). Different papers reach at most 6% (stock phrases such as "in this paper we propose"). All nine pairs were read and are the same work. Dev has 1,487 papers. The rule can miss a copy with a rewritten abstract and a new title |
| Official scorer | None |
| Limits | Reviews of scientific papers, not of products or hotels. A meta-review is written for an accept or reject decision. The comments carry no dates, so the "trend over time" statistic of 9.2 cannot be tested on PeerSum |

## 2WikiMultihopQA

| Item | Detail |
|---|---|
| Source | Dropbox link in the README of GitHub Alab-NII/2wikimultihop (data_ids.zip, the version with answer ids) |
| Licence | Apache 2.0 (licence file of the authors' GitHub repo). Built from Wikipedia and Wikidata |
| Files | data_ids.zip (259 MB) with train, dev, test and id_aliases.json. Its dev rows equal those of the first release (data.zip) and add answer_id, evidences_id and entity_ids |
| Content | Dev: 12,576 questions with answers, supporting facts and evidence triples, of 4 types (compositional, comparison, bridge comparison, inference). The test file has no answers (0 of 12,576) |
| Use | GraphRAG (steps 9A.3, 9A.5) |
| Pool for 2.2 | Dev only. Split by groups of questions that share a supporting Wikipedia article (rule in 2.2): dev 2,051 and test 10,061. 464 dev questions are left out because they show an article that answers a test question |
| Official scorer | 2wikimultihop_evaluate_v1.1.py of the authors' GitHub repo at commit 13800e5be57d. It also accepts the other names of each answer from id_aliases.json, so the test sets hold them: 7,058 of the 12,112 questions in dev and test accept more than one answer. eval_metrics.py gives the same scores on 24,622 answers made from the dev references and the same reference answers for all 2,051 dev questions (checked 5 December 2026) |
| Limits | Dropbox addresses can change. The pinned SHA-256 shows any change. Distractor passages repeat across almost all questions, so 8,274 test questions still share a distractor passage with dev. No article that answers a test question appears in dev |

## MuSiQue

| Item | Detail |
|---|---|
| Source | Google Drive file of the authors (linked from GitHub StonyBrookNLP/musique), version 1.0 |
| Licence | CC BY 4.0 (README of the authors' GitHub repo) |
| Files | musique_data_v1.0.zip (272 MB) |
| Content | MuSiQue-Ans dev: 2,417 answerable questions. MuSiQue-Full dev: 4,834 questions, half of them unanswerable. The test files have no answers |
| Use | GraphRAG and refusal on multi-hop questions (steps 9A.5, 6.4) |
| Pool for 2.2 | Dev only (MuSiQue-Full). Split by groups of questions that share a supporting Wikipedia article, both twins of a question together (rule in 2.2): dev 382 and test 3,868 rows. 584 dev rows are left out because they show an article that answers a test question. Evidence is the number (idx) of each supporting paragraph |
| Official scorer | metrics/answer.py, the answer metric of evaluate_v1.0.py, of the authors' GitHub repo at commit 922ac98f19a2. The mean answer exact match and F1 count only the answerable questions. eval_metrics.py gives the same scores on 2,302 answers made from the 191 answerable dev questions and the same reference answers for them (checked 5 December 2026). The answerability and support scores of evaluate_v1.0.py are not part of the check |
| Limits | The authors warn that some single-hop questions also appear in the training sets of the datasets MuSiQue was built from. Distractor passages repeat across questions, so 2,168 test rows still share a distractor passage with dev. No article that answers a test question appears in dev |

## LibriSpeech (clean and other, dev and test)

| Item | Detail |
|---|---|
| Source | Hugging Face openslr/librispeech_asr at revision 71cacbfb7e23 |
| Licence | CC BY 4.0 (Hugging Face card) |
| Files | test-clean, test-other, dev-clean and dev-other Parquet files (1.34 GB) |
| Content | test-clean: 2,620 read English sentences by 40 speakers. test-other: 2,939 sentences by 33 speakers, harder to recognise. dev-clean: 2,703 sentences by 40 speakers. dev-other: 2,864 sentences by 33 speakers. Each has its transcript |
| Use | Speech to text, word error rate (step 14.1) |
| Pool for 2.2 | The official dev and test splits |
| Official scorer | None. Word error rate comes from eval_metrics.py |
| Limits | Read audiobooks, clearer than lectures or meetings |

## AMI meetings (headset microphones, dev and test)

| Item | Detail |
|---|---|
| Source | Hugging Face edinburghcstr/ami at revision 46f28f2503e2, the ihm (headset) validation and test splits |
| Licence | CC BY 4.0 (Hugging Face card) |
| Files | 9 Parquet files (2.87 GB) |
| Content | Test: 12,643 spoken segments from 16 meetings, 8.68 hours. Dev (validation): 13,098 segments from 18 meetings, 8.94 hours. Each segment has its transcript, times and speaker ID. Dev and test share no meeting |
| Use | Speech to text on meetings, close to lectures (steps 14.1, 14.2) |
| Pool for 2.2 | The official dev and test splits |
| Official scorer | None. Word error rate comes from eval_metrics.py |
| Limits | English meetings only. Headset audio is cleaner than a room microphone |

## ScandiQA (Swedish part)

| Item | Detail |
|---|---|
| Source | Hugging Face alexandrainst/scandi-qa at revision 0bfc5269714a |
| Licence | CC BY-SA 4.0 (Hugging Face card). Share-alike applies to changed copies that are shared. The test sets are rebuilt on the Mac and never published |
| Files | data/sv/val.jsonl and data/sv/test.jsonl (2.9 MB) |
| Content | Val: 500 and test: 500 Swedish questions, each with a Wikipedia passage and the answer span. 211 val and 210 test passages do not hold the answer (has_answer false). The card states 750 and 749. The files hold 500 each |
| Use | Document Q&A and refusal in Swedish (steps 6.1, 6.4) |
| Pool for 2.2 | Val and test |
| Official scorer | None in the authors' GitHub repo alexandrainst/ScandiQA (checked 5 December 2026). Exact match and F1 come from eval_metrics.py with the SQuAD v1.1 rules |
| Limits | The passages were machine-translated from English Wikipedia (the dataset's code calls DeepL and Google Translate). The questions and answers come from MKQA and were translated by people. It tests translated Swedish, not text first written in Swedish |

## Belebele (Swedish part)

| Item | Detail |
|---|---|
| Source | Hugging Face facebook/belebele at revision 7899cdfa4e1e |
| Licence | CC BY-SA 4.0 (README of the authors' GitHub repo facebookresearch/belebele). The authors' training set has another licence and is not used |
| Files | swe_Latn.jsonl (0.9 MB) |
| Content | 900 questions over 488 Swedish passages, each with 4 choices and the number of the right one. The passages come from FLORES texts of Wikinews (351 questions), Wikibooks (276) and Wikivoyage (273) and were translated by people |
| Use | Reading a Swedish passage and answering (step 6.1) |
| Pool for 2.2 | All 900 (one test set) |
| Official scorer | None needed: accuracy of the chosen number |
| Limits | Multiple choice with short passages. It does not test free answers or citations |

## MKQA (Swedish part)

| Item | Detail |
|---|---|
| Source | GitHub apple/ml-mkqa at commit f964fe1bac4d, dataset/mkqa.jsonl.gz |
| Licence | CC BY-SA 3.0 (README of the authors' GitHub repo). The Hugging Face card says CC BY 3.0. The authors' text is followed. Share-alike applies to changed copies that are shared. The test sets are rebuilt on the Mac and never published |
| Files | mkqa.jsonl.gz (11.9 MB), one file with all 26 languages |
| Content | 10,000 questions, each with its Swedish wording and Swedish answers. 1,427 have the answer type unanswerable. The other types: entity (4,218), long answer (1,815), date (1,174), number (485), number with unit (394), short phrase (349) and yes or no (138) |
| Use | Questions without documents and refusal in Swedish (steps 2.4, 6.4) and later web search (Phase 8) |
| Pool for 2.2 | All 10,000 (one public set). ScandiQA uses the same questions, so a question that is also in ScandiQA takes the side of its ScandiQA article. Questions with the same Swedish text stay on one side |
| Official scorer | mkqa_eval.py and mkqa_eval_util.py at commit f964fe1bac4d. In Swedish it removes the articles en and ett. An answer without text (unanswerable or long answer) has the reference "", which stands for no answer. A question whose only reference is "" counts as not answerable. The test sets follow both rules: 667 dev and 2,575 test questions expect no answer (323 and 1,200 of them need a long answer). eval_metrics.py gives the same scores on 23,626 answers made from the dev references and the same reference answers and answerable flags for all 1,968 dev questions (checked 5 December 2026). The no-answer threshold of mkqa_eval.py is not part of the check |
| Limits | No documents: it tests knowledge and refusal, not reading. The questions come from Natural Questions in English and were translated by people |

## SweFAQ

| Item | Detail |
|---|---|
| Source | Språkbanken, the SuperLim 2.0.5 collection (SuperLim-2.0.5.zip, updated 14 September 2026), folder swefaq |
| Licence | CC BY 4.0 (Språkbanken) |
| Files | SuperLim-2.0.5.zip (67.5 MB). Only its swefaq folder is used. The archive also holds the other SuperLim tasks, which are not used. Its swedn folder holds only a documentation sheet and a table of statistics, no articles. The older swefaq.zip is not used, because it still bundles the SweDN articles that were withdrawn at the request of their copyright holder |
| Content | Dev: 110 and test: 109 Swedish questions in 10 categories each. Each question comes with all answers of its category (a median of 13 to 14) and the index of the right one. The questions and answers come from the FAQs of Swedish authorities such as Försäkringskassan and 1177 (9 sources, documentation sheet) |
| Use | Search and answer matching in Swedish (steps 5.3, 5.5). The answers of the train split are the text of the Swedish OCR pages (step 3.3) |
| Pool for 2.2 | Dev and test (the official split keeps the categories apart) |
| Official scorer | The documentation sheet names Krippendorff's pseudoalpha, computed from the accuracy |
| Limits | Small: 109 test questions give wide confidence intervals. Its files are a little smaller than those in the older swefaq.zip. The difference was not checked |

## Swedish OCR pages (made for the OCR test)

| Item | Detail |
|---|---|
| Source | Made by benchmarks/ocr_test.py (pages) from the distinct answers of SweFAQ's train split, in file order |
| Licence | CC BY 4.0, as SweFAQ |
| Files | 20 PNG pages in data/ocr-test (not in Git), listed with their true text in pages.jsonl. A copy of the 120 OCR pages is a private Kaggle dataset for the vision model |
| Content | 20 A4 pages at 200 dots per inch with about 11.5 point text, 57,459 characters in all. Even pages in Times New Roman and odd pages in Arial. Each page is tilted slightly, blurred, given noise and saved as JPEG at a quality of 40 to 60 to look scanned (seed 20261221) |
| Use | OCR in Swedish (step 3.3), scored apart from the CORD receipts |
| Official scorer | None. Character error rate comes from eval_metrics.py |
| Limits | Synthetic: clean single-column text in two fonts with made-up scan damage. Real scans with stamps, handwriting, tables or several columns are not covered |

## FLEURS (Swedish part, dev and test)

| Item | Detail |
|---|---|
| Source | Hugging Face google/fleurs at revision 70bb2e84b976, data/sv_se |
| Licence | CC BY 4.0 (Hugging Face card) |
| Files | test.tsv, audio/test.tar.gz, dev.tsv and audio/dev.tar.gz (627.8 MB) |
| Content | Test: 759 recordings (2.33 hours, 16 kHz) of 341 different Swedish sentences, 636 of male voices and 123 of female voices. Dev: 330 recordings (0.98 hours) of 149 sentences. Each recording has its transcript. Dev and test share no sentence |
| Use | Speech to text in Swedish (steps 14.1, 14.2) |
| Pool for 2.2 | The official dev and test splits |
| Official scorer | None. Word error rate comes from eval_metrics.py |
| Limits | Read sentences, not free speech. Most recordings are of male voices |

## Fresh set (local only)

| Item | Detail |
|---|---|
| Source | 10 arXiv papers (English, published 9 March to 28 May 2026) and 10 reports in the series Statens offentliga utredningar (SOU, Swedish, published 3 March to 11 September 2026), all published after the release of the main model |
| Licence | arXiv papers: CC BY 4.0. SOU reports: Riksdagens öppna data, free to use with Sveriges riksdag named as the source |
| Files | 20 PDFs with 3,695 pages, data/annotations-local/fresh/ (not in Git). documents.json holds the address, publication date, licence, page count and SHA-256 of each PDF. questions.csv holds the questions |
| Content | 219 test questions, 10 or 11 per document: facts, numbers, calculations, comparisons, tables, figures, answers from several places and 33 questions whose answer is not in the document. Each answerable question has its short answer, PDF pages and quote |
| Use | Final scores only (test, no dev). Measures question answering and refusal over documents published after the release of the main model |
| Pool for 2.2 | 219 of the 220 drafted rows, built with uv run python -m mrag.eval_sets build-fresh from the rows marked correct |
| Limits | The questions were drafted during development, so they count as synthetic data (R10). They were checked in two separate reviews against their source pages, not by a person (D50). 220 questions give wide confidence intervals per question type |

## Not downloaded

- SPACE: no licence stated for its data (Q4). PeerSum replaces it.
- SweDN (Swedish news summaries): withdrawn by Språkbanken at the request of the copyright holder. No Swedish summary set is used.
- MMLongBench-Doc (stretch in section 13): not part of this download.
