#!/usr/bin/env python3
"""CPU reader/decoder for a XENOV1 checkpoint (xeno-arch inference-engine format).

This is a CPU re-implementation of the documented kernels in
xeno-arch/native/xeno_infer_engine.cu (CUDA): BF16 embeddings, INT8-quantized
activations, B243 ternary GEMV, causal attention with a KV cache, the B9 Lean4
GELU and a tied BF16 LM head. It is intentionally a separate tool, not a claim
of bit-identical output with the CUDA engine: float summation order differs.

The tokenizer is NOT stored in the .xeno container. Pass token ids (like the
CUDA engine) or install transformers with a cached GPT-2 tokenizer to decode.

Usage:
  python tools/xeno_mini_cpu.py MODEL.xeno --tokens 1 --steps 10
  python tools/xeno_mini_cpu.py MODEL.xeno --tokens 1 --steps 5 --decode
  python tools/xeno_mini_cpu.py MODEL.xeno --selftest
  python tools/xeno_mini_cpu.py MODEL.xeno --verify-crc
"""
from __future__ import annotations

import argparse
import math
import struct
import sys
import time
from pathlib import Path

import numpy as np

B243_SG = 640
LN_EPS = 1e-5


# ---------------------------------------------------------------- container

def read_header(raw: bytes) -> dict:
    fields = struct.unpack("<8s8I3Q", raw[:64])
    keys = ("magic", "vocab_size", "d_model", "n_layers", "n_heads", "d_ff", "max_seq",
            "profile", "payload_crc32c", "payload_freivalds61", "payload_bytes", "reserved")
    hdr = dict(zip(keys, fields))
    if hdr["magic"] != b"XENOV1\x00\x00":
        raise ValueError(f"not a XENOV1 container: {hdr['magic']!r}")
    return hdr


def _crc32c_table() -> list[int]:
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0x82F63B78 if c & 1 else c >> 1
        table.append(c)
    return table


_CRC32C_TABLE = _crc32c_table()


def crc32c(data) -> int:
    """Castagnoli CRC32C (poly 0x82F63B78), the .xeno container seal."""
    c = 0xFFFFFFFF
    table = _CRC32C_TABLE
    for x in memoryview(data).cast("B"):
        c = table[(c ^ x) & 0xFF] ^ (c >> 8)
    return c ^ 0xFFFFFFFF


def verify_crc(path: str | Path) -> dict:
    """Recompute the payload CRC32C and compare it with the header field."""
    raw = Path(path).read_bytes()
    hdr = read_header(raw)
    payload = memoryview(raw)[64:]
    got = crc32c(payload)
    return {"stored": hdr["payload_crc32c"], "computed": got, "ok": hdr["payload_crc32c"] == got,
            "freivalds61": hdr["payload_freivalds61"], "payload_bytes": len(payload)}


def layer_bytes(hdr: dict) -> int:
    D, F = hdr["d_model"], hdr["d_ff"]
    n_sg_d, n_sg_f = D // B243_SG, F // B243_SG
    n = 2 * D * 4
    n += 3 * D * 4 + 3 * D * n_sg_d * 32 * 4
    n += D * 4 + D * n_sg_d * 32 * 4
    n += 2 * D * 4
    n += F * 4 + F * n_sg_d * 32 * 4
    n += D * 4 + D * n_sg_f * 32 * 4
    return n


def payload_bytes(hdr: dict) -> int:
    D, F = hdr["d_model"], hdr["d_ff"]
    return (hdr["vocab_size"] * D * 2 + hdr["max_seq"] * D * 2
            + hdr["n_layers"] * layer_bytes(hdr) + 2 * D * 4)


def _b243_lut() -> np.ndarray:
    """Same table as init_b243_lut() in the CUDA engine: 5 base-3 trits per byte."""
    lut = np.empty((5, 256), dtype=np.int8)
    for b in range(256):
        q = b
        for nd in range(5):
            d = (q * 3) >> 8
            q = (q * 3) & 255
            lut[nd, b] = d - 1
    return lut


