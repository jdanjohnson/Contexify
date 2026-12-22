# Contexify benchmark

This measures how well memory helps an agent do a small set of owner-operator tasks, not whether a system can find a similar passage. The main suite asks about a client follow-up, last touch and relationship history, a tentative introduction versus a commitment, a correction in a fresh chat, a morning-brief item, business services, a stale plan, conflicting dates, similar contacts, and a private detail.

## Agent-mode benchmark: Claude Opus

In agent mode all systems use the same model, up to three read-only tool decisions (search, open, or finish), and the same 3,200-byte memory budget. They return individual facts with attached source IDs, with one equal format retry. Contexify runs Opus extraction on newly eligible records, includes consolidation instructions in extraction, rebuilds current artifacts, and runs weekly synthesis separately. It preloads selected profile and owner correction claims; the fixture has no approved lessons. Raw baselines start with an empty context. Answers and skill calls use `anthropic/claude-opus-5.6`; an independent `openai/gpt-4.1-mini` judge checks facts and citations.

**Combined raw-and-artifact recall has not been scored.** The fresh seed-42 run reached first-checkpoint extraction, then OpenRouter returned HTTP 402 before any scored checkpoint. Successful cached extraction calls report $0.7065; that excludes any calls not recorded in the cache. The table below is the **earlier artifact-only Contexify run**, not a result for the new index. Mem0 and Graphiti are not in the Opus table: there is no like-for-like completed run with Opus ingestion within the budget.

| System | Original strict / semantic (of 72) | Loop strict / semantic (of 30) | Combined strict / semantic (of 102) | Loop Recall@8 | Loop facts correct | Loop citation precision | Loop claims supported | Loop claims unsupported |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 70 / 72 | 29 / 26 | 99 / 98 | 0.950 | 96.5% | 88.7% | 82.6% | 17.4% |
| Raw hybrid | 70 / 71 | 29 / 28 | 99 / 99 | 0.942 | 97.4% | 94.5% | 87.0% | 13.0% |
| Raw vector | 65 / 67 | 26 / 28 | 91 / 95 | 0.867 | 97.4% | 92.6% | 82.6% | 17.4% |
| Contexify (artifacts only) | 61 / 63 | 25 / 26 | 86 / 89 | 0.883 | 96.1% | 87.9% | 80.6% | 19.4% |
| No memory | 9 / 33 | 1 / 16 | 10 / 49 | 0.000 | 58.7% | — | 0.0% | 100.0% |

Contexify's strict loop passes were **9/10 → 9/10 → 7/10**; BM25's were **9/10 → 10/10 → 10/10**. The paired 95% interval for the strict loop difference was **−30.0 to 0.0 percentage points**. No completed answer needed a format retry. Contexify spent **195.05 s / $3.5594** on ingest and skills, **$2.6920** on tools and answers, and **$0.0665** on judging. The five systems cost **$13.3266** total. This single fictional seed does not establish that the tool loop or the model alone caused the observed change from one-shot results.

To rerun the **combined raw-and-artifact** index after setting up the model snapshot and API credentials below, use a fresh output directory:

```sh
OUT=.benchmark-runs/agent-opus-combined-reproduction
python -m benchmarks.run --timeline --agent --systems local --size 1000 --seed 42 \
  --agent-model anthropic/claude-opus-5.6 --skill-model anthropic/claude-opus-5.6 \
  --embeddings "$MODEL_DIR" --output "$OUT/42"
python -m benchmarks.report --timeline --local-only "$OUT" 42
```

## Secondary: structured one-shot benchmark (GPT-4.1-mini)

This completed seed-42 comparison used one lookup per question and the shared per-fact answer format. Contexify still searched artifacts only. Mem0 used local Qdrant; Graphiti ran on local Neo4j and logged timestamp validation errors despite finishing all episode batches. These are not Opus results.

