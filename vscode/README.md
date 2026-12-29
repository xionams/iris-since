# IRIS Since for VS Code

Tell it the oldest InterSystems IRIS version your project supports. It underlines every system class or member that version does not have, and shows since when it exists when you hover over it.

## Setup

1. Build `index.json` with IRIS Since (`iris_since.py`, in the same repository).
2. Open an ObjectScript file, click **IRIS Since: choose index** in the status bar and pick the file.
3. Click the version in the status bar and pick the oldest one your code has to run on.

Both are saved in the workspace settings `irisSince.index` and `irisSince.targetVersion`.

## What it checks

`##class(%Class).Member`, `$system.Class.Member`, `As %Class`, `Of %Class` and `Extends %Class`. Calls through object variables, macros and indirection are not checked. A `%` class that the index has never seen may be your own, so it is not reported.

The extension reads one local file. It does not connect to a server or send anything.