LUT = _b243_lut()


def _b243_encode_digits(digits: np.ndarray) -> int:
    """Exporter formula from the notebook: 5 trits (0..2) -> one byte."""
    tcode = 0
    for d in digits:
        tcode = tcode * 3 + int(d)
    return (tcode * 256 + 242) // 243


def decode_b243(packed: np.ndarray, rows: int, n_sg: int) -> np.ndarray:
    """(rows, n_sg, 32) uint32 -> (rows, n_sg*640) int32 trits in {-1,0,1}."""
    by = packed.view(np.uint8).reshape(rows, n_sg, 32, 4)
    tr = LUT[:, by]                              # (5, rows, n_sg, 32, 4)
    tr = tr.transpose(1, 2, 0, 3, 4)             # (rows, n_sg, 5, 32, 4)
    return tr.reshape(rows, n_sg * B243_SG).astype(np.int32)


def load_model(path: str | Path) -> dict:
    raw = Path(path).read_bytes()
    hdr = read_header(raw)
    want = payload_bytes(hdr)
    if hdr["payload_bytes"] != want or len(raw) - 64 != want:
        raise ValueError(f"payload size mismatch: header={hdr['payload_bytes']} computed={want} file={len(raw)-64}")
    payload = memoryview(raw)[64:]
    off = 0

    def f32(n):
        nonlocal off
        a = np.frombuffer(payload, dtype="<f4", count=n, offset=off).astype(np.float32)
        off += n * 4
        return a

    def u32(n):
        nonlocal off
        a = np.frombuffer(payload, dtype="<u4", count=n, offset=off)
        off += n * 4
        return a

    def u16(n):
        nonlocal off
        a = np.frombuffer(payload, dtype="<u2", count=n, offset=off)
        off += n * 2
        return a

    D, F, L = hdr["d_model"], hdr["d_ff"], hdr["n_layers"]
    n_sg_d, n_sg_f = D // B243_SG, F // B243_SG

    def bf16(n):
        return ((u16(n).astype(np.uint32) << 16).view(np.float32)).copy()

    tok_emb = bf16(hdr["vocab_size"] * D).reshape(hdr["vocab_size"], D)
    pos_emb = bf16(hdr["max_seq"] * D).reshape(hdr["max_seq"], D)
    layers = []
    for _ in range(L):
        lv = {}
        lv["ln1_g"], lv["ln1_b"] = f32(D), f32(D)
        lv["qkv_sc"] = f32(3 * D)
        lv["qkv_w"] = decode_b243(u32(3 * D * n_sg_d * 32), 3 * D, n_sg_d)
        lv["proj_sc"] = f32(D)
        lv["proj_w"] = decode_b243(u32(D * n_sg_d * 32), D, n_sg_d)
        lv["ln2_g"], lv["ln2_b"] = f32(D), f32(D)
        lv["ff_up_sc"] = f32(F)
        lv["ff_up_w"] = decode_b243(u32(F * n_sg_d * 32), F, n_sg_d)
        lv["ff_dn_sc"] = f32(D)
        lv["ff_dn_w"] = decode_b243(u32(D * n_sg_f * 32), D, n_sg_f)
        layers.append(lv)
    ln_f_g, ln_f_b = f32(D), f32(D)
    if off != len(payload):
        raise ValueError(f"payload walk ended at {off}, expected {len(payload)}")
    return {"header": hdr, "tok_emb": tok_emb, "pos_emb": pos_emb, "layers": layers,
            "ln_f_g": ln_f_g, "ln_f_b": ln_f_b}


# ---------------------------------------------------------------- kernels

def layernorm(x: np.ndarray, g: np.ndarray, b: np.ndarray) -> np.ndarray:
    mean = float(x.mean())
    var = float(((x - mean) ** 2).mean())
    return (x - mean) / math.sqrt(var + LN_EPS) * g + b


