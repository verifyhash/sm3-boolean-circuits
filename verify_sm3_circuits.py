#!/usr/bin/env python3
"""Zero-dependency independent verifier for VerifyHash SM3 Boolean circuits (ISO/IEC 10118-3)."""
import hashlib, json, os, random, struct, sys

SM3_IV = [
    0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
    0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E,
]

def sm3_compress(iv, blk):
    def r32(x, k): k %= 32; return ((x << k) | (x >> (32 - k))) & 0xFFFFFFFF if k else x
    def p0(x): return x ^ r32(x, 9) ^ r32(x, 17)
    def p1(x): return x ^ r32(x, 15) ^ r32(x, 23)
    W = list(blk)
    for j in range(16, 68):
        W.append(p1(W[j-16] ^ W[j-9] ^ r32(W[j-3], 15)) ^ r32(W[j-13], 7) ^ W[j-6])
    Wp = [W[j] ^ W[j+4] for j in range(64)]
    A, B, C, D, E, F, G, H = iv
    for j in range(64):
        Tj = 0x79CC4519 if j < 16 else 0x7A879D8A
        SS1 = r32((r32(A, 12) + E + r32(Tj, j)) & 0xFFFFFFFF, 7)
        SS2 = SS1 ^ r32(A, 12)
        if j < 16:
            FF = A ^ B ^ C; GG = E ^ F ^ G
        else:
            FF = (A & B) | (A & C) | (B & C); GG = (E & F) | ((~E & 0xFFFFFFFF) & G)
        TT1 = (FF + D + SS2 + Wp[j]) & 0xFFFFFFFF
        TT2 = (GG + H + SS1 + W[j]) & 0xFFFFFFFF
        D, C, B, A = C, r32(B, 9), A, TT1
        H, G, F, E = G, r32(F, 19), E, p0(TT2)
    return [iv[i] ^ w for i, w in enumerate([A, B, C, D, E, F, G, H])]

def parse_slp(path):
    gates = []
    in_slp = False
    with open(path) as f:
        for line in f:
            s = line.strip()
            if s == "begin SLP": in_slp = True; continue
            if s == "end SLP": break
            if not in_slp or not s or s.startswith("#"): continue
            op, out, a, b = s.split()
            assert op in ("AND", "XOR", "XNOR"), f"Forbidden op {op}"
            gates.append((op, out, a, b))
    return gates

def check_circuit(entry, root, nvec=128):
    path = os.path.join(root, entry["file"])
    gates = parse_slp(path)
    fixed_iv = entry["fixed_iv"]
    in_names = [f"x{i+1}" for i in range(512)] if fixed_iv else ([f"iv{i+1}" for i in range(256)] + [f"x{i+1}" for i in range(512)])
    out_names = [f"y{i+1}" for i in range(256)]

    # Metrics & dead-gate check
    gd = {nm: 0 for nm in in_names}
    ad = {nm: 0 for nm in in_names}
    cnt = {"AND": 0, "XOR": 0, "XNOR": 0}
    producers = {}
    for op, out, a, b in gates:
        assert a in gd and b in gd, f"Undefined wire {a}/{b}"
        assert out not in gd, f"Redefined wire {out}"
        cnt[op] += 1
        gd[out] = max(gd[a], gd[b]) + 1
        ad[out] = max(ad[a], ad[b]) + (1 if op == "AND" else 0)
        producers[out] = (a, b)
    live = set(out_names)
    stack = list(out_names)
    while stack:
        w = stack.pop()
        if w in producers:
            a, b = producers[w]
            if a not in live: live.add(a); stack.append(a)
            if b not in live: live.add(b); stack.append(b)
    dead = sum(1 for _, out, _, _ in gates if out not in live)
    max_gd = max(gd[w] for w in out_names)
    max_ad = max(ad[w] for w in out_names)
    assert len(gates) == entry["total_gates"] and cnt["AND"] == entry["and"] and cnt["XOR"] == entry["xor"] and cnt["XNOR"] == entry["xnor"]
    assert max_gd == entry["gate_depth"] and max_ad == entry["and_depth"] and dead == 0

    # Reference check against GB/T 32905-2016 Appendix A.1 ("abc")
    abc_blk = list(struct.unpack(">16I", b"abc\x80" + b"\x00"*52 + struct.pack(">Q", 24)))
    abc_hex = "".join(f"{w:08x}" for w in sm3_compress(SM3_IV, abc_blk))
    assert abc_hex == "66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0"
    if "sm3" in hashlib.algorithms_available:
        assert abc_hex == hashlib.new("sm3", b"abc").hexdigest()

    rng = random.Random(20261211)
    ivs = [list(SM3_IV) if fixed_iv else [rng.getrandbits(32) for _ in range(8)] for _ in range(nvec)]
    blks = [abc_blk if k == 0 else [rng.getrandbits(32) for _ in range(16)] for k in range(nvec)]
    exps = [sm3_compress(ivs[k], blks[k]) for k in range(nvec)]

    def eval_circuit(glist, mutate_last=False):
        env = {nm: 0 for nm in in_names}
        for k in range(nvec):
            bit = 1 << k
            if not fixed_iv:
                for w in range(8):
                    for b in range(32):
                        if (ivs[k][w] >> b) & 1: env[f"iv{w*32+b+1}"] |= bit
            for w in range(16):
                for b in range(32):
                    if (blks[k][w] >> b) & 1: env[f"x{w*32+b+1}"] |= bit
        mask = (1 << nvec) - 1
        last = len(glist) - 1
        for idx, (op, out, a, b) in enumerate(glist):
            if mutate_last and idx == last:
                op = "XNOR" if op == "XOR" else "XOR"
            va, vb = env[a], env[b]
            if op == "AND": env[out] = va & vb
            elif op == "XOR": env[out] = va ^ vb
            else: env[out] = (va ^ vb) ^ mask
        for w in range(8):
            for b in range(32):
                exp = 0
                for k in range(nvec):
                    if (exps[k][w] >> b) & 1: exp |= (1 << k)
                if env[f"y{w*32+b+1}"] != exp:
                    return False
        return True

    assert eval_circuit(gates, False), f"Functional mismatch in {entry['name']}"
    assert not eval_circuit(gates, True), f"Mutation control did not fail in {entry['name']}"
    print(f"  [PASS] {entry['name']:32s} | {len(gates):7d}g | {cnt['AND']:6d}A | GD={max_gd:4d} | AD={max_ad:4d} | 0 NOT | 0 dead | 128/128 + mutation OK")

def main():
    root = os.path.dirname(os.path.abspath(__file__))
    idx = json.load(open(os.path.join(root, "circuits/index.json")))
    for e in idx:
        check_circuit(e, root)
    print(f"ALL {len(idx)} SM3 CIRCUITS VERIFIED.")

if __name__ == "__main__":
    main()
