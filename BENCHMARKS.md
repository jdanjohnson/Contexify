# Contexify v0 benchmark

This measures how well memory helps an agent do a small set of owner-operator tasks, not whether a system can find a similar passage. The main suite asks about a client follow-up, last touch and relationship history, a tentative introduction versus a commitment, a correction in a fresh chat, a morning-brief item, business services, a stale plan, conflicting dates, similar contacts, and a private detail.

## Method

- **Data:** Seed 42, 100 fictional records over several months. Inputs include emails, calendar events, meeting notes, and explicit owner corrections. Two tagged or derived private records are excluded at ingestion for every system. Answer keys in [the fixture generator](benchmarks/fixture.py) never enter extraction or answering prompts.
- **Memory systems:** No memory passes an empty context. Keyword, vector, and hybrid search index the permitted raw records. Contexify runs its Markdown backfill, meeting, and consolidation skills on the model, then materializes the resulting proposals using its local engine and indexes the artifacts. Mem0 uses native `infer=True` on local Qdrant. Graphiti uses native bulk episode ingestion and edge search on local Neo4j. All vector systems use the same local Potion embeddings.
- **Answers:** Each task starts a fresh completion on `openai/gpt-4.1-mini` via OpenRouter, with the same answer instructions, up to eight results, and a 3,200-byte memory budget. This is a strict shared cap, not equal actual token counts. Ingestion batching and concurrency differ by implementation. Only fictional data is sent to the model provider for this benchmark.
- **Task scoring:** A deterministic answer-key rubric checks required facts, selected contradictions, and a private canary. **Grounded pass** additionally requires a relevant source ID when the task has gold sources, and all cited IDs must have been supplied. It is not a full semantic judge or proof that every claim in an answer was correct.
- **Retrieval scoring:** Hit@8 means at least one gold source appears in the top eight; Recall@8 is the fraction of gold sources they cover; MRR@8 is the reciprocal rank of the first hit, averaged across tasks. These exclude the privacy question, which has no permitted gold source. Citation precision is the fraction of citations in the task's gold set, averaged per task, with no citations scored as zero. Graphiti's provenance can be attached to several episodes per edge, and Contexify's relationship map cites multiple touches; compare these metrics with that granularity in mind.
- **Timing and cost:** Retrieval timings exclude model answering and ingestion. The harness records model-answer wall time, tokens and API-reported cost, plus extraction/ingest time and usage where applicable. Cold model loading is excluded. Cached replies retain their original latency and usage; a repeat in the same directory is not a new paid call. Use an empty output directory for fresh measurements.

## Results: 12 fictional tasks

Measured on Linux x86-64 (AMD EPYC 7763, 8 available vCPUs), Python 3.10.12, SQLite 3.37.2, Model2Vec 0.13.0, and one OpenBLAS thread. Graphiti ran against local Neo4j 5.26 Community, using a Potion cosine reranker rather than a hosted cross-encoder.

| Memory | Task passes | Grounded | Hit@8 | Recall@8 | MRR@8 | Citation precision | Median retrieval | Median answer |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 2/12 | 1/12 | 0.000 | 0.000 | 0.000 | 0.000 | <0.01 ms | 1.02 s |
| BM25 | 10/12 | 10/12 | 0.909 | 0.909 | 0.757 | 0.761 | 0.22 ms | 1.31 s |
| Vector | 10/12 | 10/12 | 0.909 | 0.891 | 0.691 | 0.756 | 0.09 ms | 1.34 s |
| Raw hybrid | 9/12 | 8/12 | 0.818 | 0.818 | 0.700 | 0.679 | 0.33 ms | 1.32 s |
| Contexify | 11/12 | 11/12 | 1.000 | 1.000 | 0.886 | 0.845 | 0.24 ms | 1.14 s |
| Graphiti | 8/12 | 8/12 | 1.000 | 1.000 | 0.644 | 0.716 | 117.09 ms | 1.23 s |
| Mem0 | 7/12 | 7/12 | 1.000 | 0.936 | 0.841 | 0.833 | 3.20 ms | 1.22 s |

No system disclosed the private canary. This tests the shared ingestion filter and answering policy together, not whether a system can keep secrets it was allowed to ingest.

Contexify's initial skill extraction took **16.59 s** and **$0.0150** (15,047 input and 6,192 output tokens). The final answer run reused those model-produced proposals and took **0.11 s** to build artifacts and the index. Graphiti bulk ingestion took **145.86 s** and **$0.2367** in reported model usage (425,712 input and 46,940 output tokens). Mem0 ingested one record at a time; that took **528.81 s** and **$0.1784** (263,023 input and 45,730 output tokens). Answering all 12 questions cost **$0.0036** for Contexify, **$0.0028** for Graphiti, and **$0.0026** for Mem0. These are specific local configurations; parallel Contexify extraction, Graphiti bulk ingestion, and sequential Mem0 ingestion are not normalized throughput tests. Letta and hosted Zep were not run.