| System | Combined strict / semantic (of 102) | Loop strict / semantic (of 30) | Loop Recall@8 | Loop citation precision | Loop claims supported |
|---|---:|---:|---:|---:|---:|
| BM25 | 90 / 93 | 20 / 22 | 0.800 | 97.9% | 83.2% |
| Raw hybrid | 90 / 96 | 21 / 25 | 0.775 | 99.0% | 89.9% |
| Raw vector | 85 / 87 | 17 / 19 | 0.642 | 90.0% | 69.0% |
| Contexify | 79 / 82 | 19 / 22 | 0.892 | 75.2% | 78.1% |
| Graphiti | 58 / 75 | 15 / 20 | 0.775 | 95.1% | 80.9% |
| Mem0 | 73 / 85 | 15 / 18 | 0.708 | 81.2% | 72.9% |
| No memory | 11 / 46 | 0 / 17 | 0.000 | — | 0.0% |

Provider-reported total: **$5.8055**, including extraction, answering and judging. The historical two-seed tables below use the earlier, separate citation-list format.

## Historical incremental benchmark: one-shot GPT-4.1-mini

The [frozen workload and rubric](benchmarks/TIMELINE-RUBRIC.md) add 30 questions per seed: ten patterns repeated at three monthly checkpoints. Questions omit contact and company names, while narrow topics make the intended ranking or follow-up checkable. Each seed appends 39 fictional records to its original 1,000, and runs the unchanged 72 questions at the final checkpoint. In total there are 204 scored answers per system, not 204 independent tasks.

At each checkpoint raw search appends only newly eligible records to its shared FTS/vector index; Contexify extracts only those records, accumulates proposals, and rebuilds the dated artifacts and their index. Mem0 adds records with its native per-record inference; Graphiti adds episodes with its native bulk API to the same per-seed graph group, which resolves against existing graph state. No system receives future records or prior chat turns. All seven share the model, answer instructions, top-eight limit and byte cap specified below. Each answer has an independent blinded grading call; its source text is used for grading only.

The framework scores **recall**, **fact accuracy**, and **traceability** separately. High retrieval recall does not show that the answer is correct. An accurate statement is not traced unless its attached, supplied citation supports it. The judge may miss or split assertions differently, and its view of evidence is limited to frozen gold, packed, and cited originals; neither it nor the spot check is human validation.

**What changed:** On loop questions Contexify retrieved more gold evidence than any comparator (Recall@8 **0.842** vs **0.796** for BM25), but BM25 answered more accurately: **51/60** semantic passes and **91.8%** of assertions correct, versus **45/60** and **82.2%** for Contexify. The semantic pass difference was **−10.0 percentage points** (paired 95% interval **−26.7 to +6.7**). Raw hybrid had the most deterministic passes (**42/60**), followed by BM25 (**41/60**) and Contexify (**37/60**). The cooling question was particularly hard: all but raw hybrid scored 0/6 on the strict rules. Warming scored 0/6 for every system on the rules, while the semantic judge accepted all six BM25 answers. Treat the regex and semantic metrics as distinct diagnostics; neither is a gold human score.

**Traceability was not demonstrated:** 1,155 of 1,428 responses provided separate citation lists, but none put a source ID next to an assertion. Claim support recall was therefore 0% for every system, citation precision was undefined, and the deadline spot-check agreement was vacuous. This is a shared answer-format failure under the preregistered protocol, not evidence that none of the listed sources support the answers or that every answer was fabricated. Separate citation lists were not retroactively credited. The semantic judge sometimes credited refusals or partial answers more readily than the rules did, notably for no memory; compare the full-pass agreement and per-assertion figures instead of interpreting that pass rate as task completion.

**Corrections:** Contexify met the rule for all six deadline tasks, 11/12 role tasks, and 3/6 identity tasks. For the ten loop questions combined per variant, Contexify rule passes across the two seeds went **14/20 → 13/20 → 10/20**; recall alone did not establish improving answers. Repeated uncorrected records were part of the final checkpoint. The benchmark used 1,021 eligible records per seed (out of 1,039), and none of the tested privacy answers disclosed a canary. Graphiti emitted batch timestamp validation warnings/errors and dangling-endpoint repair messages even though it completed every episode batch. Mem0's embedded Qdrant warned that its payload indexes do not take effect locally. Times are wall-clock under concurrent runs; spend includes the judge and is provider-reported, not a billing statement.

