# AUDIO-001, AUDIO-002: Reopening a Class

What crosses the network when a learner reopens a Class, and its audio loads. Click a message's number to see what it sends and where it was read, or a participant's box to see where it was read.

| Repository | Commit |
| --- | --- |
| frontend | `8d41e07` |
| backend | `4be91c0` |

## Sequence

```mermaid
sequenceDiagram
    autonumber
    participant App as Mobile app
    participant API as Product API
    participant Table as Product table
    participant Audio as Class audio
    App->>API: GET /classes/{id}
    API->>Table: Get the Class {id}
    Table-->>API: {id, title, audioKey}
    Note over API: Signs a link for audioKey, with no call
    API-->>App: 200 {id, title, audioUrl}
    App->>Audio: GET audioUrl
    Audio-->>App: The audio
```

| Part | Data | Read from |
| --- | --- | --- |
| Mobile app | | `frontend/package.json:12` |
| Product API | | `backend/src/Main.ts:18` |
| Product table | | `backend/src/adapters/secondary/dynamo/ClassTable.ts:9` |
| Class audio | | `backend/src/adapters/secondary/files/FileAudioStore.ts:11` |
| 1 | The Class's `id`, in the path | `frontend/src/api/classClient.ts:8` sends it, `backend/src/adapters/primary/rest/ClassController.ts:16` takes it |
| 2 | `id`, as the table's key | `backend/src/adapters/secondary/dynamo/ClassTable.ts:24` |
| 3 | `id`, `title`, `audioKey` | `backend/src/adapters/secondary/dynamo/ClassTable.ts:27` |
| 4 | `id`, `title`, and `audioUrl`: a link that lasts 15 minutes | `backend/src/adapters/primary/rest/ClassController.ts:22`, `backend/src/adapters/secondary/files/FileAudioStore.ts:19` |
| 5 | Nothing but the link | `frontend/src/screens/Player.tsx:34` |
| 6 | The audio file | Not in the code: the store answers by itself |

- **Not drawn: how the API finds out who calls.** Every call does that first: `backend/src/adapters/primary/rest/ClassController.ts:14`.