def quant_i8(x: np.ndarray) -> tuple[np.ndarray, float]:
    mx = float(np.abs(x).max()) if x.size else 0.0
    scale = mx / 127.0
    inv = 0.0 if scale <= 1e-12 else 1.0 / scale
    q = np.rint(x * inv).clip(-127, 127).astype(np.int8)
    return q, scale


def ln_quant(x: np.ndarray, g: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, float]:
    return quant_i8(layernorm(x, g, b))


def gemv_b243(w: np.ndarray, row_scales: np.ndarray, q: np.ndarray, x_scale: float) -> np.ndarray:
    acc = w @ q.astype(np.int32)
    return acc.astype(np.float32) * row_scales * np.float32(x_scale)


def b9_gelu(x: np.ndarray) -> np.ndarray:
    t = np.clip(np.float32(0.200055340257) * x + np.float32(0.5), 0.0, 1.0)
    s = t * t * t * (np.float32(10.0) + t * (np.float32(-15.0) + np.float32(6.0) * t))
    return x * s - np.float32(0.01104961)


class Decoder:
    def __init__(self, model: dict):
        self.m = model
        h = model["header"]
        self.D, self.F, self.H = h["d_model"], h["d_ff"], h["n_heads"]
        self.hd = self.D // self.H
        self.max_seq = h["max_seq"]
        self.V = h["vocab_size"]
        self.k_cache = [np.zeros((self.H, self.max_seq, self.hd), np.float32)
                        for _ in range(h["n_layers"])]
        self.v_cache = [np.zeros((self.H, self.max_seq, self.hd), np.float32)
                        for _ in range(h["n_layers"])]

    def forward(self, tok: int, pos: int, compute_logits: bool = True) -> np.ndarray | None:
        m = self.m
        D, F, H, hd = self.D, self.F, self.H, self.hd
        x = m["tok_emb"][tok] + m["pos_emb"][pos]
        for li, lv in enumerate(m["layers"]):
            q, xs = ln_quant(x, lv["ln1_g"], lv["ln1_b"])
            qkv = gemv_b243(lv["qkv_w"], lv["qkv_sc"], q, xs)
            qq = qkv[:D].reshape(H, hd)
            kk = qkv[D:2 * D].reshape(H, hd)
            vv = qkv[2 * D:].reshape(H, hd)
            self.k_cache[li][:, pos, :] = kk
            self.v_cache[li][:, pos, :] = vv
            k = self.k_cache[li][:, :pos + 1, :]
            v = self.v_cache[li][:, :pos + 1, :]
            scores = np.einsum("hd,htd->ht", qq, k) * np.float32(1.0 / math.sqrt(hd))
            scores -= scores.max(axis=1, keepdims=True)
            probs = np.exp(scores)
            probs /= probs.sum(axis=1, keepdims=True)
            attn = np.einsum("ht,htd->hd", probs, v).reshape(D)
            qa, sa = quant_i8(attn)
            x = x + gemv_b243(lv["proj_w"], lv["proj_sc"], qa, sa)

            q, xs = ln_quant(x, lv["ln2_g"], lv["ln2_b"])
            ff = gemv_b243(lv["ff_up_w"], lv["ff_up_sc"], q, xs)
            ff = b9_gelu(ff)
            qf, sf = quant_i8(ff)
            x = x + gemv_b243(lv["ff_dn_w"], lv["ff_dn_sc"], qf, sf)
        if not compute_logits:
            return None
        h = layernorm(x, m["ln_f_g"], m["ln_f_b"])
        logits = m["tok_emb"] @ h
        return logits

    def generate(self, prompt: list[int], steps: int) -> list[int]:
        h = self.m["header"]
        if len(prompt) > h["max_seq"]:
            raise ValueError(f"prompt length {len(prompt)} exceeds max_seq {h['max_seq']}")
        for t in prompt:
            if not 0 <= int(t) < self.V:
                raise ValueError(f"token id {t} outside [0, {self.V})")
        max_gen = steps
        if len(prompt) + max_gen - 1 > h["max_seq"]:
            max_gen = h["max_seq"] - len(prompt) + 1
            max_gen = max(1, max_gen)
        pos = 0
        logits = None
        for i, tok in enumerate(prompt):
            logits = self.forward(int(tok), pos, compute_logits=(i + 1 == len(prompt)))
            pos += 1
        assert logits is not None
        gen = [int(logits.argmax())]
        for _ in range(1, max_gen):
            logits = self.forward(gen[-1], pos, compute_logits=True)
            pos += 1
            gen.append(int(logits.argmax()))
        return gen


