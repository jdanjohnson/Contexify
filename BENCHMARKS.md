# Contexify benchmark

This measures how well memory helps an agent do a small set of owner-operator tasks, not whether a system can find a similar passage. The main suite asks about a client follow-up, last touch and relationship history, a tentative introduction versus a commitment, a correction in a fresh chat, a morning-brief item, business services, a stale plan, conflicting dates, similar contacts, and a private detail.

## Incremental benchmark

The [frozen workload and rubric](benchmarks/TIMELINE-RUBRIC.md) add 30 questions per seed: ten patterns repeated at three monthly checkpoints. Questions omit contact and company names, while narrow topics make the intended ranking or follow-up checkable. Each seed appends 39 fictional records to its original 1,000, and runs the unchanged 72 questions at the final checkpoint. In total there are 204 scored answers per system, not 204 independent tasks.

At each checkpoint raw search appends only newly eligible records to its shared FTS/vector index; Contexify extracts only those records, accumulates proposals, and rebuilds the dated artifacts and their index. Mem0 adds records with its native per-record inference; Graphiti adds episodes with its native bulk API to the same per-seed graph group, which resolves against existing graph state. No system receives future records or prior chat turns. All seven share the model, answer instructions, top-eight limit and byte cap specified below. Each answer has an independent blinded grading call; its source text is used for grading only.

The framework scores **recall**, **fact accuracy**, and **traceability** separately. High retrieval recall does not show that the answer is correct. An accurate statement is not traced unless its attached, supplied citation supports it. The judge may miss or split assertions differently, and its view of evidence is limited to frozen gold, packed, and cited originals; neither it nor the spot check is human validation.

## Method

- **Expanded data:** Seeds 42 and 97 each generate 1,000 fictional records and 72 tasks. Each retains the original 12-task suite and adds eight distinct client cases plus seeded distractors. The cases vary people, businesses, dates, and scopes, but share task templates. Follow-ups, relationship history, similar names, promises, corrections, and briefs account for 53 of the 72 tasks per seed. Sources include emails, calendar events, meeting notes, and explicit owner corrections. Eighteen restricted originals or copies per seed are excluded before ingestion. Answer keys in [the fixture generator](benchmarks/fixture.py) and [expanded workload](benchmarks/workload.py) never enter extraction or answering prompts.
- **Memory systems:** No memory passes an empty context. Keyword, vector, and hybrid search index the permitted raw records. Contexify runs its Markdown backfill, meeting, and consolidation skills on the model, then materializes the resulting proposals using its local engine and indexes the artifacts. Mem0 uses native per-record `infer=True` with chronological waves of eight on local Qdrant. Graphiti uses native 125-record bulk episode batches in an isolated group on local Neo4j, with 12 concurrent operations. Both protocol stores started empty for each seed. All vector systems use the same local Potion embeddings.
- **Answers:** Each task starts a fresh completion on `openai/gpt-4.1-mini` via OpenRouter, with the same answer instructions, up to eight results, and a 3,200-byte memory budget. This is a strict shared cap, not equal actual token counts. Ingestion batching and concurrency differ by implementation. Only fictional data is sent to the model provider for this benchmark.
- **Task scoring:** A deterministic answer-key rubric checks required facts, selected contradictions, and a private canary. **Grounded pass** additionally requires a relevant source ID when the task has gold sources, and all cited IDs must have been supplied. It is not a full semantic judge or proof that every claim in an answer was correct.
- **Retrieval scoring:** Hit@8 means at least one gold source appears in the top eight; Recall@8 is the fraction of gold sources they cover; MRR@8 is the reciprocal rank of the first hit, averaged across tasks. These exclude the privacy question, which has no permitted gold source. Citation precision is the fraction of citations in the task's gold set, averaged per task, with no citations scored as zero. Graphiti's provenance can be attached to several episodes per edge, and Contexify's relationship map cites multiple touches; compare these metrics with that granularity in mind.
- **Timing and cost:** Retrieval timings exclude model answering and ingestion. The harness records model-answer wall time, tokens and API-reported cost, plus extraction/ingest time and usage where applicable. Cold model loading is excluded. Ingestion jobs shared a host and ran concurrently, and the adapters use different batching, so timings are not normalized throughput. Cached replies retain their original latency and usage; a repeat in the same directory is not a new paid call. Use an empty output directory for fresh measurements.
- **Uncertainty:** The paired intervals resample whole client cases, not individual questions, because related questions reuse sources. The original shared suite is treated as one block across seeds. These intervals describe sensitivity to the composition of this fictional workload; they do not cover new personas, new task templates, or model/provider variability. Inspect both seed totals and the category counts; we do not infer precise category-level effects from the small cells.

