"""Demographic text-field comparison: MinerU vs the VLMs.

Text fields only: NIL, patient name, birth year or age, phone, district,
locality, reference person and facility/village. No tickboxes, no sex, no
visual fields.

The reader set is the one the owner asked for: OpenRouter 8B, 9B, 3.5-27B,
Qwen3.8-27B (OpenRouter and Neuralwatt), Qwen3.6-35B (Neuralwatt), Inkling 2
Mini (Neuralwatt), and MinerU on the configured endpoint.

    # first pass, all cards, one strategy, one repeat
    python benchmarks/demographics_text_compare.py --mode eval --repeats 1

    # tuning pass: two cards, three prompt strategies
    python benchmarks/demographics_text_compare.py --mode tune

    # final: chosen strategy, three repeats
    python benchmarks/demographics_text_compare.py --mode eval \
        --strategies labels --repeats 3

The harness does not write to the ledger. It uses the same raw demographic
crop for every reader, and the same ground truth as the pipeline.
"""

from __future__ import annotations

import argparse
import base64
import difflib
import json
import mimetypes
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import align, normalise, settings  # noqa: E402
from core.forms import Block, FormPack, Pair, load_form_pack  # noqa: E402
from core.inference import OpenRouter  # noqa: E402
from core.readers import parse_demographic_markdown, parse_markdown  # noqa: E402
from benchmark_harness import GroundTruth  # noqa: E402
from tools.demographics_lab import build_prompts, map_output  # noqa: E402

FIELDS = {
    "unique_nr": "identity",
    "patient_name": "identity",
    "cellphone_nr": "contact",
    "patient_reference": "contact",
    "district": "location",
    "locality": "location",
    "village_name": "location",
    "birth_year": "age",
}
NUMERIC = {"unique_nr", "cellphone_nr", "birth_year"}
DEFAULT_FORMS = "form16,form19,form21,form22,form23,form25,form30"
TUNE_FORMS = "form16,form21"
DEFAULT_STRATEGIES = "labels"


@dataclass
class Reader:
    key: str
    label: str
    kind: str  # mineru | openrouter | neuralwatt
    model: str = ""
    settings: dict[str, Any] | None = None


def readers() -> list[Reader]:
    return [
        Reader("mineru", "MinerU standard", "mineru"),
        Reader("8b", "Qwen3-VL-8B OR", "openrouter",
               "qwen/qwen3-vl-8b-instruct", {"temperature": 0, "max_tokens": 1500}),
        Reader("9b", "Qwen3.5-9B OR", "openrouter",
               "qwen/qwen3.5-9b",
               {"temperature": 0, "max_tokens": 1500,
                "reasoning": {"enabled": False}, "enable_thinking": False}),
        Reader("9b-box", "Qwen3.5-9B box", "box",
               "hanna-9b", {"temperature": 0, "max_tokens": 1500}),
        Reader("9b-low", "Qwen3.5-9B low", "openrouter",
               "qwen/qwen3.5-9b",
               {"temperature": 0, "max_tokens": 2000, "reasoning_effort": "low"}),
        Reader("9b-think", "Qwen3.5-9B think", "openrouter",
               "qwen/qwen3.5-9b",
               {"temperature": 0, "max_tokens": 2000}),
        Reader("35-27b", "Qwen3.5-27B OR", "openrouter",
               "qwen/qwen3.5-27b",
               {"temperature": 0, "max_tokens": 2000, "reasoning_effort": "low"}),
        Reader("38-27b-or", "Qwen3.8-27B OR", "openrouter",
               "qwen/qwen3.8-27b",
               {"temperature": 0, "max_tokens": 8000, "reasoning_effort": "low"}),
        Reader("38-27b-nw", "Qwen3.8-27B NW", "neuralwatt",
               "qwen-3.8-27b",
               {"temperature": 0, "max_tokens": 2000, "reasoning_effort": "none"}),
        Reader("38-27b-nw-low", "Qwen3.8-27B NW low", "neuralwatt",
               "qwen-3.8-27b",
               {"temperature": 0, "max_tokens": 4000, "reasoning_effort": "low"}),
        Reader("36-35b-nw", "Qwen3.6-35B fast NW", "neuralwatt",
               "qwen3.6-35b-fast",
               {"temperature": 0, "max_tokens": 2000, "reasoning_effort": "none"}),
        Reader("inkling-nw", "Inkling 2 Mini NW", "neuralwatt",
               "inkling-2-mini",
               {"temperature": 0, "max_tokens": 4000, "reasoning_effort": "none"}),
    ]