class XvmRR:
    """CPU emulation of the XVM round-robin pool: K streams share one weight bank.

    Each worker has its own KV cache and token stream; weights are the same
    read-only dict. There is no VRAM saving to measure on CPU (the bank is
    already in RAM), so only aggregate/per-worker decode throughput and the
    all-streams-equal check are reported.
    """

    def __init__(self, model: dict, workers: int):
        if workers < 1:
            raise ValueError("workers must be >= 1")
        self.workers = [Decoder(model) for _ in range(workers)]
        self.max_seq = model["header"]["max_seq"]

    def run(self, prompt: list[int], steps: int) -> dict:
        if len(prompt) > self.max_seq:
            raise ValueError(f"prompt length {len(prompt)} exceeds max_seq {self.max_seq}")
        steps = max(1, min(steps, self.max_seq - len(prompt) + 1))
        next_tok, streams = [], []
        for w in self.workers:  # prefill, not timed (same as the CUDA engine)
            logits = None
            for i, t in enumerate(prompt):
                logits = w.forward(int(t), i, compute_logits=(i + 1 == len(prompt)))
            assert logits is not None
            nxt = int(logits.argmax())
            next_tok.append(nxt)
            streams.append([nxt])
        pos = len(prompt)
        t0 = time.perf_counter()
        for _ in range(1, steps):
            for wi, w in enumerate(self.workers):
                logits = w.forward(next_tok[wi], pos, compute_logits=True)
                next_tok[wi] = int(logits.argmax())
                streams[wi].append(next_tok[wi])
            pos += 1
        dt = time.perf_counter() - t0
        decoded = (steps - 1) * len(self.workers)
        return {
            "workers": len(self.workers),
            "steps": steps,
            "decoded_tokens": decoded,
            "seconds": dt,
            "agg_tok_s": decoded / dt if dt > 0 else 0.0,
            "per_worker_tok_s": (steps - 1) / dt if dt > 0 else 0.0,
            "all_match": len({tuple(s) for s in streams}) == 1,
            "streams": streams,
        }


# ---------------------------------------------------------------- CLI

def parse_tokens(csv: str) -> list[int]:
    return [int(x) for x in csv.split(",") if x.strip()]


def try_decode(tokens: list[int]) -> str | None:
    try:
        from transformers import GPT2TokenizerFast
        tok = GPT2TokenizerFast.from_pretrained("gpt2", local_files_only=True)
        return tok.decode(tokens, skip_special_tokens=False)
    except Exception as exc:  # noqa: BLE001 - optional convenience
        print(f"tokenizer unavailable ({type(exc).__name__}: {exc})", file=sys.stderr)
        return None