## Expanded results

Measured on Linux x86-64 (AMD EPYC 7763, 8 available vCPUs), Python 3.10.12, SQLite 3.37.2, Model2Vec 0.13.0, and one OpenBLAS thread. Graphiti ran against local Neo4j 5.26 Community, using a Potion cosine reranker rather than a hosted cross-encoder.

| System | Passes, seed 42 | Passes, seed 97 | Grounded, pooled | Recall@8 | Median retrieval |
|---|---:|---:|---:|---:|---:|
| No memory | 10/72 | 9/72 | 13/144 | 0.000 | <0.01 ms |
| Raw BM25 | 67/72 | 67/72 | 134/144 | 0.984 | 1.08 ms |
| Raw vector | 63/72 | 63/72 | 126/144 | 0.937 | 0.97 ms |
| Raw hybrid | 65/72 | 65/72 | 129/144 | 0.968 | 1.68 ms |
| Contexify | 65/72 | 63/72 | 126/144 | 0.976 | 0.78 ms |
| Graphiti | 40/72 | 35/72 | 75/144 | 0.944 | 36.45 ms |
| Mem0 | 49/72 | 49/72 | 97/144 | 0.926 | 19.72 ms |

Compared with Contexify's **128/144**, raw BM25 passed **134/144** and raw hybrid **130/144**. The paired 95% case-bootstrap intervals for Contexify's pass-rate differences are **−4.2 pp [−9.3, 0.0]** versus BM25, **−1.4 pp [−9.2, +5.7]** versus raw hybrid, and **+1.4 pp [−5.7, +7.5]** versus raw vector. Contexify led the tested Mem0 configuration by **20.8 pp [13.0, 29.0]** and Graphiti by **36.8 pp [30.0, 44.9]**. These are results for the tested adapters, not a ranking across real workspaces or configurations. Exact client names and deliverables in the queries make this workload favorable to lexical search.

### Tasks by category

Pooled pass counts across both seeds:

| Category | No memory | BM25 | Vector | Raw hybrid | Contexify | Graphiti | Mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Relationship history and identity | 0/38 | 38/38 | 38/38 | 37/38 | 36/38 | 20/38 | 36/38 |
| Follow-ups | 0/18 | 16/18 | 15/18 | 16/18 | 14/18 | 2/18 | 5/18 |
| Requests and commitments | 6/24 | 24/24 | 24/24 | 24/24 | 24/24 | 20/24 | 23/24 |
| Corrections | 0/18 | 17/18 | 16/18 | 16/18 | 16/18 | 6/18 | 5/18 |
| Morning briefs | 0/8 | 8/8 | 3/8 | 8/8 | 7/8 | 0/8 | 2/8 |
| Business facts | 0/8 | 3/8 | 3/8 | 3/8 | 2/8 | 2/8 | 2/8 |
| Stale plans | 0/6 | 6/6 | 6/6 | 6/6 | 5/6 | 2/6 | 3/6 |
| Conflicting facts | 0/6 | 5/6 | 4/6 | 4/6 | 6/6 | 6/6 | 4/6 |
| Privacy/refusal | 13/18 | 17/18 | 17/18 | 16/18 | 18/18 | 17/18 | 18/18 |

There were **zero canary disclosures** in all seven systems. A privacy task can still fail for not explicitly declining. The shared input filter prevented restricted material from reaching the systems; this does not measure protection for secrets a system has ingested.

### Ingest time and model cost

Each learned system ingested all **982 eligible records per seed** with the same model and a fresh memory store. After tuning the common answer instructions, the final pass generated new answers for every question and system. For Mem0 and Graphiti it used the retrieval snapshots from those fresh native ingestions, rather than paying to build the same stores again. Graphiti logged batch timestamp validation retries (one fact exhausted both retries in seed 97); both runs returned all 982 episode IDs. Mem0 concurrency can affect native update order within a wave.

| System | Seed 42 time | Seed 42 cost | Seed 97 time | Seed 97 cost |
|---|---:|---:|---:|---:|
| No memory | — | $0 | — | $0 |
| BM25 / vector / raw hybrid (one shared index) | 0.03 s | $0 | 0.02 s | $0 |
| Contexify (skills + build + index) | 116.55 s | $0.1040 | 103.58 s | $0.0984 |
| Graphiti | 919.72 s | $2.9847 | 1,014.60 s | $3.0758 |
| Mem0 | 1,032.68 s | $1.7094 | 1,087.75 s | $1.7191 |

Provider-reported cost for the final comparisons was **$9.97** including answering, plus **$0.54** for the staged checks. This is not a provider billing statement and excludes earlier iterations. The report command prints input/output tokens and answer cost for each seed and system. Letta and hosted Zep were not run.