def _truth_path(form: str) -> Path | None:
    for path in (
        settings.COUNTRY_DATA_DIR / "mozambique" / "ground_truth" / f"{form}.json",
        settings.COUNTRIES_DIR / "mozambique" / "ground_truth" / f"{form}.json",
    ):
        if path.exists():
            return path
    return None


def _neuralwatt_key() -> str | None:
    import os

    path = Path(os.environ.get(
        "OPENCODE_AUTH", str(Path.home() / ".local/share/opencode/auth.json")
    ))
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
    except (ValueError, OSError):
        return None
    return (data.get("neuralwatt") or {}).get("key")


def _data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


class Neuralwatt:
    """The direct Neuralwatt client. One request, no fallback."""

    def __init__(self, key: str):
        self.client = OpenAI(
            api_key=key,
            base_url="https://api.neuralwatt.com/v1",
            timeout=180.0,
            max_retries=1,
        )

    def complete(self, prompt: str, image_path: Path,
                 model: str, model_settings: dict[str, Any]):
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": _data_uri(image_path)}},
        ]
        extra = {
            key: model_settings[key]
            for key in ("reasoning_effort", "chat_template_kwargs")
            if key in model_settings
        }
        started = time.monotonic()
        response = self.client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": content}],
            temperature=float(model_settings.get("temperature", 0)),
            max_tokens=int(model_settings.get("max_tokens", 2000)),
            extra_body=extra or None,
        )
        latency_ms = int((time.monotonic() - started) * 1000)
        text = response.choices[0].message.content or ""
        usage = response.usage.model_dump() if response.usage else {}
        return text, latency_ms, usage


def _load_case(form: str):
    pack: FormPack = load_form_pack("mozambique")
    block: Block = next(b for b in pack.blocks if b.id == "general_demographic")
    pairs: list[Pair] = [p for p in block.pairs if p.id in FIELDS]
    truth_path = _truth_path(form)
    if truth_path is None:
        raise RuntimeError(f"{form}: ground truth missing")
    truth = GroundTruth.from_json(truth_path, settings.IMAGES_DIR).expected
    image_path = settings.IMAGES_DIR / f"{form}.jpg"
    if not image_path.exists():
        raise RuntimeError(f"{form}: image missing at {image_path}")
    template = settings.COUNTRIES_DIR / "mozambique" / "template.jpg"
    aligned = align.align_card(image_path, template)
    crop = align.crop_block(aligned.image, block.bbox)
    work = Path("/home/sam/tmp/opencode/demographics_text") / form
    work.mkdir(parents=True, exist_ok=True)
    crop_path = work / "general_demographic_raw.jpg"
    align.save_jpeg(crop, crop_path)
    return pack, block, pairs, truth, crop_path