def selftest(path: Path) -> int:
    model = load_model(path)
    h = model["header"]
    print(f"header: vocab={h['vocab_size']} d_model={h['d_model']} layers={h['n_layers']} "
          f"heads={h['n_heads']} d_ff={h['d_ff']} max_seq={h['max_seq']} profile={h['profile']}")
    print(f"payload: {h['payload_bytes']} bytes (size OK)")
    bad = 0
    for tcode in range(243):
        digits = np.array([(tcode // (3 ** (4 - i))) % 3 for i in range(5)], dtype=np.int64)
        b = _b243_encode_digits(digits)
        if not np.array_equal(LUT[:, b].astype(np.int64) + 1, digits):
            bad += 1
    codes = {_b243_encode_digits(np.array([(t // (3 ** (4 - i))) % 3 for i in range(5)]))
             for t in range(243)}
    print(f"B243 LUT round-trip over the 243 valid codes: {'PASS' if bad == 0 else f'FAIL ({bad}/243)'} "
          f"| unreachable byte values: {256 - len(codes)}")
    params = (h["vocab_size"] * h["d_model"] + h["max_seq"] * h["d_model"]
              + h["n_layers"] * (4 * h["d_model"] * h["d_model"] + 2 * h["d_model"] * h["d_ff"]
                                + 4 * h["d_model"])
              + 2 * h["d_model"])
    print(f"parameter count from dims: {params}")
    dec = Decoder(model)
    tokens = dec.generate([1], 3)
    print(f"smoke generation from token 1, 3 steps: {tokens}")
    rr = XvmRR(model, 2).run([1], 3)
    print(f"XVM-RR CPU smoke: workers=2 steps=3 agg_tok_s={rr['agg_tok_s']:.2f} "
          f"all_match={rr['all_match']} streams={rr['streams']}")
    return 0 if bad == 0 and rr["all_match"] else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", type=Path)
    ap.add_argument("--tokens", default="1", help="comma-separated prompt token ids")
    ap.add_argument("--steps", type=int, default=10, help="generated tokens (like the CUDA engine)")
    ap.add_argument("--decode", action="store_true", help="decode ids with a cached GPT-2 tokenizer")
    ap.add_argument("--xvm-rr", type=int, default=0, metavar="K",
                    help="emulate the XVM round-robin pool with K streams sharing one weight bank")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verify-crc", action="store_true", help="recompute the payload CRC32C and compare with the header")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest(args.model)
    if args.verify_crc:
        try:
            info = verify_crc(args.model)
        except (OSError, ValueError) as exc:
            print(f"xeno_mini_cpu: {exc}", file=sys.stderr)
            return 2
        print(f"CRC32C payload: stored={info['stored']:#010x} computed={info['computed']:#010x} "
              f"{'PASS' if info['ok'] else 'FAIL'}")
        print(f"Freivalds61 (stored, not recomputed here): {info['freivalds61']:#018x}")
        return 0 if info["ok"] else 1
    try:
        prompt = parse_tokens(args.tokens)
    except ValueError as exc:
        print(f"xeno_mini_cpu: --tokens must be comma-separated ints: {exc}", file=sys.stderr)
        return 2
    if not prompt:
        print("empty prompt tokens", file=sys.stderr)
        return 2
    try:
        model = load_model(args.model)
        if args.xvm_rr > 1:
            rr = XvmRR(model, args.xvm_rr).run(prompt, max(1, args.steps))
            print(f"XVM_RR_CPU_STATS: workers={rr['workers']} steps={rr['steps']} "
                  f"decoded={rr['decoded_tokens']} seconds={rr['seconds']:.3f} "
                  f"agg_tok_s={rr['agg_tok_s']:.2f} per_worker_tok_s={rr['per_worker_tok_s']:.2f} "
                  f"all_match={int(rr['all_match'])} "
                  f"(shared weight bank, per-worker KV; no VRAM metric on CPU)")
            print("GENERATED_TOKENS worker0: " + ",".join(str(t) for t in rr["streams"][0]))
            if args.decode:
                print("GENERATED_TEXT: " + repr(try_decode(rr["streams"][0])))
            return 0
        dec = Decoder(model)
        t0 = time.perf_counter()
        gen = dec.generate(prompt, max(1, args.steps))
        dt = time.perf_counter() - t0
    except (OSError, ValueError) as exc:
        print(f"xeno_mini_cpu: {exc}", file=sys.stderr)
        return 2
    print(f"CPU_DECODE_STATS: steps={len(gen)} seconds={dt:.3f} tok_s={len(gen)/dt:.2f} "
          f"(includes {len(prompt)}-token prefill; single process, machine-dependent)")
    print("GENERATED_TOKENS: " + ",".join(str(t) for t in gen))
    if args.decode:
        print("PROMPT_TEXT: " + repr(try_decode(prompt)))
        print("GENERATED_TEXT: " + repr(try_decode(gen)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
