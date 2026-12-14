# Pre-registration (draft): attachments as programs over the copy index (chapter two, step 2)

Written 14 December 2026, after lab notebook sections 21 and 22, **before any code for it exists**. Status: draft for review; it becomes binding when the code is written and this file is committed again with the line "frozen" and a date, before any run on the circuits below. Later changes go under "Amendments" with a date.

## Question

In section 21 the decomposition coder saved up to a third of the file where output slices repeat, but intact and shuffled circuits gave files of exactly the same length (S2 failed by construction): the attachment tables say which outside nodes a copy uses, not which slot each one fills. Higher-order compression (section 22) suggests the missing piece: a multiplexer is not one slice plus a table, but a short program, "for every output bit k, apply the slice to (select line i, data register i at position k)". Can an attachment code that writes each slot's attachments as a small term over the copy index see that structure, and does the intact circuit then cost less than Kardashev's shuffled control?

## Coder change (`src/slicecoder.py`, new option; the table code stays as it is)

1. **Order.** Edges between non-factored nodes are coded before the copies, so the decoder knows the residual graph when it reads attachments.
2. **Indices the decoder can compute from the residual graph.** Register chains: maximal paths along DFF data edges in which every register has exactly one register predecessor and one register successor on the path; each chain node gets (chain number, position), chains numbered by their first node's id. Per node type, the order of ids (as now).
3. **Rules.** For each slot of a factored class, a rule, chosen by MDL and coded once per class:
   * `CONST(v)`: the same node v in every copy;
   * `CHAIN(c, a, b)`: position a·k + b of chain c, with a in {−1, +1};
   * `SEQ(t, a, b)`: the (a·k + b)-th node of type t in id order;
   * `TABLE`: the adaptive table of section 21 for this slot.
   Here k is the copy's index in the order the encoder chose for the copies of that class.
4. **Exceptions.** Per copy and slot one adaptive binary flag says whether the rule holds; where it does not, the node is coded with the table model. So the new code can never be much worse than the table code: at most the flags (an adaptive flag that is never set costs a few bits per slot in total).
5. **Encoder freedom, decoder blindness.** The encoder chooses the order of the copies and, for each copy, which isomorphism maps it onto the representative (the slice has symmetries, so several do). Heuristic: canonical labelling with slots coloured additionally by chain number (for chain nodes) or by node id (for shared nodes); if that refined colouring breaks the isomorphism to the representative, fall back to the plain canonical labelling. Copies are ordered by the position of their first chain slot. The decoder needs none of this; every file is decoded and checked as before.

In λ-terms, a class with rules is `map (λk. slice (r₁ k) … (r_s k)) [0 .. m−1]` with each rᵢ a constant, a chain or a sequence access: a term over the copy index in the sense of section 22.

## Graphs, circuits, seeds

As in section 21 (`docs/prereg-slices.md`, amendments 1 and 2): one cut on the intact circuit; intact, shuffled (decoder nodes permuted within each piece among nodes with the same pin pattern), rewired; whole netlists; plain file of the same coder as reference. Circuits: ladder mux4, mux8, mux16, mux32, mux64 (16 bit), Quip mux8_64bit, mux8_128bit; barrel16, barrel32, barrel64 descriptive only. Seeds 0 and 1 (they change only shuffled and rewired).

## Expectations

Saving = (plain bits − decomposed bits) / plain bits, as before. Attachment bits = the `copies` part of the file.

* **A1 (programs see the multiplexer).** On the intact mux16 the attachment bits are at most 25% of the table code's (section 21: 4,302 bits, so at most 1,076).
* **A2 (S2 revisited).** For mux16 and both Quip mux8 circuits, in both seeds: saving on the intact circuit exceeds saving on the shuffled circuit by at least 2 points.
* **A3 (control).** Rewired: saving at most 2% everywhere, as before.
* **A4 (no harm).** No circuit or graph gets a file more than 1% of its plain file longer than with the table code of section 21.

Reported before the verdicts, as a diagnostic of the implementation: in how many intact copies the refined alignment succeeded, and which rule each slot got. If alignment fails in most intact mux16 copies, A1 and A2 are reported as "not tested (alignment)", not as refuted.

Expected by hand for mux16 (an estimate, not a threshold): 16 decoder slots as `CONST`, 16 data slots as `CHAIN`, the output register as `SEQ`, so the intact attachments shrink to a few hundred bits; in the shuffled graph the decoder slots no longer hold one node across copies and fall back to tables, a difference of the order of 3-5 points of the plain file. My prior: A1, A3 and A4 hold; A2 holds for mux16 and is less certain for the Quip circuits, whose slices come in 4 classes.

## Not claimed

Whole-graph, in-sample files against a plain edge-list coder, as in section 21; no comparison with gluing or with published compressors. The rule language is hand-designed for registers and decoders; a positive result shows that the pairing carries structure a term over the copy index can express, not that such terms are found automatically for other data.

## Amendments

(none)