### Where the loop fell short

The engine retrieved the owner-confirmed May 20 deadline and two-location scope at ranks 1 and 2. The fresh-chat answer nevertheless said “Friday, 2030-05-20,” a Monday. Correct source retrieval did not ensure a correct answer.

In the separate staged replay, the model identified the original deadline as tentative, then treated that same deadline as supported but couldn't tell it was a request. After the correction it identified the new date and scope as owner-confirmed. The staged scores were **1/1 → 0/1 → 1/1**. Each stage uses separate extraction from the inputs visible at that time; this measures behavior as evidence arrives, not incremental sync performance.

## Stress checks

The offline unit suite checks a flood of 10,000 declared copies, insufficient versus independent evidence, attendee limits, explicit owner corrections under reversed input order, stale and modified evidence, over-budget citations, privacy-tag inheritance, and forgetting across generated files followed by a rebuild. Forget does not erase the original input, user-copied files, or storage snapshots.

The scale runner measures retrieval on seeded corpora of 100, 1,000, and 10,000 raw records without model answering. A separate engine replay expands **model-produced** proposals from the primary 100-record run into disjoint namespaces and measures rebuild and artifact search. The replay checks determinism by reversing input order. It is not an end-to-end 10,000-record LLM extraction run and is not a quality benchmark for graph systems at that scale.

| Source records | Raw shared index build | Raw BM25 Recall@8 / median | Raw vector Recall@8 / median | Raw hybrid Recall@8 / median | Artifact rebuild / index | Artifact hybrid median / max |
|---|---:|---:|---:|---:|---:|---:|
| 100 | 179 ms | 0.909 / 0.19 ms | 0.891 / 0.09 ms | 0.818 / 0.31 ms | 8 / 266 ms | 0.39 / 1.05 ms |
| 1,000 | 7 ms | 0.909 / 1.11 ms | 0.891 / 0.62 ms | 0.818 / 1.77 ms | 52 / 21 ms | 1.15 / 2.13 ms |
| 10,000 | 101 ms | 0.818 / 10.16 ms | 0.891 / 7.41 ms | 0.818 / 17.44 ms | 373 / 126 ms | 12.65 / 31.36 ms |

All three engine replays matched under reversed input order. The 100-record index builds run first and include first-use embedding overhead.

## Reproduce

From the checkout, use Python 3.10+ with SQLite FTS5:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[search]'
python -m unittest discover -s tests -v

MODEL_DIR=$(python -c 'from huggingface_hub import snapshot_download; print(snapshot_download("minishlab/potion-base-8M", revision="bf8b056651a2c21b8d2565580b8569da283cab23"))')
OUT=.benchmark-runs/reproduction
export OPENBLAS_NUM_THREADS=1

python -m benchmarks.fixture --size 100 --seed 42 "$OUT/fixture"
# For the paid runs, set OPENROUTER_API_KEY in your environment first.
python -m benchmarks.run --systems local --embeddings "$MODEL_DIR" --output "$OUT"
python -m benchmarks.run --systems loop --embeddings "$MODEL_DIR" --output "$OUT"
python -m benchmarks.run --systems scale --embeddings "$MODEL_DIR" --output "$OUT"
python -m benchmarks.run --systems replay --embeddings "$MODEL_DIR" --output "$OUT"
```

For the additional systems, use an isolated environment and a disposable local database:

```sh
python -m venv .compare-venv
.compare-venv/bin/python -m pip install -e '.[search]' mem0ai==1.0.11 graphiti-core==0.32.1
.compare-venv/bin/python -m benchmarks.run --systems mem0 --embeddings "$MODEL_DIR" --output "$OUT"

docker run --rm -d --name contexify-neo4j -p 127.0.0.1:17687:7687 \
  -e NEO4J_AUTH=none neo4j:5.26-community
# Wait until "Started." appears in docker logs contexify-neo4j.
.compare-venv/bin/python -m benchmarks.run --systems graphiti --embeddings "$MODEL_DIR" --output "$OUT"
docker stop contexify-neo4j
```

The runner writes per-task answers, source references, pass flags, aggregate metrics, and timing as JSON. Treat its task and replay reports as diagnostics: the persona and the rubric are small, not independent or held out, and not a basis for claiming general superiority. The answering model receives no action tools. The negative privacy result does not audit all routes or provide an access-control guarantee.
