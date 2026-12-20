# Stage B (chat version): structured prompting without code

Use this only if you cannot run the Stage B notebook (e.g. you only have a chat UI such as DARE). It reproduces the pipeline's key idea:
small, focused questions grounded in context, instead of one big question.

Start a NEW chat. Send Message 1 once, then Message 2 once per interaction in your DFD
(fill in the brackets each time). Keep every response.

---

## Message 1 (context, send once)

I will ask you to perform LINDDUN Pro threat elicitation one DFD interaction at a time.
Attached are: (a) the KidsTube documentation and privacy policy with secrets redacted, and (b) the official LINDDUN threat trees.

Rules for every answer:
- Ground each threat in the KidsTube documentation. If something is not documented, state your assumption explicitly; never invent features.
- Use node IDs and titles from the attached threat trees.
- Prefer a few specific threats over many generic ones. "No applicable threat" is an acceptable answer for a category.
- Answer with a table: #, Interaction, Originator (S/DF/D), ID, Threat Title, Description, Assumptions, Evidence (where in the docs).

Reply "ready" and wait for the first interaction.

## Message 2 (repeat per interaction)

Interaction [N]: [source element] ([entity/process/store]) → [destination element] ([entity/process/store])
Personal data in this flow: [list]
Notes: [anything from your DFD, e.g. trust boundary crossed]

For this interaction, go through each LINDDUN category (L, I, Nr, D, DD, U, Nc) at the source, the data flow, and the destination, following this mapping table: [paste the cells from your mapping table that apply].
