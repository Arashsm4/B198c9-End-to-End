# Architecture and database

One local workstation is enough for the project. The browser requests final data through FastAPI; the adapter reads the requested source rows from the ZIP and prepares an ordered event list. Blocking production and batch writes run in threads. Each run shares one SQLite connection under a lock so transactions and their timing snapshots stay consistent. AsyncIO separates the stages, not the number of SQLite writers. Adding a worker does not turn the database into two databases.

## UML component view

```plantuml
@startuml
[Browser] --> [FastAPI session] : HTTP
[FastAPI session] --> [Replay producer] : start / stop
[UCI adapter] --> [Replay producer] : ordered events
[Replay producer] --> [Validation and routing] : event + due time
[Validation and routing] --> [SQLite store] : direct or enqueue
[AsyncIO worker] --> [SQLite store] : transfer pending batch
[FastAPI session] --> [SQLite store] : final history
[Benchmark driver] --> [Replay producer]
[Benchmark driver] --> [Manifest checker]
[Manifest checker] --> [SQLite store] : compare
@enduml
```

## Direct sequence

```mermaid
sequenceDiagram
    participant P as Producer
    participant V as Validator
    participant D as SQLite
    P->>V: Reading and release time
    alt Invalid data
        V-->>P: Reject
    else Valid reading
        V->>D: Begin immediate and check ID
        alt Write unavailable
            D-->>P: No ACK
            P->>P: Retry after 5 ms
        else New identifier
            D->>D: Insert final row and commit
            D-->>P: Durable ACK
        end
    end
```

## Buffered sequence

```mermaid
sequenceDiagram
    participant P as Producer
    participant E as Engine
    participant D as SQLite
    participant W as Worker
    P->>E: Reading and release time
    E->>D: Validate then insert pending
    D-->>E: Committed
    E-->>P: Durable ACK
    loop While pending
        W->>D: Begin immediate and select FIFO batch
        alt Interruption before commit
            D->>D: Roll back and retain pending
        else Success
            D->>D: Insert final and delete pending atomically
            D-->>W: Commit
        end
    end
```

## Physical schema

Each replay has a UUID-named database. The database file scopes identity to a run. Both tables use this definition, with the table name changed to pending for the queue.

```sql
CREATE TABLE readings (
  event_id TEXT PRIMARY KEY, sensor TEXT NOT NULL, cycle INTEGER NOT NULL,
  sample INTEGER NOT NULL, offset_ms INTEGER NOT NULL, unit TEXT NOT NULL,
  quantity TEXT NOT NULL, value REAL NOT NULL, UNIQUE(cycle,sensor,sample)
);
```

The stable key is cycle:sensor:sample. An integer millisecond grid is exact at 100, 10 and 1 Hz. The database uses WAL and FULL synchronization. Duplicate detection checks both tables under BEGIN IMMEDIATE. An identical retry is a terminal duplicate. A conflicting value is rejected. ACK latency is recorded for the first successful insertion only. The API does not expose a generic SQL or fault-injection interface to external hosts.

The design keeps the two tables in one database so pending-to-final promotion can be committed atomically. The simulated outage blocks final writing, not the whole disk. If the physical disk fails, both tables can be affected. A queue is not an independent backup. A persisted current.json identifies the latest session. The producer's unacknowledged future schedule is not resumed after a restart. In-memory timings and attempt counters have process lifetime.

## Inspection and reuse

Each new run receives a separate identifier. The run record stores its source selection, settings, start time, operator actions and outcome. The dashboard register is built from these records. The latest pointer is used for automatic recovery. The inspection route reads the source ZIP again and checks the archive digest, expected scope, database consistency and field-level agreement. The CSV export includes row state. The JSON explains exceptions by event ID. A successful comparison establishes agreement with the file for that interval. Neither the SQLite database nor the local run record is a signed audit trail.

The workshop adapter has a separate input boundary. A declared tag list and an offline CSV replace the hydraulic archive, then the common event checks and storage path are reused. The workshop job has its own destination. It cannot change the measured benchmark campaigns. See [the field contract and example](workshop.md).
