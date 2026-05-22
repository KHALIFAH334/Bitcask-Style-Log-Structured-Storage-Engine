# Bitcask-Style Log-Structured Storage Engine

A low-level, crash-resilient, append-only key-value storage engine built from scratch in Python. 

This engine bypasses high-level database abstractions to interact directly with the file system, utilizing manual byte-offset tracking, disk seeks, an in-memory hash index, and a tombstone-driven deletion protocol. Built to explore systems architecture, predictable disk I/O, and data durability principles.


## 🏗️ Structural Architecture

Traditional databases that overwrite data in-place suffer from massive I/O bottlenecks and complex locking mechanisms. This engine uses a **Log-Structured Merge-Tree/Bitcask** approach: files are strictly **append-only**. Updates and deletes do not change existing disk data; they simply write new payloads to the end of the log.

```
[Write Path]---> Append String ("key:value\n") to db.txt ---> Capture physical byte offset via OS tell()
                                                                      |
                                                                      v
                                                       Update RAM Map: db_index[key] = offset

[Read Path]----> Query db_index[key] ---> Find Offset ---> Jump directly via seek(offset) ---> Read 1 Line
```

### Core Design Components

1. **Append-Only Sequential Log (`db.txt`)**: Fast $O(1)$ writes. The disk write head never skips around searching for space; it writes data sequentially, maximizing disk throughput.
2. **In-Memory Hash Index (`db_index`)**: A standard RAM map storing keys mapped to their exact physical starting byte location on disk. This reduces lookup complexity from a slow $O(N)$ sequential file scan down to an instantaneous $O(1)$ direct disk seek.
3. **Tombstone Deletion Engine**: Since historical data is immutable, deletion appends a unique `TOMBSTONE` marker string to the log. The memory map is redirected to this byte offset, causing the lookup engine to interpret the key as dead.
4. **Cold Start Recovery Loop**: On boot, the engine executes a sequential recovery pass over the raw log file. It tracks byte boundaries via direct OS system queries and reconstructs the global memory state instantly.

## 🛠️ Data Pipeline & Core API

### Write Operations (`set_val`)
Appends the row format `{key}:{value}` to the file. Right before writing, it logs the precise location of the file pointer using `.tell()`. Once written, it stores this pointer value in the `db_index` dictionary.
* **Time Complexity**: $O(1)$ sequential write.

### Fast Read Operations (`get_val`)
Retrieves the byte offset integer from `db_index`. If found, it opens the file in read mode, calls `.seek(position)` to shift the file pointer straight to that byte, and reads exactly one line using `.readline()`.
* **Time Complexity**: O(1) memory lookup + O(1) disk seek.

### Crash Recovery System (`rebuild_index`)
Executed automatically during the boot sequence. It uses an explicit `while True` read loop that sequentially scans the file line-by-line. It grabs the file pointer *before* reading the line, parses the data, and maps it.
* **Deduplication Strategy**: If a key was written multiple times (or deleted via a tombstone), the sequential scan naturally overwrites older memory addresses with newer ones. RAM always reflects the absolute latest state of the disk.

### Defensive Tombstone Deletion (`delete_val`)
Performs an execution check to see if the key exists in RAM. If it does, it updates the log with a dedicated marker string (`{key}:TOMBSTONE`) and maps the index to this position. The read engine intercepts this specific string and safely extracts a `None, None` tuple, preventing runtime unpacking crashes.


## 🛡️ Real-World Infrastructure Defenses

Building an engine from scratch exposes classic disk system failures. This architecture implements specific defensive guardrails to manage them:

### 1. The Character-to-Byte Drift Prevention
* **The Problem**: Relying on character tracking methods like `position += len(line)` causes index drift on modern file systems. Multi-byte Unicode characters, emojis, or platform-specific newlines (`
` vs `
`) take up more physical bytes than character strings count, causing `.seek()` to drop into the middle of data payloads.
* **The Fix**: The engine queries the OS kernel directly via `f.tell()` at the start of every line read/write. The offset integer is tracking literal storage blocks, making lookup alignment mathematically infallible.

### 2. Malformed Entry Splitting (`maxsplit=1`)
* **The Problem**: Data pipelines get dirty. If manual file adjustments or values contain a colon separator (`:`), standard string splitting yields an array larger than expected, crashing the unpack loop with a `ValueError`.
* **The Fix**: Every split boundary is guarded by `line.strip().split(':', 1)`. The algorithm forces a maximum of one split execution at the primary key/value boundary, safely swallowing anomaly characters inside the payload.

### 3. Graceful Null Unpacking Safeguards
* **The Problem**: Returning a single `None` value on an invalid or deleted lookup causes the runtime loop to fail with a `TypeError: cannot unpack non-iterable NoneType object` when assigning variables.
* **The Fix**: The data interface strictly adheres to its structural contract. Failed or deleted paths explicitly return a multi-element `None, None` tuple, maintaining type consistency across the application ecosystem.



## 🚀 Future Scope: Compaction Layer

Because the log is append-only, updating a key 10,000 times writes 10,000 physical records to disk. To prevent infinite disk bloat, the next architectural layer requires an asynchronous background **Compaction Process**. This worker will parse the cold log file during low-traffic cycles, discard out-of-date offsets and tombstones, and write a consolidated, clean snapshot file to free system hardware resources.