"""Adapters for self-hosted Mem0 and Graphiti, using the same answer model and local vectors."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from threading import RLock
from time import perf_counter
from uuid import uuid4

from contexify.memory import utc
from contexify.search import Document

from .llm import API_BASE
from .run import LIMIT, usage


def capture(response, records):
    if response.is_success:
        data = response.json()
        if data.get("usage"):
            records.append({"usage": data["usage"]})


@contextmanager
def mem0_store(args, model):
    os.environ["MEM0_TELEMETRY"] = "False"
    from httpx import Client
    from mem0 import Memory
    from mem0.configs.base import MemoryConfig
    from mem0.utils.factory import EmbedderFactory
    from openai import OpenAI
    from qdrant_client import QdrantClient
    from unittest.mock import patch

    class Embed:
        def embed(self, text, memory_action=None):
            return model.encode([text])[0].tolist()

    records = []

    def hook(response):
        response.read()
        capture(response, records)

    history = args.output / "mem0" / f"{uuid4().hex}.sqlite"
    history.parent.mkdir(parents=True, exist_ok=True)
    class LockedLocalQdrant(QdrantClient):
        lock = RLock()

        def __getattribute__(self, name):
            operation = super().__getattribute__(name)
            if name not in {"query_points", "upsert", "retrieve", "delete", "scroll", "set_payload",
                            "update_vectors"}:
                return operation

            def locked(*args, **kwargs):
                with self.lock:
                    return operation(*args, **kwargs)

            return locked

    vector_store = LockedLocalQdrant(location=":memory:", force_disable_check_same_thread=True)
    dimensions = len(Embed().embed("fixture"))
    config = MemoryConfig(
        llm={"provider": "openai", "config": {"model": args.model, "temperature": 0, "max_tokens": 1600}},
        vector_store={"provider": "qdrant", "config": {
            "collection_name": "contexify_eval", "embedding_model_dims": dimensions, "client": vector_store,
        }},
        history_db_path=str(history),
    )
    options = dict(api_key=os.environ["OPENROUTER_API_KEY"], base_url=API_BASE, timeout=100)
    with Client(event_hooks={"response": [hook]}, timeout=100) as http:
        with patch.object(EmbedderFactory, "create", return_value=Embed()):
            memory = Memory(config)
        memory.llm.client.close()
        memory.llm.client = OpenAI(**options, http_client=http)
        def add_record(row):
            memory.add(f"{row['observed'][:10]} · {row['kind']} · {row['text']}", user_id="fictional-owner",
                       metadata={"source_id": row["id"]}, infer=True)

        def ingest(sources):
            offset, start = len(records), perf_counter()
            with ThreadPoolExecutor(max_workers=args.mem0_workers) as pool:
                for i in range(0, len(sources), args.mem0_workers):
                    list(pool.map(add_record, sources[i:i + args.mem0_workers]))
                    n = min(i + args.mem0_workers, len(sources))
                    if i // 50 != n // 50 or n == len(sources):
                        print(f"Mem0 ingested {n}/{len(sources)} records", flush=True)
            return {"ingest_seconds": perf_counter() - start, "ingest_usage": usage(records[offset:])}

        def lookup(query):
            rows = memory.search(query, user_id="fictional-owner", limit=LIMIT, rerank=False)["results"]
            return [Document(str(row["id"]), row["memory"], ((row["metadata"] or {})["source_id"],))
                    for row in rows if (row.get("metadata") or {}).get("source_id")]

        try:
            yield ingest, lookup
        finally:
            vector_store.close()


@contextmanager
def graphiti_store(args, model):
    os.environ["GRAPHITI_TELEMETRY_ENABLED"] = "false"
    from graphiti_core import Graphiti
    from graphiti_core.cross_encoder.client import CrossEncoderClient
    from graphiti_core.embedder.client import EmbedderClient
    from graphiti_core.llm_client.config import LLMConfig
    from graphiti_core.llm_client.openai_generic_client import OpenAIGenericClient
    from graphiti_core.nodes import EpisodeType
    from graphiti_core.utils.bulk_utils import RawEpisode
    from httpx import AsyncClient
    from openai import AsyncOpenAI

    class Embed(EmbedderClient):
        async def create(self, input_data):
            text = input_data if isinstance(input_data, str) else " ".join(input_data)
            return model.encode([text])[0].tolist()

        async def create_batch(self, input_data_list):
            return model.encode(input_data_list).tolist()

    class Rank(CrossEncoderClient):
        async def rank(self, query, passages):
            query_vec = model.encode([query])[0]
            return sorted(((text, float(vec @ query_vec))
                           for text, vec in zip(passages, model.encode(passages))),
                          key=lambda pair: (-pair[1], pair[0]))

    records = []

    async def hook(response):
        await response.aread()
        capture(response, records)

    group = "contexify-" + uuid4().hex
    loop = asyncio.new_event_loop()
    try:
        async def open_graph():
            key = os.environ["OPENROUTER_API_KEY"]
            http = AsyncClient(event_hooks={"response": [hook]}, timeout=100)
            client = AsyncOpenAI(api_key=key, base_url=API_BASE, http_client=http, timeout=100)
            config = LLMConfig(api_key=key, base_url=API_BASE,
                               model=args.model, small_model=args.model, temperature=0, max_tokens=4000)
            graph = Graphiti(
                "bolt://127.0.0.1:17687", "neo4j", "",
                llm_client=OpenAIGenericClient(config, client=client, max_tokens=4000,
                                               structured_output_mode=("json_schema" if args.model.startswith(
                                                   "deepseek/") else "json_object")),
                embedder=Embed(), cross_encoder=Rank(), max_coroutines=12,
            )
            try:
                await graph.build_indices_and_constraints()
                return graph, client
            except BaseException:
                await graph.close()
                await client.close()
                raise

        start = perf_counter()
        graph, client = loop.run_until_complete(open_graph())
        setup_seconds = perf_counter() - start
        episodes = {}

        async def add_items(items):
            for i in range(0, len(items), 125):
                result = await graph.add_episode_bulk(items[i:i + 125], group_id=group)
                episodes.update({episode.uuid: episode.name for episode in result.episodes})
                print(f"Graphiti ingested {min(i + 125, len(items))}/{len(items)} records", flush=True)

        def ingest(sources):
            nonlocal setup_seconds
            offset, start = len(records), perf_counter()
            items = [
                RawEpisode(name=row["id"], content=f"{row['observed'][:10]} · {row['kind']} · {row['text']}",
                           source_description="fictional operator record", source=EpisodeType.text,
                           reference_time=utc(row["observed"]))
                for row in sources
            ]
            loop.run_until_complete(add_items(items))
            seconds = perf_counter() - start + setup_seconds
            setup_seconds = 0
            return {"ingest_seconds": seconds, "ingest_usage": usage(records[offset:])}

        def lookup(query):
            edges = loop.run_until_complete(graph.search(query, group_ids=[group], num_results=LIMIT))
            return [Document(
                edge.uuid, edge.fact,
                tuple(sorted({episodes[e] for e in edge.episodes if e in episodes})),
            ) for edge in edges]

        try:
            yield ingest, lookup
        finally:
            loop.run_until_complete(graph.close())
            loop.run_until_complete(client.close())
    finally:
        loop.close()


def protocol_store(args, model):
    return {"mem0": mem0_store, "graphiti": graphiti_store}[args.systems](args, model)


@contextmanager
def protocol(args, sources, model):
    with protocol_store(args, model) as (ingest, lookup):
        yield lookup, ingest(sources)
