Gradus working memory
=====================
Plain text, committed. Read it at the start of every session; update it in the PR of each plan
step (CLAUDE.md, "Memory and compaction"). The full status lives in docs/STATUS.md and in the
stage files of docs/plan/.

Updated: 2027-01-01

Where we are
------------
- Stage 04 (resume reading and anonymization). On main: 04.1 to 04.5, 04.6 (partial).
- In open PRs (stacked): 04.7, 04.8, 04.10, 04.12, 04.9, 04.13 (partial, #117), 04.14.
- Stage 05 (LLM adapter). On main: 05.1 to 05.3. In the stack: 05.4.

Open PRs, merge in this order (each is based on the previous one's branch)
--------------------------------------------------------------------------
1. #132  04.7  anonymizer base (Presidio, spaCy)          base: main
2. #135  04.8  phone numbers and documents
3. #136  04.10 links, [LINK_n], kind by domain
4. #137  04.12 the person's name anywhere in the text
5. #138  04.9  address, CEP, birth date and age
6. #139  04.13 prepare_resume and SessionMemory (partial: #117)
7. #142  04.14 messages through the same anonymizer
8. #143  CLAUDE.md stacking, memory and worktrees
9. #144  STATUS update
10. __PR_054__ 05.4 structured output, one retry, safe failure
After each merge: retarget the next PR to main and check CI and conflicts.

Next step
---------
- Stage 04 tasks still free: 04.11 (proof domains: data only, each domain with a source page
  checked by hand, needs the author's review). 04.15 needs 03.2 (waits for 02.7); 04.16 needs
  04.15; 04.17 is blocked by #116; 04.18 needs 04.15 and 04.16.
- Stage 05 next: 05.6 (stage 1 extraction prompt and schema, after 05.4); 05.5 blocked by
  Q-05-4; 05.12 needs stage 2.
- Other stages: check docs/plan/README.md for free tasks whose dependencies are on main or in
  the stack (stage 05 after 04; stage 07 tasks).

The author's decisions (in force)
---------------------------------
- Libraries approved for 04.4 to 04.10, and only these: python-docx, pypdf, lingua,
  Presidio with spaCy and the pt and en models. Install nothing else without the author's OK.
- #5: Q-04-1 (b) every person's name is replaced, even inside an institution's name;
  Q-04-2 (c) full name, first name, sequences, handles and joined forms; an isolated part only
  when spaCy marks a person; Q-04-3 (a)+(c).
- Stacked PRs with the merge order in the description; never merge, force push, tag or change
  repository settings; present a PR only with CI green and no conflict; don't touch #77.

Pending, for the author (not decided by any agent)
---------------------------------------------------
- Rule questions: #102, #108, #112, #113, #116, #117, #121, #129, #131, #133, #134, #140, #141.
- In PR bodies: ZIP ceilings (04.4); language set, all 75 or 20 (04.6); token limit (05.2);
  PDF ceilings and the pypdf log silencer (04.5); presidio-anonymizer left out (ADR 0006);
  neighbourhood stays and the age-14 cut-off for list items (04.9); names inside institutions,
  new task 04.18 (04.12); size before visible text and the "resume" source id (04.13).
- 02.7 waits for the CBO CSVs and the ESCO package the author downloads by hand.
- Trama: the owner approves the spec in their own terminal (no session runs trama approve).
