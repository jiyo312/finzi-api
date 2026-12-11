---
name: logical-block-comments
description: Add a short comment above each logical group of lines inside a function body explaining what that group does. Use when the user asks to comment a function, explain code with comments, or add comments to a function body. Does not change code behavior.
---

# Logical Block Comments

Add comments inside function bodies that explain what each logical group of lines does. Change comments only. Never change code logic, names, formatting or imports.

## Steps

1. Find the target:
   - If the user names a function, class or file, use that.
   - Otherwise use the function at the cursor or in the active editor file.
   - If it is still unclear which function to comment, ask.
2. Read the whole function first and split the body into logical groups (see below).
3. Add one comment above each group, following the rules below.
4. Check that only comment lines were added. Run the project's formatter or linter if one is configured.
5. Report which functions were commented. Do not paste the whole code back.

## What counts as a logical group

A group is the set of consecutive lines that together do one step of the function. Typical groups:

- Input validation: a check and the error it raises, or several related checks.
- Reading or transforming data: the lines that prepare a value for the next step.
- Building an identifier, key, path or query from several parts.
- A call to another layer (repository, API, database) with the lines that set it up.
- Building and returning the result.

Start a new group when the purpose changes. A blank line in the code usually marks a boundary, but judge by purpose, not by spacing. A group is usually 2 to 6 lines. A single line stands alone only when it is a step on its own, such as a lone `return` or a call that does the main work.

## Rules

- Place the comment on its own line directly above the group, at the same indentation. Use the language's line-comment syntax (`#` for Python, `//` for TypeScript and JavaScript).
- One comment per group. Do not comment each line inside it.
- Describe what the group achieves and why, in plain words and present tense. Example: `# Reject anything that is not exactly one allowed file`.
- Name the real values and effects: status codes raised, limits and their units, key formats. Do not write vague text like `# process data`.
- Do not restate the syntax. `# assign x to 5` and `# return result` add nothing.
- Keep each comment to one line, about 80 characters or fewer. Use a second comment line only when one line cannot say it.
- Skip the function signature and docstring. Only the body gets comments.
- Keep existing comments that are still correct. Replace ones that are wrong or stale. Do not duplicate them.
- If the code already has a comment inside a group, merge the information and leave one comment above the group.
- Never add comments that claim behavior the code does not have. If a group's purpose is unclear, say what it does literally and flag it to the user.
- Do not touch code outside the targeted function(s), and do not add comments to other functions unless asked.
- Do not add or remove blank lines to create groups.

## Example

Before:

```python
def upload(self, files):
    if len(files) != 1:
        raise BadRequestError("Upload exactly one file")
    receipt = files[0]

    extension = ALLOWED_CONTENT_TYPES.get(receipt.content_type)
    if extension is None:
        raise UnsupportedMediaTypeError("Unsupported file type")

    data = receipt.fileobj.read(MAX_RECEIPT_SIZE + 1)
    if not data:
        raise BadRequestError("File is empty")
    if len(data) > MAX_RECEIPT_SIZE:
        raise PayloadTooLargeError("File exceeds the 10 MB limit")

    receipt_id = str(uuid.uuid4())
    key = f"receipts/{receipt_id}{extension}"
    self._repository.save(key, io.BytesIO(data), receipt.content_type)

    return ReceiptResponse(id=receipt_id, key=key, size=len(data))
```

After:

```python
def upload(self, files):
    # Require exactly one uploaded file (400 otherwise)
    if len(files) != 1:
        raise BadRequestError("Upload exactly one file")
    receipt = files[0]

    # Only allow known MIME types, which also gives the file extension (415)
    extension = ALLOWED_CONTENT_TYPES.get(receipt.content_type)
    if extension is None:
        raise UnsupportedMediaTypeError("Unsupported file type")

    # Read up to 1 byte past 10 MB, then reject empty (400) or oversize (413) files
    data = receipt.fileobj.read(MAX_RECEIPT_SIZE + 1)
    if not data:
        raise BadRequestError("File is empty")
    if len(data) > MAX_RECEIPT_SIZE:
        raise PayloadTooLargeError("File exceeds the 10 MB limit")

    # Save the file under a new random key: receipts/<uuid><extension>
    receipt_id = str(uuid.uuid4())
    key = f"receipts/{receipt_id}{extension}"
    self._repository.save(key, io.BytesIO(data), receipt.content_type)

    # Return the stored receipt's details
    return ReceiptResponse(id=receipt_id, key=key, size=len(data))
```