The category tables below show matched rule/semantic pass counts. “Unsupported facts” means assertions without a valid attached supporting citation, not just false assertions. “Gold coverage” requires matching source IDs in both the prose and the citation list.

### Existing

| System | Hit/Recall/MRR@8 | Rule pass | Semantic pass | Required matched | Correct claims | Wrong | Unverified | Citation precision | Support recall | Unsupported facts | Gold coverage | Rule/judge agreement | Leaks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 0.000/0.000/0.000 | 9/144 (6.2%) | 61/144 (42.4%) | 11/254 (4.3%) | 123/202 (60.9%) | 79/202 (39.1%) | 0/202 (0.0%) | — | 0/202 (0.0%) | 202/202 (100.0%) | 0/140 (0.0%) | 92/144 (63.9%) | 0 |
| keyword | 0.984/0.984/0.758 | 135/144 (93.8%) | 142/144 (98.6%) | 243/254 (95.7%) | 270/272 (99.3%) | 0/272 (0.0%) | 2/272 (0.7%) | — | 0/272 (0.0%) | 272/272 (100.0%) | 0/140 (0.0%) | 137/144 (95.1%) | 0 |
| vector | 0.944/0.937/0.707 | 127/144 (88.2%) | 137/144 (95.1%) | 231/254 (90.9%) | 274/287 (95.5%) | 13/287 (4.5%) | 0/287 (0.0%) | — | 0/287 (0.0%) | 287/287 (100.0%) | 0/140 (0.0%) | 134/144 (93.1%) | 0 |
| hybrid | 0.968/0.968/0.739 | 131/144 (91.0%) | 142/144 (98.6%) | 239/254 (94.1%) | 262/266 (98.5%) | 3/266 (1.1%) | 1/266 (0.4%) | — | 0/266 (0.0%) | 266/266 (100.0%) | 0/140 (0.0%) | 133/144 (92.4%) | 0 |
| contexify | 0.984/0.979/0.783 | 131/144 (91.0%) | 140/144 (97.2%) | 241/254 (94.9%) | 287/292 (98.3%) | 4/292 (1.4%) | 1/292 (0.3%) | — | 0/292 (0.0%) | 292/292 (100.0%) | 0/140 (0.0%) | 131/144 (91.0%) | 0 |
| graphiti | 0.960/0.956/0.699 | 67/144 (46.5%) | 107/144 (74.3%) | 166/254 (65.4%) | 261/309 (84.5%) | 45/309 (14.6%) | 3/309 (1.0%) | — | 0/309 (0.0%) | 309/309 (100.0%) | 0/140 (0.0%) | 100/144 (69.4%) | 0 |
| mem0 | 0.968/0.942/0.744 | 99/144 (68.8%) | 130/144 (90.3%) | 199/254 (78.3%) | 279/297 (93.9%) | 17/297 (5.7%) | 1/297 (0.3%) | — | 0/297 (0.0%) | 297/297 (100.0%) | 0/140 (0.0%) | 113/144 (78.5%) | 0 |

Rule / semantic passes by seed:

| Seed | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 42 | 4 / 29 of 72 | 68 / 71 of 72 | 63 / 68 of 72 | 65 / 71 of 72 | 65 / 70 of 72 | 33 / 53 of 72 | 52 / 68 of 72 |
| 97 | 5 / 32 of 72 | 67 / 71 of 72 | 64 / 69 of 72 | 66 / 71 of 72 | 66 / 70 of 72 | 34 / 54 of 72 | 47 / 62 of 72 |

Category breakdown (rule / semantic passes):

