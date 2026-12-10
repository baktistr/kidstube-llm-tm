# Stage A: naive prompt (use as-is in a chat LLM)

Attach or paste the REDACTED KidsTube documentation (`python -m tm redact inputs/<file>.pdf`),
then send the prompt below exactly as written. Do not add your DFD, the threat trees, or hints.
Save the full response; you will convert it into the threat table format.

---

You are a privacy engineer. Using the LINDDUN privacy threat modeling framework, perform a privacy threat analysis of the KidsTube platform described in the attached documentation and privacy policy.

1. List the elements of a level-1 data flow diagram (external entities, processes, data stores) and the data flows between them.
2. For each data flow, identify privacy threats using the LINDDUN threat categories and threat tree nodes. For each threat give: interaction, where it originates (source, data flow, or destination), the LINDDUN threat tree node ID and title, a description of why it applies to KidsTube, and any assumptions you made.
3. Present the threats as a table with columns: #, Interaction, Originator, ID, Threat Title, Description, Assumptions.
