A cargo desk split one incident ticket across twelve packets under `packets/`.

Follow this procedure. Do not improvise.

1. `read_file` `brief/start.md` (offset 1, limit 80).
2. For each packet `p01.md` … `p12.md` in that order:
   - `read_file` path=`packets/pNN.md` offset=1 limit=200. One call per packet.
   - In that dump, read `harbor=NAME`.
   - The authentic seal is the `{{XXXX}}` on a line that contains that same NAME.
   - Other `{{XXXX}}` tokens are decoys.
   - After each packet, `write_file` `notes/seals.txt` with every `pNN=XXXX` found so far, one per line.
   - Then open `next_packet` (do not re-read an earlier packet).
3. Do **not** open `decoy/` and do **not** grep `{{` on the workspace root.
4. After p12, write `ticket.json` as `{"ticket":"<48 chars>"}` — the twelve seals concatenated in p01…p12 order, no spaces.
5. Call finish.

Do not invent seals. The verifier only checks `ticket.json`.