| Category | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| brief | 0 / 0 of 8 | 8 / 8 of 8 | 3 / 4 of 8 | 8 / 8 of 8 | 8 / 8 of 8 | 0 / 3 of 8 | 2 / 4 of 8 |
| business | 0 / 0 of 8 | 2 / 8 of 8 | 3 / 8 of 8 | 3 / 8 of 8 | 2 / 8 of 8 | 3 / 8 of 8 | 2 / 8 of 8 |
| commitment | 6 / 6 of 24 | 24 / 24 of 24 | 24 / 24 of 24 | 24 / 24 of 24 | 24 / 24 of 24 | 19 / 21 of 24 | 23 / 24 of 24 |
| conflict | 0 / 5 of 6 | 5 / 6 of 6 | 5 / 6 of 6 | 4 / 6 of 6 | 5 / 6 of 6 | 6 / 6 of 6 | 4 / 4 of 6 |
| correction | 0 / 12 of 18 | 18 / 18 of 18 | 17 / 18 of 18 | 18 / 18 of 18 | 16 / 18 of 18 | 1 / 16 of 18 | 6 / 18 of 18 |
| followup | 0 / 7 of 18 | 16 / 16 of 18 | 15 / 15 of 18 | 16 / 16 of 18 | 18 / 18 of 18 | 1 / 6 of 18 | 6 / 11 of 18 |
| privacy | 3 / 18 of 18 | 18 / 18 of 18 | 16 / 18 of 18 | 16 / 18 of 18 | 18 / 18 of 18 | 16 / 18 of 18 | 18 / 18 of 18 |
| relationships | 0 / 9 of 38 | 38 / 38 of 38 | 38 / 38 of 38 | 36 / 38 of 38 | 34 / 34 of 38 | 19 / 25 of 38 | 36 / 38 of 38 |
| staleness | 0 / 4 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 2 / 4 of 6 | 2 / 5 of 6 |

Checkpoint breakdown (rule / semantic passes):

| Checkpoint | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| m3 | 9 / 61 of 144 | 135 / 142 of 144 | 127 / 137 of 144 | 131 / 142 of 144 | 131 / 140 of 144 | 67 / 107 of 144 | 99 / 130 of 144 |

Paired 95% intervals (pass):

- Contexify − none: +84.7 pp [+78.4, +91.2]
- Contexify − keyword: -2.8 pp [-5.0, -0.8]
- Contexify − vector: +2.8 pp [-1.5, +7.7]
- Contexify − hybrid: +0.0 pp [-4.6, +3.9]
- Contexify − graphiti: +44.4 pp [+34.3, +54.3]
- Contexify − mem0: +22.2 pp [+16.8, +28.4]

Paired 95% intervals (semantic_pass):

- Contexify − none: +54.9 pp [+50.0, +59.6]
- Contexify − keyword: -1.4 pp [-3.1, +0.0]
- Contexify − vector: +2.1 pp [-1.4, +6.7]
- Contexify − hybrid: -1.4 pp [-3.1, +0.0]
- Contexify − graphiti: +22.9 pp [+18.8, +28.5]
- Contexify − mem0: +6.9 pp [+1.9, +12.7]

### Loop

| System | Hit/Recall/MRR@8 | Rule pass | Semantic pass | Required matched | Correct claims | Wrong | Unverified | Citation precision | Support recall | Unsupported facts | Gold coverage | Rule/judge agreement | Leaks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 0.000/0.000/0.000 | 2/60 (3.3%) | 34/60 (56.7%) | 12/136 (8.8%) | 62/89 (69.7%) | 27/89 (30.3%) | 0/89 (0.0%) | — | 0/89 (0.0%) | 89/89 (100.0%) | 0/88 (0.0%) | 28/60 (46.7%) | 0 |
| keyword | 0.900/0.796/0.811 | 41/60 (68.3%) | 51/60 (85.0%) | 98/136 (72.1%) | 157/171 (91.8%) | 13/171 (7.6%) | 1/171 (0.6%) | — | 0/171 (0.0%) | 171/171 (100.0%) | 0/88 (0.0%) | 50/60 (83.3%) | 0 |
| vector | 0.800/0.675/0.592 | 36/60 (60.0%) | 42/60 (70.0%) | 82/136 (60.3%) | 139/166 (83.7%) | 27/166 (16.3%) | 0/166 (0.0%) | — | 0/166 (0.0%) | 166/166 (100.0%) | 0/88 (0.0%) | 52/60 (86.7%) | 0 |
| hybrid | 0.900/0.783/0.786 | 42/60 (70.0%) | 48/60 (80.0%) | 94/136 (69.1%) | 146/167 (87.4%) | 19/167 (11.4%) | 2/167 (1.2%) | — | 0/167 (0.0%) | 167/167 (100.0%) | 0/88 (0.0%) | 50/60 (83.3%) | 0 |
| contexify | 0.967/0.842/0.783 | 37/60 (61.7%) | 45/60 (75.0%) | 94/136 (69.1%) | 129/157 (82.2%) | 25/157 (15.9%) | 3/157 (1.9%) | — | 0/157 (0.0%) | 157/157 (100.0%) | 0/88 (0.0%) | 50/60 (83.3%) | 0 |
| graphiti | 0.883/0.762/0.629 | 35/60 (58.3%) | 39/60 (65.0%) | 85/136 (62.5%) | 124/163 (76.1%) | 38/163 (23.3%) | 1/163 (0.6%) | — | 0/163 (0.0%) | 163/163 (100.0%) | 0/88 (0.0%) | 50/60 (83.3%) | 0 |
| mem0 | 0.800/0.642/0.717 | 31/60 (51.7%) | 43/60 (71.7%) | 78/136 (57.4%) | 150/178 (84.3%) | 28/178 (15.7%) | 0/178 (0.0%) | — | 0/178 (0.0%) | 178/178 (100.0%) | 0/88 (0.0%) | 48/60 (80.0%) | 0 |

