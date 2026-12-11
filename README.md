# SM3 Boolean Circuits: 102,975 Gates (18,440 ANDs) and AND-Depth 771

Verified straight-line Boolean circuits strictly over the 2-input gate basis `{AND, XOR, XNOR}` (**zero `NOT` gates, zero dead gates**) implementing the **ISO/IEC 10118-3 (GB/T 32905-2016) SM3 compression function** for both fixed standard IV (`SM3-Input512`) and variable IV (`SM3-IV256+Input512`).

## Headline Results & Pareto Frontier

| Circuit | Inputs | Total Gates | AND | XOR | XNOR | NOT | Gate Depth | AND-Depth | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Rosenbaum (2026) formula sum (variable IV)** | 768 | — | **18,642** | — | — | — | — | — | Exact multi-operand + constant-addition AND count from Rosenbaum (ePrint 2026/3158) + 1-AND `Maj`/`Ch` (formula bound, no public SM3 gate list) |
| **`sm3_input512_min_gate`** *(this release)* | 512 | **102,975** | **18,440** | 72,126 | 12,409 | **0** | **9,706** | **3,054** | Smallest fixed-IV circuit in this release (`-202` ANDs via fixed-IV constant folding vs variable-IV `18,642`) |
| **`sm3_input512_balanced_bk`** *(this release)* | 512 | **146,788** | **58,785** | 83,795 | 4,208 | **0** | **2,373** | **1,091** | Fixed-IV fused `Maj/Ch` Brent-Kung (4.09x lower GD, 2.80x lower AD vs min_gate) |
| **`sm3_input512_min_ad`** *(this release)* | 512 | **177,551** | **79,296** | 94,047 | 4,208 | **0** | **1,779** | **771** | Lowest fixed-IV depth in this release (`12.05 AD/round`, 3.96x lower AD vs min_gate) |
| **`sm3_iv256_input512_min_gate`** *(this release)* | 768 | **105,034** | **18,642** | 73,863 | 12,529 | **0** | **9,780** | **3,080** | Explicit variable-IV gate list matching the exact `18,642`-AND Rosenbaum formula sum (`-302` ANDs vs naive 31-AND pairwise adders) |
| **`sm3_iv256_input512_balanced_bk`** *(this release)* | 768 | **148,380** | **59,456** | 84,993 | 3,931 | **0** | **2,375** | **1,092** | Variable-IV fused `Maj/Ch` Brent-Kung |
| **`sm3_iv256_input512_min_ad`** *(this release)* | 768 | **179,292** | **80,064** | 95,297 | 3,931 | **0** | **1,783** | **772** | Lowest variable-IV depth in this release (`12.06 AD/round`) |

Neither the University of Bristol MPC-Circuits archive nor the NIST Circuit Complexity Project (`usnistgov/Circuits`) publishes an SM3 `.slp` benchmark circuit. For variable-IV AND count, `sm3_iv256_input512_min_gate` (`18,642` ANDs) exactly matches the sum of Rosenbaum's (ePrint 2026/3158) multi-operand and constant-addition bounds plus 1-AND `Maj`/`Ch`. The concrete contributions of this release are: (i) explicit, verified, zero-NOT SM3 straight-line gate lists, (ii) fixed-IV constant folding (`18,440` ANDs, `-202` ANDs vs. variable IV), and (iii) depth-reduced circuits (`AD = 1,091` and `AD = 771` / `GD = 1,779`) via off-critical-path `Maj`/`Ch`-into-`(P,G)` prefix fusion. All six circuits pass 128-vector bitsliced verification including the official **GB/T 32905-2016 Appendix A.1** (`"abc"`) test vector, with zero dead gates, zero `NOT` gates, and must-fail mutation controls. No claim of proven global lower-bound optimality is made.

## Architectural & Mathematical Summary

1. **Zero-AND Linear Message Schedule:** SM3's message expansion `W[16..67]` and `W'[0..63]` uses only `XOR` and bit-rotations (`0` ANDs, `AD = 0`).
2. **Exact Column-DP Bit-Heaps (`min_gate`):** Each 4-word round sum (`TT1`, `TT2`) is compressed in `92` ANDs and `SS1 = ROTL(ROTL(A,12) + E + ROTL(T_j, j), 7)` uses constant-folded bit-heaps with `K_t` vs `1 - K_t` polarity selection, matching the exact multi-operand and constant-addition multiplicative complexity bounds proved by Rosenbaum (ePrint 2026/3158), plus automatic fixed-IV folding in early rounds (`-202` ANDs).
3. **Off-Critical-Path `Maj`/`Ch`-into-`(P,G)` Prefix Fusion (`balanced_bk`, `min_ad`):** For rounds `16..63`, `Maj(A, B, C) = (A & (B^C)) ^ (B&C)` and `Ch(E, F, G) = (E & (F^G)) ^ G` are both affine in the single late-arriving word (`A` or `E`), while `DW = D + W'[j]` and `HW = H + W[j]` are ready one round early. Fusing `Maj`/`Ch` directly into the propagate/generate layer of `pre1 = Maj + DW` and `pre2 = Ch + HW`:
   - `P_i = (A_i & p_i) ^ (q_i ^ dw_i)` (`AD = 1`)
   - `G_i = (A_i & (p_i & dw_i)) ^ (q_i & dw_i)` (`AD = 1`, since `p_i & dw_i` and `q_i & dw_i` are precomputed one round early)
   removes one full AND-depth level per round (`-48` AD levels total), letting `pre1` and `pre2` finish at `t + 6` in lockstep with `SS1` (`AD = 771` across 64 rounds = `12.05 AD/round`).
4. **Polarity Normalization:** Materializing a single `1` wire (`XNOR(x1, x1)`) cancels inverted polarities after constant-folded additions, avoiding downstream `~a & b` expansion inside prefix trees (`-11,444` gates on `min_ad` with zero `NOT` gates).

## References

- **ISO/IEC 10118-3:2018 / GB/T 32905-2016**, *Information Security Techniques — SM3 Cryptographic Hash Algorithm*.
- **I. Rosenbaum** (IACR ePrint 2026/3158), *Exact multiplicative complexity of multi-operand addition and bit heaps*.
- **J. Boyar & R. Peralta** (ePrint 2005/402); **J. Sklansky** (1960); **R. P. Brent & H. T. Kung** (1982).

## Reproducibility & Verification

```bash
sha256sum -c SHA256SUMS
python3 verify_sm3_circuits.py
```

## License

MIT License. See `LICENSE`.