def _clean_value(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _score(pairs: list[Pair], truth: dict[str, Any], values: dict[str, Any],
           concepts: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for pair in pairs:
        expected = truth.get(pair.concept)
        if expected is None:
            continue
        got = _clean_value(values.get(pair.id))
        concept = concepts.get(pair.concept)
        result = normalise.compare(pair.value_type, got, expected, concept)
        if result is None:
            continue
        a = normalise.key(got or "")
        b = normalise.key(str(expected))
        ratio = difflib.SequenceMatcher(None, a, b).ratio() if b else 0.0
        digits_ok = None
        if pair.id in NUMERIC:
            import re

            digits_ok = re.sub(r"\D", "", got or "") == re.sub(r"\D", "", str(expected))
        rows.append({
            "field": pair.id,
            "group": FIELDS.get(pair.id, "other"),
            "expected": str(expected),
            "got": got,
            "exact": a == b,
            "canonical": bool(result),
            "cer": round(1.0 - ratio, 4),
            "digits_ok": digits_ok,
            "blank": got is None,
        })
    return rows


def _run_reader(reader: Reader, prompt: str, crop: Path, strategy: str,
                or_client: OpenRouter, nw_client: Neuralwatt | None):
    if reader.kind == "mineru":
        payload, latency_ms = parse_markdown(crop, "standard")
        values = parse_demographic_markdown(payload.get("markdown") or "")
        return values, latency_ms, {"reader": "mineru"}
    if reader.kind == "openrouter":
        completion = or_client.complete(
            prompt, [crop], reader.model, reader.settings or {}
        )
        parsed = _parse(completion.text, strategy)
        return parsed, completion.latency_ms, completion.usage
    if reader.kind == "box":
        if not settings.MODAL_BOX_URL:
            raise RuntimeError("MODAL_BOX_URL is not set")
        completion = OpenRouter(
            api_key=settings.MODAL_BOX_KEY, base_url=settings.MODAL_BOX_URL
        ).complete(prompt, [crop], reader.model, reader.settings or {})
        parsed = _parse(completion.text, strategy)
        return parsed, completion.latency_ms, completion.usage
    if reader.kind == "neuralwatt":
        if nw_client is None:
            raise RuntimeError("Neuralwatt key not found in opencode auth.json")
        text, latency_ms, usage = nw_client.complete(
            prompt, crop, reader.model, reader.settings or {}
        )
        return _parse(text, strategy), latency_ms, usage
    raise ValueError(reader.kind)


def _parse(text: str, strategy: str) -> dict[str, Any]:
    from core.parse import parse_json_response

    parsed = parse_json_response(text, list(FIELDS)) or {}
    if strategy in {"transcribe", "rows"}:
        return map_output(parsed, strategy, list(FIELDS))
    return {key: value for key, value in parsed.items() if key in FIELDS}


def _summarise(rows: list[dict[str, Any]], repeats: int) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["reader"], row["strategy"])].append(row)
    summary: list[dict[str, Any]] = []
    for (reader, strategy), group in sorted(groups.items()):
        group = [row for row in group if row.get("canonical") is not None]
        if not group:
            continue
        judged = len(group)
        canonical = sum(1 for row in group if row["canonical"])
        exact = sum(1 for row in group if row["exact"])
        numeric = [row for row in group if row["digits_ok"] is not None]
        digit_ok = sum(1 for row in numeric if row["digits_ok"])
        blank_wrong = sum(1 for row in group if row["blank"])
        # Consistency across repeats: the same field on the same form must have
        # the same answer every time.
        stable = stable_correct = 0
        if repeats > 1:
            by_field: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
            for row in group:
                by_field[(row["form"], row["field"])].append(row)
            for field_rows in by_field.values():
                vals = {normalise.key(row["got"] or "") for row in field_rows}
                if len(vals) == 1:
                    stable += 1
                    if all(row["canonical"] for row in field_rows):
                        stable_correct += 1
        summary.append({
            "reader": reader,
            "strategy": strategy,
            "judged": judged,
            "canonical": canonical,
            "canonical_rate": round(canonical / judged, 4) if judged else None,
            "exact": exact,
            "exact_rate": round(exact / judged, 4) if judged else None,
            "cer": round(sum(row["cer"] for row in group) / judged, 4) if judged else None,
            "digit_judged": len(numeric),
            "digit_ok": digit_ok,
            "digit_error_rate": round(1 - digit_ok / len(numeric), 4) if numeric else None,
            "blank_wrong": blank_wrong,
            "stable": stable,
            "stable_correct": stable_correct,
        })
    return summary