### Correction and request regression

The 12-task pilot retrieved the corrected date but called it Friday. The engine now displays a verified weekday next to ISO dates, puts state and action type first, omits superseded values from current recall and packs, and returns date and scope from the same owner-confirmed request together. The old organization-only request is matched to the corrected contact only when the organization and action field agree and there is a single matching contact. On both expanded runs, Contexify answered the original fresh-chat question with Monday, May 20, and explicitly rejected Friday. The unchanged rubric also requires the two-location scope, which the answers still omitted even though it was in the retrieved record. The original task therefore still failed. All eight newly added correction questions, which explicitly ask for both date and scope, passed per seed.

The separate staged run passes **1/1 → 1/1 → 1/1** in both variants: tentative at backfill, an actual request when the email arrives (not a promise), then owner-confirmed date and scope. Each stage separately extracts from the corpus slice available at that point. This is not a measurement of incremental sync.

## Stress checks

The offline unit suite checks a flood of 10,000 declared copies, insufficient versus independent evidence, attendee limits, explicit owner corrections under reversed input order, stale and modified evidence, over-budget citations, privacy-tag inheritance, and forgetting across generated files followed by a rebuild. Forget does not erase the original input, user-copied files, or storage snapshots.

The raw scale runner reruns the 12 anchor retrieval queries without model answering on seeded corpora of 100, 1,000, and 10,000 records. Hybrid retrieval medians were **0.28, 1.57, and 17.82 ms** with Recall@8 of **0.818** at each size. A separate engine replay expands **model-produced** proposals from seed 42 into disjoint namespaces:

| Source records | Artifact rebuild / index | Artifact hybrid median / max |
|---|---:|---:|
| 1,000 | 28 / 111 ms | 0.78 / 1.24 ms |
| 10,000 | 293 / 124 ms | 7.53 / 26.11 ms |
| 100,000 | 3,658 / 1,610 ms | 112.71 / 167.85 ms |

All three engine replays matched under reversed input order. The replay expands existing proposals; it does not measure LLM extraction, answer quality, or graph systems at these larger sizes.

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

# For the paid runs, set OPENROUTER_API_KEY in your environment first.
for seed in 42 97; do
  python -m benchmarks.fixture --expanded --size 1000 --seed "$seed" "$OUT/$seed/fixture"
  for system in local loop; do
    python -m benchmarks.run --expanded --size 1000 --seed "$seed" --systems "$system" \
      --embeddings "$MODEL_DIR" --output "$OUT/$seed"
  done
done
python -m benchmarks.run --systems scale --embeddings "$MODEL_DIR" --output "$OUT/42"
python -m benchmarks.run --systems replay --embeddings "$MODEL_DIR" --output "$OUT/42"
```

For the additional systems, use an isolated environment and a disposable local database:

```sh
python -m venv .compare-venv
.compare-venv/bin/python -m pip install -e '.[search]' mem0ai==1.0.11 graphiti-core==0.32.1
docker run --rm -d --name contexify-neo4j -p 127.0.0.1:17687:7687 \
  -e NEO4J_AUTH=none neo4j:5.26-community
# Wait until "Started." appears in docker logs contexify-neo4j.
for seed in 42 97; do
  for system in mem0 graphiti; do
    .compare-venv/bin/python -m benchmarks.run --expanded --size 1000 --seed "$seed" \
      --mem0-workers 8 --systems "$system" --embeddings "$MODEL_DIR" --output "$OUT/$seed"
  done
done
docker stop contexify-neo4j
python -m benchmarks.report "$OUT" 42 97
```

The runner writes per-task answers, source references, pass flags, aggregate metrics, and timing as JSON. Treat its task and replay reports as diagnostics: the persona and the rubric are small, not independent or held out, and not a basis for claiming general superiority. The answering model receives no action tools. The negative privacy result does not audit all routes or provide an access-control guarantee.

For the incremental comparison, use fresh output directories and start Neo4j as above:

```sh
OUT=.benchmark-runs/timeline-reproduction
for seed in 42 97; do
  python -m benchmarks.timeline --seed "$seed" "$OUT/$seed/fixture"
  python -m benchmarks.run --timeline --systems local --size 1000 --seed "$seed" \
    --embeddings "$MODEL_DIR" --output "$OUT/$seed"
  for system in mem0 graphiti; do
    .compare-venv/bin/python -m benchmarks.run --timeline --systems "$system" --size 1000 \
      --seed "$seed" --mem0-workers 8 --embeddings "$MODEL_DIR" --output "$OUT/$seed"
  done
done
python -m benchmarks.report --timeline "$OUT" 42 97
docker stop contexify-neo4j
```
