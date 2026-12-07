# Architecture

How the product is built, read from its code. Under each diagram, a table says where each box and each arrow was read.

| Repository | Commit |
| --- | --- |
| frontend | `8d41e07` |
| backend | `4be91c0` |

## System context

Who uses the product, and which outside systems it needs.

```mermaid
C4Context
    Person(learner, "Learner")
    System(product, "Class Player")
    System_Ext(speech, "Speech service")
    Rel(learner, product, "Plays a Class")
    Rel(product, speech, "Turns text into audio")
```

| Part | Read from |
| --- | --- |
| Learner | Not in the code: the person who uses the app |
| Class Player | `frontend/package.json:2`, `backend/package.json:2` |
| Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:14` |
| Learner → Class Player | `frontend/src/screens/Player.tsx:21` |
| Class Player → Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:31` |

## Containers

What runs, and what each one talks to.

```mermaid
flowchart TD
    App["Mobile app\nReact Native"]
    API["Product API\nNestJS"]
    Table[("Product table\nDynamoDB")]
    Audio[("Class audio\nS3")]
    Speech["Speech service"]
    App -->|"HTTPS"| API
    API <--> Table
    API <--> Audio
    API -->|"Text in, audio out"| Speech
```

| Part | Read from |
| --- | --- |
| Mobile app | `frontend/package.json:12` |
| Product API | `backend/src/Main.ts:18` |
| Product table | `backend/src/adapters/secondary/dynamo/ClassTable.ts:9` |
| Class audio | `backend/src/adapters/secondary/files/FileAudioStore.ts:11` |
| Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:14` |
| Mobile app → Product API | `frontend/src/api/classClient.ts:8` |
| Product API → Product table | `backend/src/adapters/secondary/dynamo/ClassTable.ts:24` |
| Product API → Class audio | `backend/src/adapters/secondary/files/FileAudioStore.ts:19` |
| Product API → Speech service | `backend/src/adapters/secondary/speech/SpeechClient.ts:31` |

## Component views

The parts inside each container, and which part may use which.

### Product API components

```mermaid
flowchart TD
    Rest["REST adapter"]
    Classes["Class service"]
    AudioService["Audio service"]
    Store["Audio store port"]
    Files["File audio store"]
    Rest --> Classes
    Rest --> AudioService
    AudioService --> Store
    Files --> Store
```

| Part | Read from |
| --- | --- |
| REST adapter | `backend/src/adapters/primary/rest/ClassController.ts:16` |
| Class service | `backend/src/core/services/ClassService.ts:12` |
| Audio service | `backend/src/core/services/AudioService.ts:10` |
| Audio store port | `backend/src/core/ports/AudioStore.ts:3` |
| File audio store | `backend/src/adapters/secondary/files/FileAudioStore.ts:11` |
| REST adapter → Class service | `backend/src/adapters/primary/rest/ClassController.ts:19` |
| REST adapter → Audio service | `backend/src/adapters/primary/rest/ClassController.ts:20` |
| Audio service → Audio store port | `backend/src/core/services/AudioService.ts:13` |
| File audio store → Audio store port | `backend/src/adapters/secondary/files/FileAudioStore.ts:11` |

## Contract boundaries

Where two parts meet, and which code says what they send each other.

| Boundary | Authority | Read from |
| --- | --- | --- |
| Mobile app ↔ Product API | The Backend's API page, built from its routes | `backend/src/Main.ts:41` |
| Product API ↔ Speech service | The speech adapter | `backend/src/adapters/secondary/speech/SpeechClient.ts:14` |

## Rules that a test proves

| Rule | Proven by |
| --- | --- |
| The core imports nothing from an adapter | `backend/test/structure.spec.ts:8` "the core imports no adapter" |