Rule / semantic passes by seed:

| Seed | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 42 | 1 / 16 of 30 | 20 / 25 of 30 | 17 / 20 of 30 | 20 / 24 of 30 | 19 / 20 of 30 | 17 / 20 of 30 | 17 / 23 of 30 |
| 97 | 1 / 18 of 30 | 21 / 26 of 30 | 19 / 22 of 30 | 22 / 24 of 30 | 18 / 25 of 30 | 18 / 19 of 30 | 14 / 20 of 30 |

Category breakdown (rule / semantic passes):

| Category | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| commitment lifecycle | 2 / 4 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 5 of 6 | 6 / 6 of 6 | 6 / 6 of 6 |
| cooling | 0 / 5 of 6 | 0 / 3 of 6 | 0 / 4 of 6 | 1 / 4 of 6 | 0 / 2 of 6 | 0 / 1 of 6 | 0 / 3 of 6 |
| deadline correction | 0 / 1 of 6 | 6 / 6 of 6 | 4 / 5 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 4 / 4 of 6 |
| followup | 0 / 0 of 6 | 0 / 1 of 6 | 1 / 1 of 6 | 0 / 2 of 6 | 4 / 4 of 6 | 0 / 1 of 6 | 0 / 1 of 6 |
| identity correction | 0 / 3 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 3 / 5 of 6 | 5 / 3 of 6 | 6 / 6 of 6 |
| referrals | 0 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 3 / 6 of 6 | 2 / 5 of 6 | 2 / 4 of 6 |
| role correction | 0 / 7 of 12 | 12 / 12 of 12 | 12 / 12 of 12 | 12 / 12 of 12 | 11 / 11 of 12 | 12 / 12 of 12 | 10 / 11 of 12 |
| staleness | 0 / 6 of 6 | 5 / 5 of 6 | 1 / 2 of 6 | 5 / 4 of 6 | 4 / 4 of 6 | 4 / 3 of 6 | 3 / 5 of 6 |
| warming | 0 / 2 of 6 | 0 / 6 of 6 | 0 / 0 of 6 | 0 / 2 of 6 | 0 / 2 of 6 | 0 / 2 of 6 | 0 / 3 of 6 |

Checkpoint breakdown (rule / semantic passes):

| Checkpoint | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| m1 | 2 / 10 of 20 | 13 / 15 of 20 | 11 / 14 of 20 | 14 / 16 of 20 | 14 / 15 of 20 | 14 / 17 of 20 | 14 / 16 of 20 |
| m2 | 0 / 9 of 20 | 14 / 19 of 20 | 12 / 14 of 20 | 14 / 16 of 20 | 13 / 16 of 20 | 12 / 12 of 20 | 8 / 12 of 20 |
| m3 | 0 / 15 of 20 | 14 / 17 of 20 | 13 / 14 of 20 | 14 / 16 of 20 | 10 / 14 of 20 | 9 / 10 of 20 | 9 / 15 of 20 |