def _print_summary(summary: list[dict[str, Any]], repeats: int) -> None:
    print("\nSUMMARY")
    print(f"{'reader':22s} {'strategy':10s} {'n':>3s} {'canon':>6s} "
          f"{'exact':>6s} {'CER':>6s} {'dig err':>7s} {'blank':>5s} "
          f"{'stable-ok':>9s}")
    for row in summary:
        stable = (f"{row['stable_correct']}/{row['stable']}"
                  if repeats > 1 else "-")
        print(
            f"{row['reader']:22s} {row['strategy']:10s} {row['judged']:3d} "
            f"{(row['canonical_rate'] or 0):6.2f} {(row['exact_rate'] or 0):6.2f} "
            f"{(row['cer'] or 0):6.3f} "
            f"{(row['digit_error_rate'] if row['digit_error_rate'] is not None else -1):7.2f} "
            f"{row['blank_wrong']:5d} {stable:>9s}"
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["tune", "eval"], default="eval")
    ap.add_argument("--forms", default=None)
    ap.add_argument("--strategies", default=None)
    ap.add_argument("--readers", default="all")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "output" / "demographics_text.json"))
    ap.add_argument("--csv", default=str(ROOT / "output" / "demographics_text.csv"))
    args = ap.parse_args()

    forms = (args.forms or (TUNE_FORMS if args.mode == "tune" else DEFAULT_FORMS)).split(",")
    strategies = (args.strategies or (
        "fields,labels,spatial" if args.mode == "tune" else DEFAULT_STRATEGIES
    )).split(",")
    all_readers = readers()
    if args.readers == "all":
        selected = all_readers
    else:
        wanted = set(args.readers.split(","))
        selected = [reader for reader in all_readers if reader.key in wanted]
    nw_key = _neuralwatt_key()
    if any(reader.kind == "neuralwatt" for reader in selected) and not nw_key:
        print("warning: Neuralwatt key missing; Neuralwatt readers are skipped")
        selected = [reader for reader in selected if reader.kind != "neuralwatt"]
    or_client = OpenRouter()
    nw_client = Neuralwatt(nw_key) if nw_key else None

    rows: list[dict[str, Any]] = []
    for form in forms:
        try:
            pack, block, pairs, truth, crop = _load_case(form)
        except Exception as exc:  # noqa: BLE001 - one card must not stop the run
            print(f"{form}: {exc}")
            continue
        for strategy in strategies:
            prompt = build_prompts(block, pairs, pack.concepts, strategy)
            for reader in selected:
                for repeat in range(args.repeats):
                    started = time.monotonic()
                    try:
                        values, latency_ms, usage = _run_reader(
                            reader, prompt, crop, strategy, or_client, nw_client
                        )
                        scored = _score(pairs, truth, values, pack.concepts)
                        for row in scored:
                            row.update({
                                "reader": reader.key,
                                "reader_label": reader.label,
                                "strategy": strategy,
                                "form": form,
                                "repeat": repeat,
                                "latency_ms": latency_ms,
                                "error": None,
                                "usage": usage,
                            })
                        rows.extend(scored)
                        hit = sum(1 for row in scored if row["canonical"])
                        print(f"  {form:8s} {strategy:10s} {reader.key:14s} "
                              f"{hit}/{len(scored)} {latency_ms:6d} ms")
                    except Exception as exc:  # noqa: BLE001
                        print(f"  {form:8s} {strategy:10s} {reader.key:14s} "
                              f"ERROR {type(exc).__name__}: {str(exc)[:160]}")
                        rows.append({
                            "reader": reader.key,
                            "reader_label": reader.label,
                            "strategy": strategy,
                            "form": form,
                            "repeat": repeat,
                            "field": None,
                            "group": None,
                            "expected": None,
                            "got": None,
                            "exact": None,
                            "canonical": None,
                            "cer": None,
                            "digits_ok": None,
                            "blank": None,
                            "latency_ms": int((time.monotonic() - started) * 1000),
                            "error": f"{type(exc).__name__}: {exc}",
                            "usage": None,
                        })

    summary = _summarise(rows, args.repeats)
    _print_summary(summary, args.repeats)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": rows, "summary": summary}, indent=2,
                              ensure_ascii=False))
    csv_path = Path(args.csv)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    import csv

    with csv_path.open("w", newline="") as handle:
        fields = [
            "reader", "strategy", "form", "field", "group", "expected", "got",
            "exact", "canonical", "cer", "digits_ok", "blank", "repeat",
            "latency_ms", "error",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fields})
    print(f"\nwritten: {out}")
    print(f"written: {csv_path}")


if __name__ == "__main__":
    main()
