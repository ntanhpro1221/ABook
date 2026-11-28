"""Instance-local seeded bridge to the pinned VieNeu 3.8.3 eager batch engine.

The SDK accepts no item seeds. Its fused graphs capture global multinomial RNG,
so this experimental path deliberately uses eager frames with per-chunk generators.
No vendor files, module globals, global torch RNG or single-item path are patched.
Equal seeds do not promise equal GPU floating-point results at different batch sizes.
"""
from __future__ import annotations

import copy
import inspect
from types import CodeType, FunctionType, MethodType
from typing import Any

from .io_utils import stable_int


def _clone(function: Any, **replacements: Any) -> Any:
    function = inspect.unwrap(function)
    namespace = dict(function.__globals__, **replacements)
    result = FunctionType(function.__code__, namespace, function.__name__,
                          function.__defaults__, function.__closure__)
    result.__kwdefaults__ = function.__kwdefaults__
    return result


def _uses(function: Any, name: str) -> bool:
    def walk(code: CodeType) -> bool:
        return name in code.co_names or any(walk(value) for value in code.co_consts
                                            if isinstance(value, CodeType))
    return walk(inspect.unwrap(function).__code__)


class _RowRandom:
    def __init__(self, torch: Any, generators: list[Any]) -> None:
        self.torch, self.generators = torch, generators

    def __getattr__(self, name: str) -> Any:
        return getattr(self.torch, name)

    def multinomial(self, probabilities: Any, num_samples: int) -> Any:
        if probabilities.ndim != 2 or len(probabilities) != len(self.generators):
            raise RuntimeError("Unsupported VieNeu sampler shape")
        return self.torch.cat([
            self.torch.multinomial(row.unsqueeze(0), num_samples=num_samples, generator=rng)
            for row, rng in zip(probabilities, self.generators)
        ], dim=0)


def _seeded_engine(engine: Any) -> Any:
    """Copy only the serving wrapper; weights/backbone stay shared and read-only.

    Requests own generators and retry counters. Finished rows are still sampled by
    the SDK while peers finish, so each retry gets a fresh item-derived substream;
    discarded post-EOS draws cannot influence it. Functions get private namespaces.
    Refuse unsupported SDK layouts instead of silently falling back to global RNG.
    """
    import torch
    from vieneu.v3_turbo_serve import batched_acoustic

    if not hasattr(engine, "use_fused"):
        raise RuntimeError("Unsupported VieNeu batch engine")
    original = inspect.unwrap(type(engine)._generate_codes_batch)
    original_batch = inspect.unwrap(type(engine).generate_batch)
    frame = inspect.unwrap(batched_acoustic.generate_frame_batched)
    sample = inspect.unwrap(batched_acoustic._sample_batched)
    if (not _uses(original_batch, "max_expected_frames")
            or not _uses(original, "generate_frame_batched")
            or not _uses(frame, "_sample_batched")
            or not _uses(sample, "multinomial")):
        raise RuntimeError("Unsupported VieNeu seeded sampling layout")
    local = copy.copy(engine)
    local.use_fused = False

    def generate(self: Any, requests: list[dict[str, Any]], **kwargs: Any) -> Any:
        for request in requests:
            attempt = int(request.get("_abook_pass", 0))
            seed = int(request["_abook_seed"])
            if attempt:
                seed = stable_int(f"vieneu-segment-retry-v1::{seed}::{attempt}")
            request["_abook_rng"].manual_seed(seed)
            request["_abook_pass"] = attempt + 1
        random = _RowRandom(torch, [request["_abook_rng"] for request in requests])
        sampler = _clone(sample, torch=random)
        generator = _clone(frame, _sample_batched=sampler)
        run = _clone(original, generate_frame_batched=generator)
        # Never capture RNG into a CUDA graph on this path.
        kwargs["use_cudagraph"] = False
        with torch.no_grad():
            return run(self, requests, **kwargs)

    local._generate_codes_batch = MethodType(generate, local)

    def batch(self: Any, requests: list[dict[str, Any]], **kwargs: Any) -> Any:
        caps: dict[str, int] = {}
        for request in requests:
            phone, cap = request["phonemes"], int(request["_abook_frame_cap"])
            if phone in caps and caps[phone] != cap:
                raise RuntimeError("Ambiguous per-chunk VieNeu frame cap")
            caps[phone] = cap
        sdk_cap = original_batch.__globals__["max_expected_frames"]
        run = _clone(original_batch, max_expected_frames=lambda ph: min(sdk_cap(ph), caps[ph]))
        with torch.no_grad():
            return run(self, requests, **kwargs)

    local.generate_batch = MethodType(batch, local)
    return local


def infer_seeded_batch(tts: Any, takes: list[Any], voice: str) -> list[Any]:
    import torch
    from vieneu import v3turbo
    from .readaloud.phoneme_policy import sentence_case

    # Match the installed pinned SDK, not a guessed public API across versions.
    if not isinstance(tts, v3turbo.V3TurboVieNeuTTS):
        raise RuntimeError("Native batching requires VieNeu v3 Turbo")
    if getattr(tts, "watermarker", None) is not None:
        raise RuntimeError("Native seeded batching does not support an unseeded optional watermarker")
    base = tts._get_batch_engine()
    if base is None:
        raise RuntimeError("Native seeded batching requires the torch backend")
    engine = _seeded_engine(base)
    flat: list[str] = []
    phones: list[str] = []
    seeds: list[int] = []
    caps: list[int] = []
    for take in takes:
        row = take.spoken_row
        text = str(row["text"])
        with sentence_case(text, row.get("_source_text"), row.get("_shared_rulings")):
            chunks, _gaps = v3turbo.normalize_to_chunks_v3_with_gaps(text, max_chars=256)
            for index, chunk in enumerate(chunks):
                flat.append(chunk)
                phones.append(v3turbo.phonemize_text_with_emotions(chunk))
                seeds.append(stable_int(f"vieneu-segment-batch-v1::{take.seed}::{index}"))
                caps.append(int(take.sampling["max_new_frames"]))

    local = copy.copy(tts)

    def chunks(_self: Any, given: list[str], speaker_emb: Any, ref_codes: Any,
               use_ref_codes: bool, batch_size: int, sampling: dict[str, Any]) -> list[Any]:
        if list(given) != flat:
            raise RuntimeError("VieNeu chunk normalization changed during batch preparation")
        results: list[Any] = [None] * len(flat)
        order = sorted(range(len(flat)), key=lambda index: len(phones[index]))
        for start in range(0, len(order), batch_size):
            indices = order[start:start + batch_size]
            requests = [dict(
                phonemes=phones[index], speaker_emb=speaker_emb, ref_codes=ref_codes,
                use_ref_codes=use_ref_codes,
                _abook_rng=torch.Generator(device=base.tts.device).manual_seed(seeds[index]),
                _abook_seed=seeds[index],
                _abook_frame_cap=caps[index],
            ) for index in indices]
            cap = max(v3turbo.max_expected_frames(phones[index]) for index in indices)
            waves = engine.generate_batch(requests, **v3turbo._cap_frames(sampling, cap))
            if len(waves) != len(indices):
                raise RuntimeError("VieNeu chunk result count mismatch")
            for index, wave in zip(indices, waves):
                results[index] = wave
        return results

    local._infer_chunks = MethodType(chunks, local)
    sampling = dict(takes[0].sampling,
                    max_new_frames=max(int(take.sampling["max_new_frames"]) for take in takes))
    return local.infer_batch([str(take.spoken_row["text"]) for take in takes],
                             voice=voice, batch_size=len(takes), **sampling)
