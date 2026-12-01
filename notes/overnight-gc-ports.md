# Five GC mechanisms not yet ported into the agent harness

**Date:** 2026-08-16/17 (overnight T9).  
**Use:** discussion / future-work list. Not a claim we will ship these, and
not a claim we beat ACON.  
**Companion:** `notes/gc-framing.md` (what *is* shipped). Thesis sentence
there stays: current context compaction is an unsafe collector.

These five are handbook collectors we do **not** implement. Each line is
the agent analogue only.

1. **Incremental mark-sweep** (Dijkstra, Lamport et al. 1978).  
   *Analogue:* colour a bounded slice of grey dumps per ReAct step so
   compaction is not a full stop-the-world rewrite of history on the
   next model call.

2. **Card table** (remembered-set implementation; Agesen / Detlefs /
   Hölzle).  
   *Analogue:* dirty-bit an episode region when a harvest or `write_file`
   lands in it, so retroactive cover walks only dirtied dumps instead of
   every `read_file` / `grep` on every `after_step`.

3. **SATB write barrier** (Yuasa 1990; G1 / Shenandoah snapshot-at-the-beginning).  
   *Analogue:* on slot overwrite, log the *previous* fact token so a
   concurrent or mid-episode harvest cannot drop an identifier that was
   live at the start of the compact.

4. **Evacuating / copying collection with forwarding addresses** (Cheney
   1970 semispace).  
   *Analogue:* when a dump is sketched, leave a forwarding pointer the
   mutator must follow (path + fact keys), rather than hoping the model
   re-reads the file from disk.

5. **Train algorithm / incremental old generation** (Hudson & Moss 1992).  
   *Analogue:* collect sketched “old” history in bounded car-sized
   increments instead of one second pass over the whole episode when
   `B_strong` trips.

Not in this list because they are already named as partial or refused in
`notes/gc-framing.md` §3: two-color `covered`, harvest-as-barrier,
full-walk retroactive cover, nursery `k_raw`, conservative
refuse-if-unsure. Those are shipped or half-shipped; these five are not.
