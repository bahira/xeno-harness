#!/usr/bin/env python3
"""Multi-model Plato's Key hub: one source space, many donor banks at once.

Fits a rectangular Orthogonal Procrustes key (xeno-arch
``tools/plato_donor_bridge.py``) between a source token-embedding matrix and
each donor model's token embeddings, saves one ``.plato`` v1 per donor, and
evaluates zero-rebuild adjoint retrieval in every donor bank with a single
command.

This is retrieval / warm-start tooling, not multi-model inference: it never
runs the donor transformers. Donor embedding matrices are read from the local
Hugging Face cache (``local_files_only=True``); nothing is downloaded.

Usage:
  python tools/plato_hub.py                       # xeno_mini.xeno vs every cached small model
  python tools/plato_hub.py --source Qwen/Qwen2.5-0.5B-Instruct --donor gpt2 --donor LiquidAI/LFM2-350M
  python tools/plato_hub.py --query-token-id 3290  # top-5 token strings in every donor space
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import time
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from safetensors import safe_open
from transformers import AutoTokenizer, GPT2TokenizerFast

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DONORS = [
    "Anurich/Jeeves-Small-95M",
    "Qwen/Qwen2.5-0.5B-Instruct",
    "LiquidAI/LFM2-350M",
]
EMB_KEYS = ("model.embed_tokens.weight", "transformer.wte.weight", "model.decoder.embed_tokens.weight",
            "tok_embeddings.weight", "embed_tokens.weight", "tok_emb.weight")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def slug(model_id: str) -> str:
    return model_id.replace("/", "_").replace(".", "_")


def load_tokenizer(model_id: str):
    if model_id == "gpt2":
        return GPT2TokenizerFast.from_pretrained("gpt2", local_files_only=True)
    kwargs = {"local_files_only": True}
    if "Jeeves" in model_id:
        kwargs["trust_remote_code"] = True  # sentencepiece tokenizer shipped as custom code
    return AutoTokenizer.from_pretrained(model_id, **kwargs)


def load_hf_embedding(model_id: str) -> torch.Tensor:
    snap = Path(snapshot_download(model_id, local_files_only=True))
    index = snap / "model.safetensors.index.json"
    if index.is_file():
        weight_map = json.loads(index.read_text(encoding="utf-8"))["weight_map"]
        key = next((k for k in EMB_KEYS if k in weight_map), None)
        if key is None:
            raise ValueError(f"{model_id}: no embedding key in index")
        shard = snap / weight_map[key]
    else:
        shard = snap / "model.safetensors"
        key = None
    if not shard.is_file():
        raise ValueError(f"{model_id}: no model.safetensors")
    with safe_open(str(shard), framework="pt", device="cpu") as f:
        if key is None:
            key = next((k for k in EMB_KEYS if k in f.keys()), None)
            if key is None:
                raise ValueError(f"{model_id}: no known embedding key (have {list(f.keys())[:6]})")
        return f.get_tensor(key)


def load_source(spec: str) -> tuple[str, object, torch.Tensor]:
    if spec.lower().endswith(".xeno"):
        cpu = load_module("xeno_mini_cpu", ROOT / "tools" / "xeno_mini_cpu.py")
        model = cpu.load_model(spec)
        tok = GPT2TokenizerFast.from_pretrained("gpt2", local_files_only=True)
        return Path(spec).stem, tok, torch.tensor(model["tok_emb"], dtype=torch.float32)
    tok = load_tokenizer(spec)
    return spec, tok, load_hf_embedding(spec)


def normalize(x: torch.Tensor) -> torch.Tensor:
    return x / x.norm(dim=-1, keepdim=True).clamp(min=1e-12)


def topk_against(query: torch.Tensor, bank: torch.Tensor, k: int) -> torch.Tensor:
    """Indices of the k best cosine matches, one row per query (chunked)."""
    bank_n = normalize(bank)
    q = normalize(query)
    out = []
    for i in range(0, len(q), 256):
        sim = q[i:i + 256] @ bank_n.T
        out.append(sim.topk(min(k, bank_n.shape[0]), dim=-1).indices)
    return torch.cat(out)


def build_key(pb, Xa: torch.Tensor, Xb: torch.Tensor):
    return pb.fit_rectangular_plato_key(Xa, Xb)


def evaluate(key, Xa: torch.Tensor, Xb_heldout: torch.Tensor, Xb_all: torch.Tensor,
             targets_all: torch.Tensor) -> dict:
    R = torch.tensor(key.R, dtype=torch.float64)
    mu_a = torch.tensor(key.mu_xeno, dtype=torch.float64)
    mu_b = torch.tensor(key.mu_donor, dtype=torch.float64)
    Qh = key.scale_s * (Xa - mu_a) @ R + mu_b
    heldout = topk_against(Qh, Xb_heldout, 10)
    tgt_h = torch.arange(len(Xa))
    full = topk_against(Qh, Xb_all, 10)
    dmin = min(key.d_xeno, key.d_donor)
    ctrl = topk_against(Xa[:, :dmin], Xb_heldout[:, :dmin], 1)
    return {
        "heldout_top1_pct": round(100.0 * (heldout[:, 0] == tgt_h).float().mean().item(), 3),
        "heldout_top10_pct": round(100.0 * (heldout == tgt_h[:, None]).any(dim=-1).float().mean().item(), 3),
        "control_raw_top1_pct": round(100.0 * (ctrl[:, 0] == tgt_h).float().mean().item(), 3),
        "bank_top1_pct": round(100.0 * (full[:, 0] == targets_all).float().mean().item(), 3),
        "bank_top10_pct": round(100.0 * (full == targets_all[:, None]).any(dim=-1).float().mean().item(), 3),
        "heldout_bank": len(Xb_heldout),
        "full_bank": len(Xb_all),
    }


def report(rec: dict) -> str:
    return (f"{rec['donor']:<34} shared={rec['shared_tokens']:>6} d={rec['d_xeno']}->{rec['d_donor']:<4} "
            f"s={rec['scale_s']:<9} orth={rec['orth_err']:.1e} | heldout T1={rec['heldout_top1_pct']:>6}% "
            f"T10={rec['heldout_top10_pct']:>6}% (raw {rec['control_raw_top1_pct']:>5}%) | "
            f"bank T1={rec['bank_top1_pct']:>6}% T10={rec['bank_top10_pct']:>6}%")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(ROOT / "xeno_mini.xeno"),
                    help="a .xeno container or a Hugging Face model id")
    ap.add_argument("--donor", action="append", default=[],
                    help=f"donor model id (repeatable; default: {len(DEFAULT_DONORS)} cached small models)")
    ap.add_argument("--keys-dir", type=Path, default=Path(tempfile.gettempdir()) / "opencode" / "plato_hub_keys")
    ap.add_argument("--log", type=Path, default=ROOT / "docs" / "verification" / "2026-12-24" / "plato_hub.log")
    ap.add_argument("--cap", type=int, default=4096, help="max shared tokens used for fit/eval")
    ap.add_argument("--query-token-id", type=int, default=None,
                    help="also show the top-5 donor token strings for this source token id")
    args = ap.parse_args(argv)
    donors = args.donor or DEFAULT_DONORS
    args.keys_dir.mkdir(parents=True, exist_ok=True)
    pb = load_module("plato_donor_bridge", ROOT / "repos" / "xeno-arch" / "tools" / "plato_donor_bridge.py")

    src_name, tok_src, W_src = load_source(args.source)
    records = []
    t0 = time.time()
    for donor_id in donors:
        try:
            tok_d = load_tokenizer(donor_id)
            W_d = load_hf_embedding(donor_id)
        except Exception as exc:  # noqa: BLE001 - report and continue to the next donor
            rec = {"donor": donor_id, "status": "SKIP", "reason": f"{type(exc).__name__}: {exc}"}
            records.append(rec)
            print(f"{donor_id:<34} SKIP {rec['reason'][:100]}", flush=True)
            continue
        vs = tok_src.get_vocab()
        vd = tok_d.get_vocab()
        pairs = [(i, vd[s]) for s, i in vs.items()
                 if s in vd and i < W_src.shape[0] and vd[s] < W_d.shape[0]]
        pairs.sort()  # dict order depends on hash randomization; sort for reproducible anchors
        if len(pairs) < 100:
            rec = {"donor": donor_id, "status": "SKIP", "reason": f"only {len(pairs)} shared tokens"}
            records.append(rec)
            print(f"{donor_id:<34} SKIP {rec['reason']}", flush=True)
            continue
        gen = torch.Generator().manual_seed(42)
        perm = torch.randperm(len(pairs), generator=gen)[:min(len(pairs), args.cap)]
        sel = [pairs[i] for i in perm.tolist()]
        n_fit = int(0.8 * len(sel))
        fit, ev = sel[:n_fit], sel[n_fit:]
        Xa_fit = W_src[[p[0] for p in fit]].double()
        Xb_fit = W_d[[p[1] for p in fit]].double()
        Xa_ev = W_src[[p[0] for p in ev]].double()
        Xb_ev = W_d[[p[1] for p in ev]].double()
        Xb_all = W_d[[p[1] for p in sel]].double()
        # Targets in the shared bank: position of each held-out donor row in `sel`.
        pos = {p: j for j, p in enumerate(sel)}
        targets = torch.tensor([pos[p] for p in ev], dtype=torch.long)
        key = build_key(pb, Xa_fit, Xb_fit)
        metrics = evaluate(key, Xa_ev, Xb_ev, Xb_all, targets)
        p = args.keys_dir / f"{slug(src_name)}__to__{slug(donor_id)}.plato"
        info = pb.save_plato_v1(key, p)
        rec = {"donor": donor_id, "status": "PASS", "d_xeno": key.d_xeno, "d_donor": key.d_donor,
               "shared_tokens": len(pairs), "anchors": len(sel), "scale_s": round(key.scale_s, 6),
               "orth_err": key.orth_err, "plato_bytes": info["file_bytes"],
               "crc32c": info["crc32c"], "key_path": str(p), **metrics}
        records.append(rec)
        print(report(rec), flush=True)
        if args.query_token_id is not None:
            for s, did in vs.items():
                if did == args.query_token_id and s in vd and vd[s] < W_d.shape[0]:
                    R = torch.tensor(key.R, dtype=torch.float64)
                    qh = (key.scale_s * (W_src[did].double() - torch.tensor(key.mu_xeno, dtype=torch.float64))
                          @ R + torch.tensor(key.mu_donor, dtype=torch.float64))
                    idx = topk_against(qh[None], Xb_all, 5)[0]
                    toks = [next((t for t, j in vd.items() if j == sel[k][1]), f"<{sel[k][1]}>") for k in idx.tolist()]
                    print(f"    query {s!r} -> {toks}", flush=True)
                    break
        del W_d
    out = {"source": src_name, "source_rows": int(W_src.shape[0]), "source_dim": int(W_src.shape[1]),
           "donors": records, "elapsed_s": round(time.time() - t0, 1)}
    args.log.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.log} ({len([r for r in records if r['status'] == 'PASS'])}/{len(records)} donors PASS, "
          f"{out['elapsed_s']} s)", flush=True)
    return 0 if any(r["status"] == "PASS" for r in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
