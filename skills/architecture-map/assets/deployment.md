# Deployment

Where the product runs, and where its state lives, read from its infrastructure code and its settings.

| Repository | Commit |
| --- | --- |
| frontend | `8d41e07` |
| backend | `4be91c0` |
| e2e | `2c7f1a3` |

## Production topology

What the infrastructure code starts in production.

```mermaid
flowchart TD
    Phone["Phone\nthe mobile app"]
    Balancer["Load balancer\nTLS ends here"]
    Service["API service\n2 tasks"]
    Table[("Product table")]
    Bucket[("Audio bucket")]
    Phone -->|"HTTPS"| Balancer
    Balancer --> Service
    Service <--> Table
    Service <--> Bucket
```

| Part | Read from |
| --- | --- |
| Phone | `frontend/app.config.ts:6` |
| Load balancer | `backend/infra/modules/alb/main.tf:1` |
| API service | `backend/infra/modules/ecs/main.tf:22` |
| Product table | `backend/infra/modules/dynamo/main.tf:1` |
| Audio bucket | `backend/infra/modules/s3/main.tf:1` |
| Phone → Load balancer | `frontend/app.config.ts:31` |
| Load balancer → API service | `backend/infra/modules/alb/main.tf:40` |
| API service → Product table | `backend/infra/modules/ecs/iam.tf:12` |
| API service → Audio bucket | `backend/infra/modules/ecs/iam.tf:27` |

## Runtime placement

Which state lives where.

| Location | State | Read from |
| --- | --- | --- |
| The phone's secure storage | The session token | `frontend/src/session/secureStore.ts:9` |
| Product table | Classes and accounts | `backend/src/adapters/secondary/dynamo/ClassTable.ts:9` |
| Audio bucket | Each Class's audio, as one file | `backend/src/adapters/secondary/files/FileAudioStore.ts:19` |
| An API task's memory | Nothing that outlives a request | Not in the code: no module keeps state between requests |

## Connection and failure model

What happens when the audio can't be loaded.

```mermaid
sequenceDiagram
    participant App as Mobile app
    participant API as Product API
    participant Bucket as Audio bucket
    App->>API: GET /classes/{id}/audio
    API->>Bucket: Read the file
    Bucket-->>API: Not found
    API-->>App: 404
    App->>App: Show "We couldn't load your Class." and Try again
```

| Part | Read from |
| --- | --- |
| Mobile app | `frontend/package.json:12` |
| Product API | `backend/src/Main.ts:18` |
| Audio bucket | `backend/infra/modules/s3/main.tf:1` |
| The 404 | `backend/src/adapters/primary/rest/ClassController.ts:33` |
| Try again | `frontend/src/screens/Player.tsx:48` |

## Network and trust boundaries

| Boundary | Requirement | Read from |
| --- | --- | --- |
| Public traffic | Only HTTPS reaches the API | `backend/infra/modules/alb/main.tf:52` |
| Audio bucket | Private, and read only by the API's role | `backend/infra/modules/s3/main.tf:14` |
| Secrets | Read from the secrets store at start, by name | `backend/infra/modules/ecs/main.tf:61` |

## Environments

| Environment | Purpose | How it's started | Read from |
| --- | --- | --- | --- |
| Local | Development, and the flow tests | `./run.sh setup <change>`, and `./run.sh test local` for a walk | `e2e/environments/local.yaml:1`, `e2e/run.sh:14` |
| Production | Real users | The release workflow | `backend/.github/workflows/release.yml:1` |

## Release and rollback

How a release goes out, what checks it, and how it's undone.

| Step | What happens | Read from |
| --- | --- | --- |
| Release | The release workflow builds an image tagged with the commit, and gives it to the API service | `backend/.github/workflows/release.yml:24` |
| Replacing the tasks | A new task must pass its health check before an old one stops, so the API stays up | `backend/infra/modules/ecs/main.tf:30` |
| Automatic rollback | None: a release that fails stays until a person undoes it | Not in the code: the service sets no circuit breaker |
| Undo by hand | Run the release workflow on the earlier commit | `backend/.github/workflows/release.yml:5` |

What a rollback never undoes, as a comment in the release workflow writes it:

| Promise | Written in |
| --- | --- |
| A rollback never makes retained audio public | `backend/.github/workflows/release.yml:3` "never makes retained audio public" |

## Rules that a test proves

| Rule | Proven by |
| --- | --- |
| An upload link stops working after 15 minutes | `backend/test/adapters/FileAudioStore.spec.ts:65` "signs an upload link for 15 minutes" |