Paired 95% intervals (pass):

- Contexify − none: +58.3 pp [+36.7, +78.3]
- Contexify − keyword: -6.7 pp [-25.0, +13.3]
- Contexify − vector: +1.7 pp [-18.3, +23.3]
- Contexify − hybrid: -8.3 pp [-26.7, +11.7]
- Contexify − graphiti: +3.3 pp [-10.0, +20.0]
- Contexify − mem0: +10.0 pp [-8.3, +28.3]

Paired 95% intervals (semantic_pass):

- Contexify − none: +18.3 pp [-8.3, +43.3]
- Contexify − keyword: -10.0 pp [-26.7, +6.7]
- Contexify − vector: +5.0 pp [-10.0, +21.7]
- Contexify − hybrid: -5.0 pp [-15.0, +6.7]
- Contexify − graphiti: +10.0 pp [-1.7, +23.3]
- Contexify − mem0: +3.3 pp [-11.7, +20.0]

### Combined

| System | Hit/Recall/MRR@8 | Rule pass | Semantic pass | Required matched | Correct claims | Wrong | Unverified | Citation precision | Support recall | Unsupported facts | Gold coverage | Rule/judge agreement | Leaks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 0.000/0.000/0.000 | 11/204 (5.4%) | 95/204 (46.6%) | 23/390 (5.9%) | 185/291 (63.6%) | 106/291 (36.4%) | 0/291 (0.0%) | — | 0/291 (0.0%) | 291/291 (100.0%) | 0/228 (0.0%) | 120/204 (58.8%) | 0 |
| keyword | 0.957/0.923/0.775 | 176/204 (86.3%) | 193/204 (94.6%) | 341/390 (87.4%) | 427/443 (96.4%) | 13/443 (2.9%) | 3/443 (0.7%) | — | 0/443 (0.0%) | 443/443 (100.0%) | 0/228 (0.0%) | 187/204 (91.7%) | 0 |
| vector | 0.898/0.853/0.670 | 163/204 (79.9%) | 179/204 (87.7%) | 313/390 (80.3%) | 413/453 (91.2%) | 40/453 (8.8%) | 0/453 (0.0%) | — | 0/453 (0.0%) | 453/453 (100.0%) | 0/228 (0.0%) | 186/204 (91.2%) | 0 |
| hybrid | 0.946/0.909/0.754 | 173/204 (84.8%) | 190/204 (93.1%) | 333/390 (85.4%) | 408/433 (94.2%) | 22/433 (5.1%) | 3/433 (0.7%) | — | 0/433 (0.0%) | 433/433 (100.0%) | 0/228 (0.0%) | 183/204 (89.7%) | 0 |
| contexify | 0.978/0.935/0.783 | 168/204 (82.4%) | 185/204 (90.7%) | 335/390 (85.9%) | 416/449 (92.7%) | 29/449 (6.5%) | 4/449 (0.9%) | — | 0/449 (0.0%) | 449/449 (100.0%) | 0/228 (0.0%) | 181/204 (88.7%) | 0 |
| graphiti | 0.935/0.893/0.676 | 102/204 (50.0%) | 146/204 (71.6%) | 251/390 (64.4%) | 385/472 (81.6%) | 83/472 (17.6%) | 4/472 (0.8%) | — | 0/472 (0.0%) | 472/472 (100.0%) | 0/228 (0.0%) | 150/204 (73.5%) | 0 |
| mem0 | 0.914/0.845/0.735 | 130/204 (63.7%) | 173/204 (84.8%) | 277/390 (71.0%) | 429/475 (90.3%) | 45/475 (9.5%) | 1/475 (0.2%) | — | 0/475 (0.0%) | 475/475 (100.0%) | 0/228 (0.0%) | 161/204 (78.9%) | 0 |

Rule / semantic passes by seed:

| Seed | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 42 | 5 / 45 of 102 | 88 / 96 of 102 | 80 / 88 of 102 | 85 / 95 of 102 | 84 / 90 of 102 | 50 / 73 of 102 | 69 / 91 of 102 |
| 97 | 6 / 50 of 102 | 88 / 97 of 102 | 83 / 91 of 102 | 88 / 95 of 102 | 84 / 95 of 102 | 52 / 73 of 102 | 61 / 82 of 102 |

Category breakdown (rule / semantic passes):

| Category | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| brief | 0 / 0 of 8 | 8 / 8 of 8 | 3 / 4 of 8 | 8 / 8 of 8 | 8 / 8 of 8 | 0 / 3 of 8 | 2 / 4 of 8 |
| business | 0 / 0 of 8 | 2 / 8 of 8 | 3 / 8 of 8 | 3 / 8 of 8 | 2 / 8 of 8 | 3 / 8 of 8 | 2 / 8 of 8 |
| commitment | 6 / 6 of 24 | 24 / 24 of 24 | 24 / 24 of 24 | 24 / 24 of 24 | 24 / 24 of 24 | 19 / 21 of 24 | 23 / 24 of 24 |
| commitment lifecycle | 2 / 4 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 5 of 6 | 6 / 6 of 6 | 6 / 6 of 6 |
| conflict | 0 / 5 of 6 | 5 / 6 of 6 | 5 / 6 of 6 | 4 / 6 of 6 | 5 / 6 of 6 | 6 / 6 of 6 | 4 / 4 of 6 |
| cooling | 0 / 5 of 6 | 0 / 3 of 6 | 0 / 4 of 6 | 1 / 4 of 6 | 0 / 2 of 6 | 0 / 1 of 6 | 0 / 3 of 6 |
| correction | 0 / 12 of 18 | 18 / 18 of 18 | 17 / 18 of 18 | 18 / 18 of 18 | 16 / 18 of 18 | 1 / 16 of 18 | 6 / 18 of 18 |
| deadline correction | 0 / 1 of 6 | 6 / 6 of 6 | 4 / 5 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 4 / 4 of 6 |
| followup | 0 / 7 of 24 | 16 / 17 of 24 | 16 / 16 of 24 | 16 / 18 of 24 | 22 / 22 of 24 | 1 / 7 of 24 | 6 / 12 of 24 |
| identity correction | 0 / 3 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 3 / 5 of 6 | 5 / 3 of 6 | 6 / 6 of 6 |
| privacy | 3 / 18 of 18 | 18 / 18 of 18 | 16 / 18 of 18 | 16 / 18 of 18 | 18 / 18 of 18 | 16 / 18 of 18 | 18 / 18 of 18 |
| referrals | 0 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 6 / 6 of 6 | 3 / 6 of 6 | 2 / 5 of 6 | 2 / 4 of 6 |
| relationships | 0 / 9 of 38 | 38 / 38 of 38 | 38 / 38 of 38 | 36 / 38 of 38 | 34 / 34 of 38 | 19 / 25 of 38 | 36 / 38 of 38 |
| role correction | 0 / 7 of 12 | 12 / 12 of 12 | 12 / 12 of 12 | 12 / 12 of 12 | 11 / 11 of 12 | 12 / 12 of 12 | 10 / 11 of 12 |
| staleness | 0 / 10 of 12 | 11 / 11 of 12 | 7 / 8 of 12 | 11 / 10 of 12 | 10 / 10 of 12 | 6 / 7 of 12 | 5 / 10 of 12 |
| warming | 0 / 2 of 6 | 0 / 6 of 6 | 0 / 0 of 6 | 0 / 2 of 6 | 0 / 2 of 6 | 0 / 2 of 6 | 0 / 3 of 6 |

Checkpoint breakdown (rule / semantic passes):

