# Backend

The backend serves the stories that the user accepted: the product's own rules in a core, and an adapter for each thing outside it. For an API that other systems call, the backend repository also holds the spec: the contract, and each thing a caller can meet, as text.

```mermaid
flowchart TD
    Start[Stories accepted, or an API is asked for] --> New{Does the backend exist yet?}
    New -->|No| Boot[Agree on the technology, then set up the project and its local infrastructure]
    New -->|Yes| Contract[Write what the change needs into the contract]
    Boot --> Contract
    Contract --> Core[Build the services, each tested alone]
    Core --> Kind{What does a new adapter talk to?}
    Kind -->|Something the project runs itself| Own[Build it, and test it against a local stand-in]
    Kind -->|A third party| Third[Build it thin, with no test]
    Own --> Run[Start the backend locally]
    Third --> Run
```

## Start a new backend

Do this once, when the product has no backend yet.

1. **Start from what it must do.** List the use cases that the accepted stories need, or that the API asks for. For each, say what it stores and how that's read, whether it must answer at once or may take time, and whether it talks to a third party.
2. **Agree on the technology,** one choice at a time: the language and its framework, each store, each third party, and where it will run. For each choice, offer two or three options that fit these use cases. Say what each is good at, what it costs, and what it makes harder. Say which one you'd pick, and why. The user picks. Look up each option's current state before you offer it, such as its newest version and its price.
3. **Record the choices** as [decision records](writing-specs.md#write-a-decision-record), each with the options that lost and why. They go into the message of the commit that sets the project up.
4. **Set up the project and its local infrastructure first,** in `<workspace>/<project>-backend/`, as [Create a new project](project-setup.md#create-a-new-project) describes. Before its first feature, it needs:
   - [the structure](#the-structure) below
   - [local infrastructure](#local-runs-first) that one command starts
   - one route that answers through every layer, such as a health check
   - a README of a few lines that says what the product is, and for whom, as [One owner for every fact](writing-specs.md#one-owner-for-every-fact) says, a `.env.example`, and a `.gitignore` that covers `.env`
5. **Commit it** on `main` with a plain subject, such as `Set up the backend`, and the technology's decision records in its message.

Don't set up a cloud account, a deployment, or a release pipeline now. Those come when the user asks for them.

> Example: History lists a learner's Classes, newest first, and a Class is read by its ID. For the store, offer a key-value store with one index (cheap, fast for these two reads, hard to query in new ways later) against a relational database (any query later, one more thing to run). Say which you'd pick for these reads.

**Why the use cases first:** a store is chosen for how it's read. Picked before the use cases are known, it's picked for a guess.

## The structure

The backend has a hexagonal structure by default: the product's rules in the middle, and everything else around them as adapters.

```text
<project>-backend/
  src/
    core/                    the product's own rules
      entities/              the domain's things, and the rules that always hold for them
      dtos/                  the shapes that cross a port
      errors/
      ports/
        primary/             what the outside may ask of the core: one interface for each service
        secondary/           what the core asks of the outside: a repository, a store, a provider
      services/              the use cases, each behind a primary port
    adapters/
      primary/               what calls the core, by kind: rest/, websocket/, cli/
      secondary/             what the core calls, by technology: sql/, files/, email/, inmemory/
    config/                  the settings, the logging, and what every request passes through
    The program's start      the one place that picks an adapter for each port
  test/                      the same folders as src/, so a test is found where its code is
  contracts/                 the contract, such as openapi.yaml
  infra/                     the infrastructure as code: the local stand-ins first
  compose file               starts the local stand-ins, such as docker-compose.yml
  .env.example               every setting's name, with no secret
```

```mermaid
flowchart LR
    Rest[REST adapter] --> In[Primary port]
    Socket[WebSocket adapter] --> In
    In --> Service[Service]
    Service --> Out[Secondary port]
    Store[Database adapter] --> Out
    Memory[In-memory adapter] --> Out
    Provider[Third-party adapter] --> Out
    classDef core stroke-width:4px
    class In,Service,Out core
```

An arrow means "knows about". The three boxes with the thick edge are the core. Every arrow points at the core, and none points out of it.

- **The core never imports from `adapters/`.** An adapter imports the core's ports and entities, never the other way round.
- **The core may use the framework,** such as its way to hand a service its ports. What the core never names is a technology behind a port, such as a database or a provider.
- **The core owns its ports.** A secondary port says what a service needs, in the domain's words, such as "save this Class". It doesn't say how, and it names no technology.
- **Name an adapter after its technology and its port,** such as `SqlClassRepository` for `IClassRepository`. Casing and endings follow the language.
- **Give each store's port an in-memory adapter too.** Service tests use it, and so does a local run that needs no infrastructure.
- **Wire in one place.** Only the start of the program picks which adapter stands behind a port.
- **Another language keeps the same folders in its own style,** such as packages in Kotlin, or modules in Python.

A backend that already has this structure keeps it as it is. Don't move its folders to match this page more closely.

**Why:** the rules can then be read, tested, and changed without a database or a network. Changing a store or a provider touches one adapter, and no service.

> Example: pausing a Class is `PauseService`, behind the primary port `IPauseService`. `ClassController` under `adapters/primary/rest/` calls that port. The service saves through `IClassRepository`, and `SqlClassRepository` under `adapters/secondary/sql/` does the saving.

## Local runs first

The backend must start on this machine, with nothing in the cloud, before its first feature.

- **One file, such as a `docker-compose.yml`, starts a stand-in for each piece the project runs itself,** such as a database, a file store, or a queue: the piece's own container, or an emulator of the cloud's.
- **Write the infrastructure as code under `infra/`,** and apply it to the stand-in first. The same definitions make the cloud's later.
- **A third party gets a stand-in adapter for local runs,** picked by a setting, such as an email adapter that writes each email to the log.
- **`.env.example` names every setting,** with safe values for a local run and no secret. Real values live in the untracked `.env`.
- **One command starts it,** under a usual name that nobody has to look up, such as `./run.sh` or the manifest's `start` script. The README doesn't name it. A command that takes arguments says how it's used when it's run without them.
- **Check the machine's tools, and install none of them.** When one is missing, such as Docker, stop and name it, with the command that would install it.

**Why:** a backend that starts locally can be tried, tested, and shown at once, and costs nothing. One that needs the cloud makes every later step wait for an account, a network, and a bill.

## Test each part alone

A hexagonal backend is tested the way it's built: each service alone, and each adapter alone.

| Part | How it's tested | Example |
| --- | --- | --- |
| A service | Alone, with in-memory adapters or stubs behind its ports | `PauseService` with `InMemoryClassRepository`: the fourth Pause is refused |
| A primary adapter, such as a REST route | Alone, with a stub behind the service's port. It checks the route's shapes against the contract | `ClassController` with a stub `IPauseService`: a refused Pause answers 409, in the contract's shape |
| A secondary adapter for something the project runs itself, such as a database | Alone, against its local stand-in | `SqlClassRepository` against the local database: a saved Class reads back the same |
| A secondary adapter for a third party, such as an AI model or an email provider | Not tested | The adapter that asks the model for a recap |
| The whole backend, with every adapter wired | Not tested | No test starts all of it |

- **Never test the whole backend with all its adapters.** No test starts the server with its real store and its real providers and calls a route from outside.
- **Don't test a third-party adapter.** Keep it thin instead: it turns the port's question into the provider's call, and the provider's answer back. A rule that would need a test belongs in a service, behind the port.
- **A test names the spec ID it proves,** in its title, as [Tests cite spec IDs](writing-specs.md#tests-cite-spec-ids) says.
- **A route's tests are an API's spec.** For an operation that other systems call, they record each path as steps of text, as [An API that other systems call](#an-api-that-other-systems-call) describes.
- **A test with a container starts it by itself,** and stops only what it started.

> Example: a recap of a paused Class comes from an AI model. Choosing what goes into the recap is a rule, so it lives in a service, and a test with a stub model proves it. The adapter only sends the request and hands the answer back, so it has no test.

**Why each part alone:** a service test then fails for one reason only, a broken rule, and runs in milliseconds. A test of the whole backend fails for a hundred reasons, and most of them aren't in the code under test.

**Why not a third party's adapter:** a test of it either calls the provider, which is slow, costs money, and changes without notice, or it calls a copy of the provider that we wrote, which proves only the copy.

## The contract

The contract is what the frontend and the backend send each other: each operation, its shapes, each failure, and an example of each answer. It's the one place where the two sides meet.

- **The backend repository owns it,** in a standard format: OpenAPI for HTTP, Protocol Buffers for gRPC, and JSON Schema for events and messages. It's a file, such as `contracts/openapi.yaml` or `contracts/classes.proto`.
- **Where the contract is drawn from the code,** write each route's shapes first, let the command write that file, and commit it. A change to the contract then shows in the diff.
- **Write it before the code,** from the list of what [each screen needs](frontend.md#after-the-stories-are-accepted). Give each failure that a path shows an answer of its own.
- **Each route answers in the contract's shape.** Its primary adapter test checks that.
- **The frontend's fake answers only what the contract allows.** A check in the frontend proves that, against the same file.
- **Change it by the task's mode.** In live mode, a released operation keeps working. Under `--breaking`, replace it directly, as [Choose the compatibility mode](../SKILL.md#choose-the-compatibility-mode) describes.

```mermaid
sequenceDiagram
    participant F as Frontend
    participant C as Contract
    participant B as Backend
    F->>C: What each screen needs: each operation, its shapes, and each failure
    F->>C: Check the fake's answers against it
    B->>C: Check each route's answers against it
    Note over F,B: Neither side changes a shape without the other
```

**Why:** no test of a change runs the real frontend against the real backend. The contract, checked from both sides, is what keeps a screen and its route from drifting apart.

## An API that other systems call

A public API, or an endpoint that another service calls, has no screen. Its spec lives here, in the backend repository, as text: the contract, and a step with a spec ID and a description for each thing a caller can meet. A product that only other systems call has no frontend.

1. **Draft the contract** for what's asked: each operation, its shapes, each failure, and an example of each answer.
2. **Write each path of a call as a test of its route,** with a stub behind the service's port. A path is one way a call can go: the one where nothing fails, then one for each failure. Its steps are text: what the caller sends, and what comes back.
3. **Give each step that shows a rule its spec ID and its description,** as [Write the description for the user](writing-specs.md#write-the-description-for-the-user) says. This user is a developer who calls the API, so the contract's own words are fine, such as an operation's name. How the backend is built inside still stays out.
4. **Draw the flow map from those tests,** and show it to the user, as [flow-tests](../../flow-tests/SKILL.md#a-step-with-text-in-place-of-a-picture) describes. Each step is a box of text with its ID and its description, and an arrow leaves a call for each way it can go. The user accepts the contract and the map. Record that commit in the work record.
5. **Write each rule that no answer shows** as the title of a backend test, with a spec ID, as [Rules that no screen shows](writing-specs.md#rules-that-no-screen-shows) describes.
6. **Build it** as this page describes. The service test that proves a rule names the same spec ID as the step that shows it.

For example, in TypeScript (the helper names are made up):

```ts
it("SCHOOL-002: List a school's Classes, the school doesn't exist", async () => {
  classes.listForSchool = failingWith(new SchoolNotFound()); // the stub behind the service's port

  const answer = await call('GET', '/schools/unknown/classes');
  flow.step('GET /schools/{id}/classes', { text: 'GET /schools/unknown/classes' });
  flow.step('SCHOOL-002: An unknown school', {
    description: "A caller that asks for a school that doesn't exist is told that there's no such school.",
    text: shown(answer), // the status and the body, as the route really answered
  });

  expect(answer.status).toBe(404);
});
```

- **Take a step's text from the real answer,** before the checks, so a failed check still shows what came back.
- **The helper writes `flow.json`,** in the flow-tests format. It's a few lines in the tests' own language: it keeps the steps, and writes the file after each step and when the test ends.
- **Never put a secret into a step's text,** such as a real key or a token. Show a made-up one.
- **Keep the API's map apart from an app's,** such as in `<workspace>/flow-map/<branch>/api/`.

> Example: a public API lets a school list its learners' Classes. The map shows the call `GET /schools/{id}/classes` once, with an arrow to each way it can go: "SCHOOL-001: The school's Classes", "SCHOOL-002: An unknown school", and "SCHOOL-003: Another school's key". `SCHOOL-004: a school never gets another school's learners` shows in no single answer, so it's the title of a service test.

**Why text, and no pictures:** a caller never sees a screen. What they meet is a request and its answer, and both are text.

**Why the contract first:** the developers who call the API see only the contract. Once they depend on a shape, changing it breaks them.

## How fast, and how reliable

How fast an operation must answer, how often it may fail, and how much load it must carry are targets. Write them in the contract, as [Service levels live in the contract](technical-changes.md#service-levels-live-in-the-contract) describes.

- **Write no test for a target:** no load test, and no speed test.
- **Make the product report what the target needs,** such as each operation's time and its failures.
- **The product's own measurements prove a target,** while a release goes out to a few users first, and then to more. That happens at deployment, outside this workflow.

**Why:** a load test on a laptop says little about the product under real use, and it's slow to build and keep. Real measurements from a release that grows step by step show the real number, while a problem still reaches only a few users.

## Check before you finish

- **The technology** is recorded as decision records in the setup commit's message, for a new backend.
- **An API's paths** each have a route test whose steps carry a spec ID and a description, and the flow map shows them.
- **The core** imports nothing from `adapters/`.
- **The backend starts locally** with one command, and nothing in the cloud.
- **Each service and each adapter** has its own tests, a third party's adapter has none, and no test starts the whole backend.
- **The contract** holds everything the change's screens need, and each route answers in its shape.
- **Each spec ID** that the change adds or alters is named by a test that passes.
- **No target** has a load test or a speed test.