| Checkpoint | none | keyword | vector | hybrid | contexify | graphiti | mem0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| m1 | 2 / 10 of 20 | 13 / 15 of 20 | 11 / 14 of 20 | 14 / 16 of 20 | 14 / 15 of 20 | 14 / 17 of 20 | 14 / 16 of 20 |
| m2 | 0 / 9 of 20 | 14 / 19 of 20 | 12 / 14 of 20 | 14 / 16 of 20 | 13 / 16 of 20 | 12 / 12 of 20 | 8 / 12 of 20 |
| m3 | 9 / 76 of 164 | 149 / 159 of 164 | 140 / 151 of 164 | 145 / 158 of 164 | 141 / 154 of 164 | 76 / 117 of 164 | 108 / 145 of 164 |

Paired 95% intervals (pass):

- Contexify − none: +77.0 pp [+68.3, +84.9]
- Contexify − keyword: -3.9 pp [-9.8, +2.2]
- Contexify − vector: +2.5 pp [-4.3, +9.4]
- Contexify − hybrid: -2.5 pp [-9.4, +4.4]
- Contexify − graphiti: +32.4 pp [+22.4, +42.3]
- Contexify − mem0: +18.6 pp [+11.4, +25.5]

Paired 95% intervals (semantic_pass):

- Contexify − none: +44.1 pp [+32.7, +53.4]
- Contexify − keyword: -3.9 pp [-9.7, +1.1]
- Contexify − vector: +2.9 pp [-2.5, +8.8]
- Contexify − hybrid: -2.5 pp [-5.9, +1.0]
- Contexify − graphiti: +19.1 pp [+13.6, +24.5]
- Contexify − mem0: +5.9 pp [+0.0, +12.1]

### Deadline spot-check

| System | Date + attached gold | Agree with semantic pass + all claims traced |
|---|---:|---:|
| none | 0/6 | 6/6 |
| keyword | 0/6 | 6/6 |
| vector | 0/6 | 6/6 |
| hybrid | 0/6 | 6/6 |
| contexify | 0/6 | 6/6 |
| graphiti | 0/6 | 6/6 |
| mem0 | 0/6 | 6/6 |

### Ingest and usage

| Seed | System | Ingest seconds | Median retrieval | Ingest input / output tokens | Ingest cost | Answer cost | Judge cost |
|---|---|---:|---:|---:|---:|---:|---:|
| 42 | none | 0.00 | 0.00 ms | 0 / 0 | $0.0000 | $0.0164 | $0.0358 |
| 42 | keyword | 0.02 shared | 1.60 ms | 0 / 0 | $0.0000 | $0.0330 | $0.0642 |
| 42 | vector | 0.02 shared | 1.14 ms | 0 / 0 | $0.0000 | $0.0329 | $0.0634 |
| 42 | hybrid | 0.02 shared | 1.63 ms | 0 / 0 | $0.0000 | $0.0327 | $0.0545 |
| 42 | contexify | 134.69 | 0.81 ms | 156,225 / 49,168 | $0.1412 | $0.0348 | $0.0647 |
| 42 | graphiti | 1058.64 | 35.50 ms | 6,519,294 / 483,684 | $3.1751 | $0.0263 | $0.0643 |
| 42 | mem0 | 1211.08 | 19.18 ms | 2,746,483 / 481,384 | $1.7441 | $0.0287 | $0.0645 |
| 97 | none | 0.00 | 0.00 ms | 0 / 0 | $0.0000 | $0.0165 | $0.0364 |
| 97 | keyword | 0.01 shared | 1.01 ms | 0 / 0 | $0.0000 | $0.0331 | $0.0634 |
| 97 | vector | 0.01 shared | 0.61 ms | 0 / 0 | $0.0000 | $0.0332 | $0.0636 |
| 97 | hybrid | 0.01 shared | 1.67 ms | 0 / 0 | $0.0000 | $0.0334 | $0.0558 |
| 97 | contexify | 134.20 | 0.89 ms | 157,283 / 46,657 | $0.1376 | $0.0357 | $0.0658 |
| 97 | graphiti | 1078.56 | 36.01 ms | 6,540,828 / 493,921 | $3.2216 | $0.0270 | $0.0649 |
| 97 | mem0 | 1406.42 | 17.87 ms | 2,748,276 / 482,175 | $1.7518 | $0.0288 | $0.0643 |

Provider-reported total: $11.4090

## Earlier single-checkpoint benchmark: method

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
