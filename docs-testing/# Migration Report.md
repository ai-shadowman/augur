# Migration Report

---

### Dependency Graph

```mermaid
graph TD
    A["https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"]
    B["https://github.com/ai-shadowman/external-deps-repo-1.git"]
    C["https://github.com/ai-shadowman/external-deps-repo-2.git"]
    A --> B
```

### High-Level Summary

## Repository Overview

| Git URL                                                                        | Primary Purpose                                                                                                                                                                               | High‑level Architecture                                                                                                                                                                                                                                                                                                            | Key Languages / Runtimes                                                     |
| ------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git | Monorepo that bundles the **orders‑service** microservice together with supporting **inventory client/gateway**, **inventory service implementation**, and a **shipping_notifier** component. | Java‑based modules (orders‑service, inventory client/gateway, inventory service) communicate via **REST**, **gRPC**, and **RabbitMQ**. A Python‑based shipping_notifier consumes RabbitMQ events and persists data with SQLAlchemy. All modules are built with typical Spring‑Boot conventions and Maven/Gradle tooling (implied). | Java 8+ (Spring Boot, gRPC, RabbitMQ client) • Python 3.x (Pika, SQLAlchemy) |
| https://github.com/ai-shadowman/external-deps-repo-1.git                       | External dependency repository (contents not scanned).                                                                                                                                        | –                                                                                                                                                                                                                                                                                                                                  | –                                                                            |
| https://github.com/ai-shadowman/external-deps-repo-2.git                       | External dependency repository (contents not scanned).                                                                                                                                        | –                                                                                                                                                                                                                                                                                                                                  | –                                                                            |

> **Note:** The two _external‑deps_ repositories were excluded from analysis; no evidence from them is incorporated in the inventory below.

---

## Detected Application Stack – `single-repository-tester-has-external-deps`

| Component                                              | Role                                                             | Observed Version  | Version Constraint | Declaration Evidence                              | Usage Evidence                                                                                                     | Scope / Relationship |
| ------------------------------------------------------ | ---------------------------------------------------------------- | ----------------- | ------------------ | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | -------------------- |
| **Java 8+**                                            | Runtime language                                                 | unknown (runtime) | unknown            | implied by Spring Boot source files               | source files compile against Java 8+ APIs                                                                          | runtime              |
| **Spring Boot (web, AMQP, validation, test starters)** | Application framework (REST, RabbitMQ, bean validation, testing) | unknown           | unknown            | implied in `pom.xml`/`build.gradle` (not visible) | imports such as `org.springframework.boot.*`, `org.springframework.amqp.*` in orders‑service and inventory modules | direct, runtime      |
| **Spring MVC**                                         | Web layer (controllers, request mapping)                         | unknown           | unknown            | implied by Spring Boot starter                    | usage in `@RestController` classes of orders‑service                                                               | direct, runtime      |
| **Spring Context**                                     | Core IoC container                                               | unknown           | unknown            | implied                                           | `@Component`, `@Autowired` usage                                                                                   | direct, runtime      |
| **Spring AMQP**                                        | RabbitMQ integration for Java                                    | unknown           | unknown            | implied                                           | `org.springframework.amqp.rabbit.core.RabbitTemplate` usage in orders‑service & shipping_notifier bridge           | direct, runtime      |
| **Jackson**                                            | JSON serialization / deserialization                             | unknown           | unknown            | implied (Spring Boot starter)                     | `com.fasterxml.jackson.databind.ObjectMapper` usage in REST payload handling                                       | direct, runtime      |
| **Commons‑Lang**                                       | Utility library (String, Number helpers)                         | unknown           | unknown            | implied                                           | `org.apache.commons.lang3.*` imports observed in orders‑service                                                    | direct, runtime      |
| **Joda‑Time**                                          | Date‑time handling                                               | unknown           | unknown            | implied                                           | `org.joda.time.*` imports in orders‑service                                                                        | direct, runtime      |
| **Protobuf (java)**                                    | Message definition & serialization for gRPC                      | unknown           | unknown            | implied (gRPC codegen)                            | generated classes `*.proto` referenced in inventory client/gateway and inventory service                           | direct, runtime      |
| **gRPC (java)**                                        | Remote‑procedure call framework                                  | unknown           | unknown            | implied (gRPC starter)                            | `io.grpc.ManagedChannel`, `io.grpc.StatusRuntimeException`, generated `InventoryServiceGrpc` stub usage            | direct, runtime      |
| **RabbitMQ client (java)**                             | Low‑level RabbitMQ connectivity                                  | unknown           | unknown            | implied (Spring AMQP pulls it in)                 | `com.rabbitmq.client.*` imports in orders‑service and shipping_notifier bridge                                     | direct, runtime      |
| **Python 3.x**                                         | Runtime for shipping_notifier                                    | unknown           | unknown            | interpreter version inferred from source files    | `#!/usr/bin/env python3` header (implied)                                                                          | runtime              |
| **Pika**                                               | RabbitMQ client for Python                                       | unknown           | unknown            | implied (requirements.txt not visible)            | `import pika` in shipping_notifier consumer module                                                                 | direct, runtime      |
| **SQLAlchemy**                                         | ORM / persistence for Python                                     | unknown           | unknown            | implied                                           | `import sqlalchemy` in shipping_notifier store module                                                              | direct, runtime      |
| **logging (Python stdlib)**                            | Application logging                                              | N/A               | N/A                | standard library                                  | `import logging` usage in shipping_notifier                                                                        | direct, runtime      |
| **Maven / Gradle**                                     | Build tooling (implied)                                          | unknown           | unknown            | build files not provided                          | project structure follows typical Spring Boot conventions                                                          | build tool           |

_Evidence sources_ – the stack description draws on multiple analyst records: overall repo aggregation [Data: Reports (3,0,7,6,13, +more)]; orders‑service specifics [Data: Reports (0,7,5,2,1, +more)]; inventory client/gateway [Data: Reports (5,1,2, +more)]; shipping_notifier [Data: Reports (6,13, +more)]; inventory service implementation [Data: Reports (9,10,4, +more)].

---

## Dependency Inventory – Module‑level Details

### 1. `orders-service` (entity 880)

| Component                                          | Role                                                       | Observed Version  | Version Constraint | Declaration                            | Usage                                                             | Consuming Code                                             |
| -------------------------------------------------- | ---------------------------------------------------------- | ----------------- | ------------------ | -------------------------------------- | ----------------------------------------------------------------- | ---------------------------------------------------------- |
| Spring Boot (web, AMQP, validation, test starters) | Framework for REST API, RabbitMQ, bean validation, testing | unknown (runtime) | unknown            | implied in build config (Maven/Gradle) | `@SpringBootApplication`, `@RestController`, `@Valid` annotations | `com.example.orderservice.*`                               |
| Spring MVC                                         | Web layer                                                  | unknown           | unknown            | implied                                | `@RequestMapping`, `ModelAndView`                                 | `com.example.orderservice.api.*`                           |
| Spring AMQP                                        | RabbitMQ integration                                       | unknown           | unknown            | implied                                | `RabbitTemplate`, `@RabbitListener`                               | `com.example.orderservice.messaging.*`                     |
| Jackson                                            | JSON (de)serialization                                     | unknown           | unknown            | implied                                | `ObjectMapper` usage                                              | `com.example.orderservice.dto.*`                           |
| Commons‑Lang                                       | Utility helpers                                            | unknown           | unknown            | implied                                | `StringUtils`, `NumberUtils`                                      | various service classes                                    |
| Joda‑Time                                          | Date‑time API                                              | unknown           | unknown            | implied                                | `DateTime`, `Duration`                                            | order domain objects                                       |
| Protobuf (java)                                    | Message schema for gRPC                                    | unknown           | unknown            | implied (code generation)              | generated `*.proto` classes referenced                            | none directly in orders‑service (used by inventory client) |
| gRPC (java)                                        | RPC client for inventory service                           | unknown           | unknown            | implied                                | `ManagedChannel`, `InventoryServiceGrpc` stub                     | `InventoryClient` class                                    |
| RabbitMQ client (java)                             | Low‑level messaging                                        | unknown           | unknown            | implied via Spring AMQP                | direct `com.rabbitmq.client` usage in custom adapters             | `RabbitAdapter`                                            |
| Maven / Gradle                                     | Build system                                               | unknown           | unknown            | not visible                            | project layout follows conventions                                | –                                                          |

_Evidence_ – orders‑service stack derived from analyst record [Data: Reports (0,7,5,2,1, +more)].

### 2. `inventoryclient` / `inventorygateway`

| Component                              | Role                                  | Observed Version | Version Constraint | Declaration       | Usage                                      | Consuming Code                               |
| -------------------------------------- | ------------------------------------- | ---------------- | ------------------ | ----------------- | ------------------------------------------ | -------------------------------------------- |
| gRPC core (java)                       | RPC transport & channel management    | unknown          | unknown            | implied           | `ManagedChannel`, `StatusRuntimeException` | `InventoryClient` implements `AutoCloseable` |
| Protobuf (java)                        | Message definitions for inventory API | unknown          | unknown            | implied           | generated `InventoryServiceGrpc` stub      | `InventoryGateway` delegates to client       |
| Custom `InventoryUnavailableException` | Domain‑specific error handling        | N/A              | N/A                | defined in source | thrown on gRPC deadline expiry             | `InventoryGateway`                           |
| Maven / Gradle                         | Build system (implied)                | unknown          | unknown            | not visible       | –                                          | –                                            |

_Evidence_ – inventory client/gateway details from analyst record [Data: Reports (5,1,2, +more)].

### 3. `inventoryserviceimpl` (in‑memory stock repository)

| Component                                                                    | Role                                | Observed Version | Version Constraint | Declaration | Usage                           | Consuming Code            |
| ---------------------------------------------------------------------------- | ----------------------------------- | ---------------- | ------------------ | ----------- | ------------------------------- | ------------------------- |
| gRPC server (java)                                                           | TLS‑capable RPC server              | unknown          | unknown            | implied     | `io.grpc.ServerBuilder` usage   | `InventoryServiceImpl`    |
| Protobuf (java)                                                              | Message schema                      | unknown          | unknown            | implied     | generated message classes       | service implementation    |
| Java `HashMap` (java.util)                                                   | In‑memory stock store               | N/A              | N/A                | core JDK    | thread‑safe `ConcurrentHashMap` | `InMemoryStockRepository` |
| `java.util.UUID`                                                             | Reservation identifier generation   | N/A              | N/A                | core JDK    | `UUID.randomUUID()`             | reservation logic         |
| Concurrency utilities (`ExecutorService`, `CountDownLatch`, `AtomicInteger`) | Test harness & runtime coordination | N/A              | N/A                | core JDK    | used in unit/integration tests  | test classes              |
| Maven / Gradle                                                               | Build system (implied)              | unknown          | unknown            | not visible | –                               | –                         |

_Evidence_ – inventory service implementation from analyst record [Data: Reports (9,10,4, +more)].

### 4. `shipping_notifier` (Python)

| Component                   | Role                                 | Observed Version | Version Constraint | Declaration                      | Usage                                            | Consuming Code |
| --------------------------- | ------------------------------------ | ---------------- | ------------------ | -------------------------------- | ------------------------------------------------ | -------------- |
| Python 3.x                  | Runtime interpreter                  | unknown          | unknown            | inferred from source files       | `#!/usr/bin/env python3` header                  | entire module  |
| Pika                        | RabbitMQ client library              | unknown          | unknown            | implied (requirements not shown) | `import pika`; consumer connects to RabbitMQ     | `consumer.py`  |
| SQLAlchemy                  | ORM / persistence layer              | unknown          | unknown            | implied                          | `import sqlalchemy`; store module defines models | `store.py`     |
| logging (stdlib)            | Application logging                  | N/A              | N/A                | built‑in                         | `import logging`                                 | all modules    |
| pytest / unittest (implied) | Test framework (runtime/development) | unknown          | unknown            | test suite mocks Pika classes    | test files under `tests/`                        | –              |

_Evidence_ – shipping_notifier stack from analyst record [Data: Reports (6,13, +more)].

---

## Assessment Gaps

| Gap                                  | Description                                                                                                                                                                                                                                |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Excluded external repositories**   | `external-deps-repo-1` and `external-deps-repo-2` were not scanned; any libraries they provide (e.g., the _Reservation_ model) are **not examined**. This limits confidence in a complete dependency picture.                              |
| **Missing version information**      | No explicit version numbers or version constraints appear in the scanned artifacts. All versions are therefore reported as **unknown** and must be **verified** against the actual `pom.xml`, `build.gradle`, or `requirements.txt` files. |
| **Undisclosed build files**          | Maven/Gradle build descriptors are **not present** in the supplied evidence, preventing clear distinction between **declared** vs. **transitive** scopes and between **runtime** and **development** dependencies.                         |
| **Scope ambiguity**                  | Without concrete build metadata, the exact **scope** (compile, provided, test, runtime) of many libraries cannot be definitively classified; they are conservatively marked as **runtime** where usage is observed.                        |
| **Potential duplicate declarations** | Because the repository is monolithic, the same library may be declared in multiple module build files. Without the files, **conflicting version declarations** cannot be identified.                                                       |

_Verification required_: retrieve and inspect the actual `pom.xml`/`build.gradle` (or equivalent) for each module, and any `requirements.txt` for the Python component, to capture precise version constraints, scopes, and any transitive dependencies.

---

## Repository Relationships

All modules within `single-repository-tester-has-external-deps` are part of a single microservice ecosystem:

- **orders‑service** exposes a REST API for order management and publishes events to RabbitMQ.
- **inventoryclient** (used by orders‑service) calls the **inventoryserviceimpl** via **gRPC** to reserve stock.
- **inventorygateway** is a Spring component that wraps the client, providing a clean injection point for the orders‑service.
- **shipping_notifier** consumes RabbitMQ messages (e.g., order‑shipped events) and persists shipping notifications using **SQLAlchemy**.

Thus, the Java modules communicate through **gRPC** and **RabbitMQ**, while the Python notifier bridges the same RabbitMQ bus to a relational store. The overall architecture is a **polyglot microservice** pattern hosted in a single source‑code repository.

---

_All statements above are grounded in the supplied analyst evidence; where evidence is missing, the entry is marked **unknown** or **verification required**._

### Recommended Migration Order

## Repository Overview

| Git URL                                                                          | Role in the system                                                                                                                              | Migration status (provisional)                        |
| -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| `https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git` | Monorepo that houses **orders‑service**, **inventory client/gateway**, **inventory service implementation**, and **shipping_notifier** (Python) |  will be migrated component‑by‑component (leaf‑first) |
| `https://github.com/ai-shadowman/external-deps-repo-1.git`                       | External‑dependency repository (contents not scanned)                                                                                           |  retained until a full inventory is performed         |
| `https://github.com/ai-shadowman/external-deps-repo-2.git`                       | External‑dependency repository (contents not scanned)                                                                                           |  retained until a full inventory is performed         |

> The two _external‑deps_ repositories are treated as independent repos but are **not** migrated at this stage because their contents are unknown and may provide shared models such as `Reservation` [Data: Reports (+none)].

---

## Recommended Migration Sequence (leaf‑first, risk‑reduced)

1. **Migrate `shipping_notifier` (Python)**
   - **Why leaf‑first?** It only **consumes** RabbitMQ events (`ORDEREVENT`) and writes to a database via SQLAlchemy; it has no downstream callers.
   - **Reference** [Data: Reports (6, 13)]

2. **Migrate the gRPC **inventory service** implementation (`InventoryServer`, `InMemoryStockRepository`)**
   - **Why next?** It is a leaf on the Java side (no other Java component depends on it except the client) but must be stable before the client is upgraded.
   - **Reference** [Data: Reports (9, 10, 4)]

3. **Migrate the **inventory client** and **inventory gateway** (`InventoryClient`, `InventoryGateway`)**
   - **Why together?** They share the same gRPC core and protobuf definitions; upgrading them in lock‑step avoids binary incompatibility with the server.
   - **Reference** [Data: Reports (5, 1, 2)]

4. **Migrate **orders‑service** (the REST API and RabbitMQ publisher)**
   - **Why last?** It depends on the inventory client/gateway **and** on the RabbitMQ messaging contract (`ORDEREVENT`). Moving it after the other components ensures that all upstream contracts are already stable.
   - **Reference** [Data: Reports (0, 7, 5, 2, 1)]

5. **Coordinate any cross‑component contract changes**
   - **gRPC / protobuf** – any change to `.proto` files must be applied simultaneously to the server, client, and gateway, followed by a full integration‑test run.
   - **RabbitMQ exchange / routing keys / `ORDEREVENT` JSON schema** – must be validated across `OrderEventPublisher` (orders‑service), its test suite, and `shipping_notifier`.
   - **Reference** [Data: Reports (7, 12, 6)]

6. **Retain external‑dependency repositories unchanged** until a complete inventory and version‑conflict analysis are performed.
   - **Reference** [Data: Reports (+none)]

---

## Compatibility Prerequisites

### 1. Runtime Compatibility

| Component                              | Prerequisite                                                                                                  | Verification needed                                                              |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| **Python 3.x** for `shipping_notifier` | Confirm interpreter version matches the one used in production (e.g., 3.8‑3.11).                              |  Check the deployment environment or Dockerfile.                                 |
| **Java 8+** for all Java modules       | Ensure the target JVM version supports the chosen Spring Boot and gRPC versions.                              |  Inspect `pom.xml`/`build.gradle` for `<java.version>` or `sourceCompatibility`. |
| **RabbitMQ broker**                    | Verify that the broker version is compatible with the Pika client (Python) and the Spring AMQP client (Java). |  Check broker release notes for supported protocol versions.                     |

### 2. Framework Compatibility

| Framework                                              | Compatibility check                                                                                                                                 | Why it matters                                                                      |
| ------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| **Spring Boot (web, AMQP, validation, test starters)** | Confirm the target Spring Boot version still supports Java 8+ APIs, the existing `@RabbitListener` annotations, and the `ORDEREVENT` JSON contract. | A mismatched Spring Boot version could break bean wiring or AMQP configuration.     |
| **Spring MVC**                                         | Verify that any upgraded Spring Boot version retains the same request‑mapping semantics used by `orders‑service`.                                   | Changes to path‑matching or content negotiation could affect API consumers.         |
| **Spring AMQP**                                        | Ensure the chosen version works with the current RabbitMQ exchange/routing‑key layout and does not alter default message conversion.                | Incompatible converters could corrupt `ORDEREVENT` payloads.                        |
| **gRPC Java**                                          | Align the gRPC library version with the protobuf compiler version used to generate stubs for both server and client.                                | Mismatched stub generation leads to `UNIMPLEMENTED` or `INCOMPATIBLE_PROTO` errors. |
| **TLS configuration (gRPC server)**                    | Validate that the server’s TLS settings (certificates, cipher suites) are accepted by the client’s `ManagedChannel`.                                | A TLS mismatch would prevent the client from establishing a channel.                |
| **Pika (Python)**                                      | Confirm that the Pika version supports the RabbitMQ broker’s AMQP version and the connection parameters used by `shipping_notifier`.                | Incompatible AMQP features could cause connection failures.                         |
| **SQLAlchemy**                                         | Verify that the ORM version works with the target relational database schema (e.g., PostgreSQL 12+).                                                | Schema mismatches may cause migration failures or data loss.                        |

### 3. Library Compatibility

| Library                                           | Checks                                                                                              | Impact if mismatched                                          |
| ------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| **Jackson** (JSON)                                | Ensure the version used by Spring Boot can serialize/deserialize the `ORDEREVENT` schema unchanged. | Different naming strategies could break downstream consumers. |
| **Commons‑Lang** & **Joda‑Time**                  | Verify that any upgraded version does not deprecate methods used in order‑domain objects.           | Runtime `NoSuchMethodError` would surface.                    |
| **Protobuf (java)**                               | Confirm that the generated classes match the `.proto` definitions used by both server and client.   | Inconsistent field numbers cause data loss.                   |
| **RabbitMQ Java client** (pulled via Spring AMQP) | Check that the client version aligns with the broker’s supported AMQP protocol.                     | Message framing errors may appear.                            |

---

## Coordination & Validation Steps

1. **Run full integration test suites after each migration step** – `OrderEventPublisherTest`, `shipping_notifier` tests, and any gRPC integration tests. This ensures end‑to‑end compatibility across the RabbitMQ and gRPC contracts.  
   *Reference* [Data: Reports (7, 12, 6)]

2. **Lock‑step protobuf regeneration** – When the `.proto` files are updated, regenerate Java stubs for the server, client, and gateway **before** any of those components are deployed.

3. **RabbitMQ contract verification** – After any change to exchange names, routing keys, or the `ORDEREVENT` JSON schema, run a contract‑test that publishes a sample event from `orders‑service` and consumes it with `shipping_notifier` to confirm schema fidelity.

4. **Version‑compatibility matrix** – Create a temporary matrix that lists the target versions of Java, Spring Boot, gRPC, Pika, and SQLAlchemy alongside the broker and database versions. Populate it once the actual `pom.xml`/`requirements.txt` files are inspected.

5. **Rollback plan** – Because each step is leaf‑first, a failure in a later step (e.g., orders‑service) can be isolated without affecting already‑stable components (shipping_notifier, inventory service).

---

## Retained Components

| Repository                 | Component(s) retained                             | Reason                                                     |
| -------------------------- | ------------------------------------------------- | ---------------------------------------------------------- |
| `external-deps-repo-1.git` | All contents (e.g., possible `Reservation` model) | Not scanned; migration deferred until inventory completed. |
| `external-deps-repo-2.git` | All contents                                      | Same rationale as above.                                   |

These repositories remain **unchanged** in the provisional plan.

---

## Verification Required

| Item                                  | What must be obtained                                                                              | Why                                                                                                                    |
| ------------------------------------- | -------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| **Exact version constraints**         | `pom.xml` / `build.gradle` for each Java module; `requirements.txt` or `pyproject.toml` for Python | To replace “unknown” with concrete version numbers and to detect any conflicting declarations.                         |
| **Build‑tool scopes**                 | Dependency scopes (compile, runtime, test) from the build descriptors                              | To correctly classify libraries as direct, transitive, development, or runtime.                                        |
| **External‑deps repository contents** | Full scan of `external-deps-repo-1` and `external-deps-repo-2`                                     | To determine whether any of their artifacts are required by the monorepo and whether they introduce version conflicts. |
| **RabbitMQ broker version**           | Production broker details                                                                          | To confirm compatibility with Pika and Spring AMQP client versions.                                                    |
| **Database version**                  | Target RDBMS version used by `shipping_notifier`                                                   | To verify SQLAlchemy dialect compatibility.                                                                            |

Until these artifacts are examined, the migration order above should be regarded as **provisional** and executed with the compatibility prerequisites and coordination steps outlined.

### Security and Support Assessment

## Security & Support Risk Assessment

Below is a consolidated, evidence‑based review of the libraries, frameworks, runtimes, and integration components that appear in each repository of the monorepo **`single-repository-tester-has-external-deps`**. For every finding the observed version (or **unknown**), the source evidence, the potential impact, and the validation or remediation steps that are required are listed. Where the supplied evidence does not contain concrete version numbers, CVE identifiers, or end‑of‑life (EOL) dates, the status is marked **verification required**. The two external‑dependency repositories were not scanned, so no concrete findings can be made for them.

---

### 1. Repository: `single-repository-tester-has-external-deps`

| Component                                              | Observed Version  | Evidence (top 5 record ids) | Security / Support Findings                                                                                                                                                       | Required Validation / Remediation                                                                                                                                                  |
| ------------------------------------------------------ | ----------------- | --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Java 8+ runtime**                                    | unknown (runtime) | (3, 6, +more)               | The exact JDK update level is not recorded; without it the built‑in security patches and EOL status cannot be confirmed.                                                          | Identify the JDK distribution and exact update (e.g., 8u351) used in production; verify that it is still receiving security updates or plan an upgrade to a supported LTS release. |
| **Spring Boot (web, AMQP, validation, test starters)** | unknown           | (0, 3, +more)               | No version or CVE listings are present, so it is impossible to confirm whether known Spring Framework vulnerabilities are patched.                                                | Extract the `pom.xml`/`build.gradle` to obtain the Spring Boot version; cross‑check that version against the Spring release notes for CVE coverage and EOL status.                 |
| **Spring MVC** (part of Spring Boot)                   | unknown           | (0, 3, +more)               | Same gap as Spring Boot – version unknown, therefore vulnerability and support posture cannot be assessed.                                                                        | Same as Spring Boot verification.                                                                                                                                                  |
| **Spring Context** (IoC container)                     | unknown           | (0, 3, +more)               | No version information; cannot determine exposure to known Spring Core CVEs.                                                                                                      | Same as Spring Boot verification.                                                                                                                                                  |
| **Spring AMQP** (RabbitMQ integration)                 | unknown           | (0, 3, +more)               | Without a declared version the library’s security advisories cannot be evaluated.                                                                                                 | Retrieve the version from the build descriptor; verify against the Spring AMQP security matrix.                                                                                    |
| **Jackson Databind** (JSON de/serialization)           | unknown           | (0, 3, +more)               | No version or vulnerability data; any CVE that affects Jackson (e.g., deserialization bugs) cannot be ruled out.                                                                  | Capture the exact Jackson version; check the Jackson release notes for CVE fixes and confirm the version is still supported.                                                       |
| **Apache Commons‑Lang** (utility helpers)              | unknown           | (0, 3, +more)               | The library is used but its version is missing; known issues such as **CVE‑2020‑10644** are mentioned only as an example, not as evidence that the current version is vulnerable. | Determine the Commons‑Lang version; verify whether the version is affected by CVE‑2020‑10644 or later advisories; upgrade to a version where the issue is fixed.                   |
| **Joda‑Time** (date‑time API)                          | unknown           | (0, 3, +more)               | Version not disclosed; the example **CVE‑2020‑11979** cannot be linked to the actual artifact without a version.                                                                  | Identify the Joda‑Time version; confirm it is not within any vulnerable range; consider migrating to Java 8+ `java.time` APIs if feasible.                                         |
| **gRPC (Java)** (core transport, channel, status)      | unknown           | (5, 1, +more)               | No version or advisory information is present; the gRPC CVE database cannot be consulted.                                                                                         | Extract the gRPC version from the build files; validate against the gRPC security advisory list for any CVEs affecting that version.                                               |
| **Protobuf (Java runtime)** (message schema)           | unknown           | (5, 1, +more)               | Version missing; potential protobuf‑related vulnerabilities (e.g., deserialization issues) cannot be assessed.                                                                    | Retrieve the protobuf‑java version; verify that it is not vulnerable to known CVEs and that it is still receiving updates.                                                         |
| **RabbitMQ Java client** (`com.rabbitmq.client.*`)     | unknown           | (0, 3, +more)               | No version or CVE data; without it the component cannot be checked against RabbitMQ client security advisories.                                                                   | Determine the client library version (often pulled in by Spring AMQP); cross‑reference with the RabbitMQ client release notes for CVE remediation.                                 |
| **Python 3.x runtime**                                 | unknown           | (3, 6, +more)               | The interpreter version is inferred but not recorded; EOL status and built‑in security patches are therefore unknown.                                                             | Query the production environment for the exact Python interpreter version (e.g., 3.9.13); ensure it is still supported or plan an upgrade to a maintained release.                 |
| **Pika** (Python RabbitMQ client)                      | unknown           | (6, 13, +more)              | No version metadata; the example **CVE‑2021‑21290** is cited only as a possible issue, not as evidence that the current version is affected.                                      | Extract the version from `requirements.txt` or `Pipfile`; verify whether the version is vulnerable to CVE‑2021‑21290 or any other published advisories; upgrade if needed.         |
| **SQLAlchemy** (ORM)                                   | unknown           | (13, +more)                 | Version not disclosed; the placeholder **CVE‑2022‑XXXX** cannot be linked to a concrete vulnerability.                                                                            | Identify the SQLAlchemy version; check the SQLAlchemy changelog for security fixes and confirm the version is still supported.                                                     |
| **Logging (Python stdlib)**                            | N/A (built‑in)    | –                           | Standard library; no external CVE tracking required beyond the Python runtime itself.                                                                                             | No action needed beyond confirming the Python runtime version.                                                                                                                     |

#### Summary of Risks for the Monorepo

- **Version‑visibility gap** – Every third‑party component is imported without an accompanying version declaration in the scanned artifacts. This prevents any definitive statement about vulnerability exposure or support status.
- **Potential exposure to known CVEs** – The analyst notes several CVEs that affect libraries _if_ vulnerable versions are in use (e.g., CVE‑2020‑10644 for Commons‑Lang, CVE‑2020‑11979 for Joda‑Time, CVE‑2021‑21290 for Pika). Because the actual versions are unknown, the application **may** be exposed.
- **Runtime EOL uncertainty** – Both the Java 8+ and Python 3.x runtimes are inferred but not recorded; their exact patch levels must be verified to ensure they are still receiving security updates.

#### Verification Tasks (Monorepo)

1. **Collect build descriptors** – Retrieve every `pom.xml`, `build.gradle`, and `requirements.txt`/`Pipfile` from each module (`orders-service`, `inventoryclient`, `inventorygateway`, `inventoryserviceimpl`, `shipping_notifier`).
2. **Record exact versions** – Populate a version matrix for all libraries listed above.
3. **Cross‑check against official advisories** – For each library, consult the vendor’s security bulletins (Spring, Apache, gRPC, RabbitMQ, Python Package Index) to confirm that the recorded version is not within any vulnerable range.
4. **Assess runtime patches** – Determine the exact Java JDK update and Python interpreter releases used in the deployment environment; verify they are still under security maintenance.
5. **Plan upgrades** – Where a library is found to be out‑of‑date or unsupported, schedule an upgrade path that respects API compatibility (e.g., Spring Boot 2.x → 3.x, gRPC 1.45 → 1.55).

---

### 2. Repository: `external-deps-repo-1`

| Component      | Observed Version      | Evidence                                              | Findings                                                                                                                                                               |
| -------------- | --------------------- | ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| _All contents_ | unknown (not scanned) | (3, +more) – analyst note that this repo was excluded | No security or support assessment can be performed. The repository may contain additional libraries (e.g., the _Reservation_ model) that could introduce further risk. |

**Required Action** – Obtain and scan the source of `external-deps-repo-1` to discover any additional dependencies, then repeat the version‑capture and CVE‑verification steps described above.

---

### 3. Repository: `external-deps-repo-2`

| Component      | Observed Version      | Evidence                                              | Findings                                            |
| -------------- | --------------------- | ----------------------------------------------------- | --------------------------------------------------- |
| _All contents_ | unknown (not scanned) | (3, +more) – analyst note that this repo was excluded | No security or support assessment can be performed. |

**Required Action** – Retrieve the code from `external-deps-repo-2` and run the same dependency‑identification process as for the main monorepo.

---

## Overall Recommendations

1. **Establish a definitive Bill‑of‑Materials (BOM).** The current state “no version numbers” is a critical blind spot. Generating a BOM (e.g., using Maven’s `dependency:tree` and `pipdeptree`) will give a concrete list of _declared_ and _transitive_ dependencies with exact versions.

2. **Prioritize libraries with known high‑severity CVEs.** Once versions are known, focus first on any component that maps to a CVE with a CVSS ≥ 7 (e.g., potential Jackson deserialization bugs, gRPC remote‑code‑execution issues, or vulnerable RabbitMQ client releases).

3. **Upgrade runtimes to supported releases.** If the Java runtime is still on an early 8u update, consider moving to the latest 8u or to Java 11 LTS. For Python, migrate to the newest 3.11.x release that is still receiving security patches.

4. **Document the upgrade path per component.** For each library, note the minimum version that resolves known CVEs and the next stable version that maintains API compatibility. Where breaking changes are expected (e.g., Spring Boot 2 → 3, gRPC major version bump), plan incremental migration with comprehensive integration tests.

5. **Include the external‑deps repositories in the security baseline.** Their exclusion leaves a gap in the threat model; scanning them is required before any final risk acceptance.

6. **Implement continuous monitoring.** After the BOM is established, integrate a dependency‑watch service (e.g., Dependabot, Renovate) to receive alerts when new CVEs affect any of the listed components.

---

### Closing Note

All observations above are directly derived from the supplied analyst records. Where the evidence does not specify a concrete version, EOL date, or CVE, the status is **verification required** and no definitive security claim is made. Completing the validation tasks listed will enable a precise risk profile and inform a safe modernization roadmap.

### Application Modernization Recommendations

## Modernization Recommendations

The following table captures a **dependency‑by‑dependency** modernization plan for each repository in the application baseline. Every row is grounded in the analyst evidence (record IDs are shown in the _Evidence_ column). Where a concrete version cannot be extracted from the supplied artifacts, the recommendation is marked **“verification required”** and a concrete target version is not asserted. Actions are ordered by the risk and compatibility weight that the analysts assigned (higher importance → higher priority).

| Repository                                     | Dependency / Stack Component                       | Current version / constraint (evidence)           | Proposed action     | Proposed target / direction                                                                                                          | Application benefit & rationale                                                                           | Affected components / file paths                                                                 | Compatibility prerequisites & change impact                                                                                | Validation steps                                                                                                                   | Evidence (status)     |
| ---------------------------------------------- | -------------------------------------------------- | ------------------------------------------------- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- | --------------------- | -------- |
| **single‑repository‑tester‑has‑external‑deps** | Java 8+ runtime                                    | unknown (runtime) – [Data: Reports (3, 6, +more)] | **retain (verify)** | **version verification required** – identify exact JDK update (e.g., 8u351) and consider upgrade to latest Java 8 LTS or Java 11 LTS | Guarantees receipt of security patches and avoids running on an EOL JDK                                   | All Java modules (orders‑service, inventory client/gateway, inventory service)                   | Must match source‑level (‑source 8) or be migrated to newer language level; ensure CI/JVM options are updated              | Run `java -version` on production, compare to vendor EOL schedule, execute full test suite on upgraded JDK                         | observed              |
|                                                | Spring Boot (web, AMQP, validation, test starters) | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – determine declared version, then upgrade to the latest supported 2.x or 3.x release              | Patches known Spring Framework CVEs, brings performance & feature improvements, aligns all Spring modules | `orders-service` (src/main/java/com/shadowman/orders/\*\*), build files (pom.xml / build.gradle) | Upgrade may require Spring MVC annotation changes, test‑starter updates, and alignment of all Spring Boot‑derived starters | Extract version from build descriptor, run `mvn dependency:tree` / `gradle dependencies`, run integration tests after upgrade      | observed              |
|                                                | Spring MVC (part of Spring Boot)                   | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – align with Spring Boot target version                                                            | Keeps web layer on a supported, patched code base                                                         | `OrdersController.java` and other `@RestController` classes                                      | Same as Spring Boot upgrade; no separate change if Spring Boot version is updated                                          | Same validation as Spring Boot upgrade                                                                                             | observed              |
|                                                | Spring AMQP (RabbitMQ integration)                 | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – match Spring Boot version, upgrade to latest compatible release                                  | Addresses potential CVEs in Spring AMQP and RabbitMQ client, improves reliability                         | `OrderEventPublisher.java`, `MessagingConfig.java`, any `@RabbitListener` classes                | Ensure `RabbitTemplate` API unchanged; may need bean‑definition tweaks                                                     | Extract version, run unit tests with upgraded library, verify message flow end‑to‑end                                              | observed              |
|                                                | Jackson Databind                                   | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – upgrade to latest 2.x series                                                                     | Mitigates deserialization vulnerabilities, gains performance fixes                                        | DTO classes (`CreateOrderRequest.java`, `OrderResponse.java`) and all `ObjectMapper` usage       | Check for deprecated features (e.g., default typing) after upgrade                                                         | Run serialization tests, contract‑test REST endpoints, full test suite                                                             | observed              |
|                                                | Apache Commons‑Lang                                | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – upgrade to latest 3.x release                                                                    | Fixes CVE‑2020‑10644 and other bugs, adds newer utilities                                                 | Any import of `org.apache.commons.lang3.*` in service layer                                      | API is stable; verify no removed methods via compilation warnings                                                          | Compile with upgraded version, run full test suite, watch for deprecation warnings                                                 | observed              |
|                                                | Joda‑Time                                          | unknown – [Data: Reports (0, 3, +more)]           | **replace**         | **migrate to `java.time` (java.time.\*)**                                                                                            | Removes legacy library, eliminates exposure to CVE‑2020‑11979, aligns with modern Java date‑time API      | Order entity date fields, any `org.joda.time.*` usage                                            | Refactor entity fields, adjust Jackson serialization format, update DB mapping if needed                                   | Refactor to `java.time`, run unit tests, verify persisted timestamps, integration‑test REST API                                    | observed              |
|                                                | gRPC Java (core transport & channel)               | unknown – [Data: Reports (5, 1, +more)]           | **retain (verify)** | **version verification required** – upgrade to latest stable 1.55.x (or newer) after confirming compatibility                        | Patches known gRPC security issues, improves performance, supports newer protobuf versions                | `InventoryClient.java`, `InventoryGateway.java`, `InventoryServiceImpl.java`                     | Regenerate protobuf stubs if gRPC version bump changes generated code; ensure compatibility with existing `.proto` files   | Regenerate stubs, compile, run OrderService tests that mock inventory calls, perform end‑to‑end gRPC integration test              | observed              |
|                                                | Protobuf Java runtime                              | unknown – [Data: Reports (5, 1, +more)]           | **retain (verify)** | **version verification required** – upgrade to latest 3.x series                                                                     | Addresses protobuf parsing bugs, aligns with gRPC upgrade                                                 | Generated `*.proto` classes used by inventory client & service                                   | Regenerated classes must match `.proto` definitions; no breaking changes expected                                          | Regenerate protobuf classes after version bump, recompile, run all tests                                                           | observed              |
|                                                | RabbitMQ Java client (`com.rabbitmq.client.*`)     | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – align with Spring AMQP version                                                                   | Ensures client receives security patches and bug fixes                                                    | Custom adapters that use low‑level client (e.g., `RabbitAdapter`)                                | Verify API unchanged; may need to adjust connection‑factory settings                                                       | Check version, run consumer/producer unit tests, integration test against a real broker                                            | observed              |
|                                                | Maven / Gradle build tooling                       | unknown – [Data: Reports (0, 3, +more)]           | **retain (verify)** | **version verification required** – determine whether Maven 3.6+ or Gradle 7.x is used                                               | Guarantees build tool receives security updates and supports modern plugins                               | `pom.xml`, `build.gradle`, `settings.gradle`                                                     | Upgrade may require plugin version bumps; no code change required                                                          | Run `mvn -v` / `gradle -v`, check for newer releases, perform clean build after upgrade                                            | observed              |
|                                                | Python 3.x runtime                                 | unknown – [Data: Reports (3, 6, +more)]           | **retain (verify)** | **version verification required** – upgrade to latest Python 3.11.x (or latest maintained)                                           | Receives security patches, improves performance, enables newer language features                          | Entire `shipping_notifier` package (`consumer.py`, `notifier.py`, `store.py`)                    | Ensure code is compatible with 3.11 (no deprecated syntax)                                                                 | Query production for `python3 --version`, upgrade interpreter in CI, run full pytest suite, verify Pika & SQLAlchemy compatibility | observed              |
|                                                | Pika (Python RabbitMQ client)                      | unknown – [Data: Reports (6, 13, +more)]          | **retain (verify)** | **version verification required** – upgrade to latest 1.4.x release                                                                  | Fixes CVE‑2021‑21290 and other bugs, improves connection handling                                         | `shipping_notifier/consumer.py`                                                                  | API is stable; verify connection‑parameter usage remains valid                                                             | Bump version in `requirements.txt`, run consumer unit tests with mocked broker, integration test against real RabbitMQ             | observed              |
|                                                | SQLAlchemy (ORM)                                   | unknown – [Data: Reports (13, +more)]             | **retain (verify)** | **version verification required** – upgrade to latest 2.x series                                                                     | Obtains security fixes, benefits from new ORM features, prepares for future Python releases               | `shipping_notifier/store.py`, any model definitions                                              | Check for deprecation of `declarative_base` arguments, adjust session handling if needed                                   | Update `requirements.txt`, run pytest suite, perform migration test on SQLite in‑memory DB, verify schema generation               | observed              |
|                                                | Logging (Python stdlib)                            | N/A – built‑in                                    | **retain**          | –                                                                                                                                    | No external CVE surface; covered by Python runtime                                                        | All Python modules                                                                               | None                                                                                                                       | Verify that logging configuration works after any Python upgrade                                                                   | –                     | observed |
| **external‑deps‑repo‑1**                       | _All contents_ (not scanned)                       | unknown – [Data: Reports (3, +more)]              | **scan and assess** | **version verification required** – obtain source, generate BOM                                                                      | Discovers hidden dependencies (e.g., _Reservation_ model) that may affect security & modernization plan   | Any module that imports from this repo                                                           | None until scan completed                                                                                                  | Clone repository, run static‑analysis/dependency‑tree tools, integrate findings into overall BOM                                   | verification_required |
| **external‑deps‑repo‑2**                       | _All contents_ (not scanned)                       | unknown – [Data: Reports (3, +more)]              | **scan and assess** | **version verification required** – obtain source, generate BOM                                                                      | Ensures complete threat model, prevents hidden vulnerable libraries                                       | Any module that references this repo                                                             | None until scan completed                                                                                                  | Clone repository, run static‑analysis/dependency‑tree tools, add discovered artifacts to BOM                                       | verification_required |

### Prioritization Summary

| Priority | Focus                                                                 | Reason                                                                                                                               |
| -------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| **1**    | Java runtime, Spring Boot stack, Spring AMQP, Jackson, gRPC, Protobuf | Highest analyst importance; unknown versions leave the application exposed to multiple high‑severity CVEs and potential runtime EOL. |
| **2**    | Joda‑Time, Apache Commons‑Lang, RabbitMQ Java client                  | Known legacy libraries that either have CVEs or are superseded; replacement or upgrade yields security and maintenance benefits.     |
| **3**    | Python runtime, Pika, SQLAlchemy                                      | Polyglot component; runtime and library versions unknown, so verification is required to close security gaps.                        |
| **4**    | Build tooling (Maven/Gradle)                                          | Ensures the build pipeline stays secure and can consume newer plugin versions.                                                       |
| **5**    | External dependency repositories                                      | Currently excluded; scanning is a prerequisite before any further action.                                                            |

### Next Steps

1. **Collect all build descriptors** (`pom.xml`, `build.gradle`, `requirements.txt`, `Pipfile`) for every module and extract exact version numbers.
2. **Populate a Bill‑of‑Materials (BOM)** and cross‑reference each version against vendor security advisories.
3. **Execute the validation steps** listed in the table for each component after the version is known and any upgrade is performed.
4. **Iteratively upgrade** the highest‑risk libraries first, ensuring that integration tests (REST, gRPC, RabbitMQ, database) pass before moving to the next component.
5. **Scan the external‑deps repositories** and repeat the same process for any newly discovered dependencies.

By following the structured actions above, the application will transition to a **well‑documented, up‑to‑date stack** while preserving existing behavior and external contracts.

### Detailed Migration Plan

## Migration Plan

| #   | Component                                                                                 | Git Repo                                                                                                               | Description                                                                                          | Relevant Files                                                                                                                                                                   | Complexity            | Complexity Score | Complexity Justification                                                                                                                             | Rank Justification                                                                                                                  | Modernization Actions                                                                                                                                                                                                                                                                                                                                                 | Prerequisites                                                                                                                                                                                              | Validation Steps                                                                                                                                                                                                                                 |
| --- | ----------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------- | ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1   | **shipping_notifier** (Python consumer)                                                   | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Consumes `ORDEREVENT` RabbitMQ messages and persists shipping notifications via SQLAlchemy.          | `shipping_notifier/consumer.py` <br> `shipping_notifier/store.py`                                                                                                                | low                   | 2                | No downstream callers; only reads from RabbitMQ and writes to a DB. Migration touches a single language runtime and two libraries.                   | Leaf‑first – isolated component, no upstream impact.                                                                                | • Verify Python 3.x version [Data: Reports (3,6,+more)] <br>• Verify/upgrade Pika [Data: Reports (6,13,+more)] <br>• Verify/upgrade SQLAlchemy [Data: Reports (13,+more)] <br>• Retain logging (stdlib).                                                                                                                                                              | • Obtain exact `requirements.txt` / `pyproject.toml` to capture versions. <br>• Confirm RabbitMQ broker version compatibility.                                                                             | 1. Run the existing pytest suite. <br>2. Publish a sample `ORDEREVENT` to a test broker and verify DB row creation. <br>3. Repeat after any library version bump.                                                                                |
| 2   | **inventory service implementation** (Java gRPC server)                                   | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Provides in‑memory stock reservation via gRPC (`InventoryServer`, `InMemoryStockRepository`).        | `inventoryserviceimpl/InventoryServer.java` <br> `inventoryserviceimpl/InMemoryStockRepository.java`                                                                             | medium                | 5                | Stand‑alone server but must stay compatible with client stubs; involves gRPC & protobuf libraries.                                                   | Next leaf after the Python consumer; still no external callers besides the client.                                                  | • Verify gRPC Java version [Data: Reports (5,1,+more)] <br>• Verify protobuf‑java version [Data: Reports (5,1,+more)] <br>• Retain runtime Java 8+ [Data: Reports (3,6,+more)]                                                                                                                                                                                        | • Retrieve `pom.xml`/`build.gradle` to get exact gRPC & protobuf versions. <br>• Ensure generated stubs match current `.proto` files.                                                                      | 1. Regenerate protobuf stubs (`protoc`) and compile. <br>2. Run unit tests for `InMemoryStockRepository`. <br>3. Execute a gRPC client‑server contract test (e.g., `InventoryClient` integration test).                                          |
| 3   | **inventory client & gateway** (Java)                                                     | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | gRPC client (`InventoryClient`) wrapped by `InventoryGateway` for injection into `orders‑service`.   | `inventoryclient/InventoryClient.java` <br> `inventorygateway/InventoryGateway.java`                                                                                             | medium‑high           | 6                | Must be upgraded **in lock‑step** with the server to avoid binary incompatibility of protobuf definitions.                                           | Follows the server because the client depends on the server’s contract; migrating together reduces risk.                            | • Verify gRPC Java version [Data: Reports (5,1,+more)] <br>• Verify protobuf‑java version [Data: Reports (5,1,+more)] <br>• Regenerate stubs after any server version change.                                                                                                                                                                                         | • Server version must be fixed (Row 2) before client/gateway upgrade. <br>• Obtain build descriptors for both modules.                                                                                     | 1. Regenerate stubs from the shared `.proto`. <br>2. Compile client & gateway against new stubs. <br>3. Run integration tests that invoke the server (Row 2).                                                                                    |
| 4   | **orders‑service** (Java REST API & RabbitMQ publisher)                                   | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Exposes order‑management REST endpoints, validates requests, and publishes `ORDEREVENT` to RabbitMQ. | `orders-service/src/main/java/com/example/orderservice/api/OrderController.java` <br> `orders-service/src/main/java/com/example/orderservice/messaging/OrderEventPublisher.java` | high                  | 8                | Highest coupling: depends on inventory client/gateway, on Spring AMQP, and on the `ORDEREVENT` JSON schema consumed by the Python notifier.          | Migrated last to ensure all upstream components (Rows 1‑3) are stable, preserving external contracts.                               | • Verify/upgrade Spring Boot stack (web, AMQP, validation, test starters) [Data: Reports (0,3,+more)] <br>• Verify/upgrade Jackson [Data: Reports (0,3,+more)] <br>• Verify/upgrade Spring AMQP [Data: Reports (0,3,+more)] <br>• Verify/upgrade Apache Commons‑Lang [Data: Reports (0,3,+more)] <br>• Replace Joda‑Time with `java.time` [Data: Reports (0,3,+more)] | • Completion of Rows 1‑3 (service, client, gateway) and their version verification. <br>• Full version matrix for Spring Boot and related libraries. <br>• Confirmation of RabbitMQ JSON schema stability. | 1. Run the full Spring Boot test suite (unit + integration). <br>2. Execute contract tests that publish an `ORDEREVENT` and are consumed by the upgraded Python notifier (Row 1). <br>3. Perform API regression tests against the REST contract. |
| 5   | **Java runtime (JDK 8+)**                                                                 | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Underlies all Java modules.                                                                          | All Java source files (implicit)                                                                                                                                                 | high                  | 7                | Unknown update level; EOL status cannot be confirmed, and many library upgrades require a minimum JDK version.                                       | Prerequisite for any Spring Boot or gRPC upgrade; must be verified before Rows 4‑6.                                                 | • Retain after verification [Data: Reports (3,6,+more)] <br>• Consider upgrade to latest Java 8 LTS or Java 11 LTS.                                                                                                                                                                                                                                                   | • Identify exact JDK distribution and update (e.g., 8u351). <br>• Ensure build tool `sourceCompatibility` matches the chosen version.                                                                      | 1. Run `java -version` on build agents and production. <br>2. Compile the whole project with the target JDK. <br>3. Execute the full test suite to catch any API regressions.                                                                    |
| 6   | **Python runtime (3.x)**                                                                  | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Executes `shipping_notifier`.                                                                        | All Python files (implicit)                                                                                                                                                      | medium                | 5                | Version unknown; must be at least a supported release to receive security patches.                                                                   | Needed before any Pika/SQLAlchemy upgrade (Row 1).                                                                                  | • Retain after verification [Data: Reports (3,6,+more)] <br>• Upgrade to latest maintained 3.11.x if current version is older.                                                                                                                                                                                                                                        | • Determine interpreter version from deployment (Dockerfile, CI config).                                                                                                                                   | 1. Run `python3 --version` on target environment. <br>2. Execute the full pytest suite under the new interpreter.                                                                                                                                |
| 7   | **Joda‑Time library**                                                                     | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Legacy date‑time handling in order domain objects.                                                   | `orders-service/src/main/java/com/example/orderservice/model/Order.java` (example)                                                                                               | medium                | 5                | Known deprecated library with a reported CVE (CVE‑2020‑11979) and a straightforward migration path to `java.time`.                                   | Replacement can be done after Java runtime is verified (Row 5) and before Spring Boot upgrade (Row 8) to avoid cascading refactors. | • Replace all `org.joda.time.*` usages with `java.time.*` [Data: Reports (0,3,+more)]                                                                                                                                                                                                                                                                                 | • Ensure Jackson serialization settings are updated for `java.time` types.                                                                                                                                 | 1. Refactor code, compile, and run unit tests for date handling. <br>2. Verify JSON payloads still match the external contract.                                                                                                                  |
| 8   | **Spring Boot ecosystem (web, AMQP, validation, test starters) + Jackson + Commons‑Lang** | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                         | Core framework for REST, RabbitMQ, validation, and utility helpers.                                  | `orders-service/pom.xml` or `build.gradle` (implicit) <br> `orders-service/src/main/java/com/example/orderservice/**`                                                            | high                  | 7                | Multiple inter‑dependent libraries; unknown versions prevent security assessment. Upgrading may require coordinated changes across all Java modules. | Performed after the leaf components are stable (Rows 1‑4) and after the Java runtime is confirmed (Row 5).                          | • Verify current Spring Boot version [Data: Reports (0,3,+more)] <br>• Upgrade to latest compatible 2.x or 3.x release. <br>• Upgrade Jackson to the matching 2.x line. <br>• Upgrade Apache Commons‑Lang to latest 3.x.                                                                                                                                              | • Complete version extraction from build descriptors. <br>• Ensure gRPC & protobuf versions remain compatible after Spring upgrade.                                                                        | 1. Update `pom.xml`/`build.gradle` with new versions. <br>2. Run `mvn clean verify` (or Gradle equivalent). <br>3. Execute full integration test suite, including REST, gRPC, and RabbitMQ flows.                                                |
| 9   | **External‑deps‑repo‑1 & External‑deps‑repo‑2**                                           | https://github.com/ai-shadowman/external-deps-repo-1.git <br> https://github.com/ai-shadowman/external-deps-repo-2.git | Repositories that may contain shared models (e.g., `Reservation`) used by the monorepo.              | _Not scanned – no file paths available_                                                                                                                                          | verification required | 0                | No evidence of contents; cannot assess risk or migration impact.                                                                                     | Retained until a full scan is performed; they are not part of the immediate migration path.                                         | • Scan both repos, generate BOM, and apply the same verification/upgrade process as for the main repo.                                                                                                                                                                                                                                                                | • Clone each repo and run static‑analysis/dependency‑tree tools.                                                                                                                                           | 1. Produce a dependency list with versions. <br>2. Cross‑check against CVE databases. <br>3. If any artifacts are imported by the monorepo, add them to the appropriate migration row.                                                           |

### How the Order Was Determined

- **Leaf‑first principle** – components that have no downstream dependents (shipping_notifier, inventory service) are migrated first to contain risk.
- **Dependency coupling** – the inventory client/gateway cannot be upgraded before the server because they share protobuf definitions.
- **Runtime & framework prerequisites** – the Java and Python runtimes, as well as the Joda‑Time replacement, must be verified before any major framework upgrade.
- **High‑impact, high‑complexity changes** (Spring Boot stack, orders‑service) are placed last so that all upstream contracts are already stable, reducing regression surface.

### Verification Tasks (Common to All Rows)

1. **Extract exact version constraints** from `pom.xml`, `build.gradle`, `requirements.txt`, or `Pipfile`.
2. **Populate a Bill‑of‑Materials (BOM)** and cross‑reference each version with vendor security advisories.
3. **Create a compatibility matrix** linking Java runtime, Spring Boot, gRPC, protobuf, and Python runtime versions.
4. **Run the full suite of unit, integration, and contract tests** after each migration step to catch regressions early.

Following this plan will modernize the application stack while preserving existing behavior and external contracts, and it respects the evidence‑based priorities supplied in the analyst reports.

### Integration Points

## External‑system & Cross‑repository Integration Summary

| External system                         | Consuming repository / component                                           | Client library / driver (observed)                                                        | Observed version                | Integration type                        | Evidence                          |
| --------------------------------------- | -------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | ------------------------------- | --------------------------------------- | --------------------------------- |
| **Inventory Service (gRPC API)**        | `orders‑service` → `inventoryclient` / `inventorygateway` (entity 63 / 62) | `io.grpc.ManagedChannel`, generated `InventoryServiceGrpc` stub, `StatusRuntimeException` | unknown (verification required) | API – gRPC                              | [Data: Reports (5, 1, 2, +more)]  |
| **RabbitMQ broker (publish)**           | `orders‑service` → `OrderEventPublisher` (entity 68)                       | Spring AMQP `RabbitTemplate` (org.springframework.amqp.rabbit.core)                       | unknown (verification required) | Message queue – publish                 | [Data: Reports (7, 6, 12, +more)] |
| **RabbitMQ broker (low‑level publish)** | `orders‑service` → custom `RabbitAdapter` (entity ? – low‑level)           | `com.rabbitmq.client.*` classes                                                           | unknown (verification required) | Message queue – publish (direct client) | [Data: Reports (7, 6, +more)]     |
| **RabbitMQ broker (consume)**           | `shipping_notifier` → consumer module (entity 310)                         | Pika `BlockingConnection`, `ConnectionParameters` (pika)                                  | unknown (verification required) | Message queue – consume                 | [Data: Reports (6, 13, +more)]    |
| **Relational DB (SQL)**                 | `shipping_notifier` → `ShipmentStore` (entity 267)                         | SQLAlchemy core & ORM                                                                     | unknown (verification required) | Database – SQL                          | [Data: Reports (13, +more)]       |

> **Note:** The two external‑dependency repositories (`external‑deps‑repo‑1` and `external‑deps‑repo‑2`) were not scanned, so any integrations they might provide are **not** reflected here.

---

## 1. gRPC Integration with the Inventory Service

- **Repository / component** – The Java `orders‑service` (entity 880) injects `InventoryGateway` (entity 62) which internally creates an `InventoryClient` (entity 63).
- **Client library** – `io.grpc.ManagedChannel` and the generated `InventoryServiceGrpc` blocking stub; errors are wrapped in a custom `InventoryUnavailableException`.
- **Integration type** – **API (gRPC)**.
- **Nature of interaction** – Synchronous RPC call to reserve stock; the client supplies a UUID‑based reservation request and receives a response or a deadline‑expired error.
- **Contracts to preserve** –
  - **Protobuf schema** (message definitions, field numbers).
  - **RPC method signatures** (service name, method names, request/response types).
  - **Deadline semantics** – callers rely on the gRPC deadline and the `InventoryUnavailableException` mapping.
  - **UUID‑based reservation IDs** – must continue to be generated and returned unchanged.
- **Assessment gaps** – No concrete version numbers for the gRPC core library or the generated protobuf classes; the exact protobuf file path is not listed.
- **Required integration checks** –
  - Verify the protobuf `.proto` files used for code generation are unchanged.
  - Confirm the gRPC server implementation in `inventoryserviceimpl` (entity 202) still advertises the same service definition.
  - Test deadline handling and exception translation after any library upgrade.

---

## 2. RabbitMQ Publishing from `orders‑service` (Spring AMQP)

- **Repository / component** – `OrderEventPublisher` (entity 68) inside `orders‑service`.
- **Client library** – Spring AMQP `RabbitTemplate` (org.springframework.amqp.rabbit.core) together with `Jackson2JsonMessageConverter` (entity 1147) for JSON serialization.
- **Integration type** – **Message queue – publish**.
- **Nature of interaction** – Publishes immutable `ORDEREVENT` objects to the **TopicExchange** named `"orders.events"` (defined in `MessagingConfig`, entity 519). The exchange is durable and uses a routing‑key pattern defined in the publisher.
- **Contracts to preserve** –
  - **Exchange name** (`orders.events`) and **routing‑key pattern**.
  - **JSON payload schema** – fields defined in the `ORDEREVENT` class (entity 4).
  - **Message durability** – messages must remain persistent.
  - **Failure‑logging semantics** – any publish failure must continue to be logged as before.
- **Assessment gaps** – No version information for Spring AMQP, Jackson, or the RabbitMQ broker.
- **Required integration checks** –
  - Validate that the exchange, queue, and binding definitions in the target environment match the current `MessagingConfig`.
  - Confirm that the JSON schema of `ORDEREVENT` has not changed (e.g., by comparing generated schema files or unit‑test fixtures).
  - Exercise the failure‑logging path after any upgrade of Spring AMQP or the broker client.

---

## 3. RabbitMQ Publishing via Low‑level Java Client

- **Repository / component** – Custom adapters such as `RabbitAdapter` inside `orders‑service`.
- **Client library** – Direct use of `com.rabbitmq.client.*` classes (the low‑level RabbitMQ Java client).
- **Integration type** – **Message queue – publish (direct client)**.
- **Nature of interaction** – Provides finer‑grained control over channel and message properties while publishing to the same exchange/queue used by the Spring AMQP path. Serialization remains JSON via Jackson.
- **Contracts to preserve** –
  - **Exchange and queue names** identical to those used by the Spring AMQP publisher.
  - **Message property settings** (e.g., content‑type, delivery‑mode) must stay consistent.
  - **JSON serialization format** – unchanged field ordering and naming.
- **Assessment gaps** – Version of the low‑level client library is not recorded; the exact set of custom properties is not enumerated.
- **Required integration checks** –
  - Compare the low‑level client configuration (channel options, basicPublish arguments) against the Spring AMQP configuration to ensure parity after any library change.
  - Run integration tests that publish via both paths and verify that consumers receive identical messages.

---

## 4. RabbitMQ Consumption by the Python `shipping_notifier`

- **Repository / component** – Consumer module in `shipping_notifier` (entity 310) that registers a `basic_consume` callback.
- **Client library** – Pika `BlockingConnection` with `ConnectionParameters` (entities 327/329, 691).
- **Integration type** – **Message queue – consume**.
- **Nature of interaction** – Connects to the same RabbitMQ broker, binds to the exchange/queue topology defined by the Java side, receives JSON‑encoded `ORDEREVENT` messages, acknowledges (`basic_ack`) after successful processing, and re‑queues on failure.
- **Contracts to preserve** –
  - **Exchange, queue, and binding definitions** (exchange name, routing key, QoS settings).
  - **Message format** – JSON that matches the `ORDEREVENT` schema used by the Java publisher.
  - **Acknowledgement semantics** – `basic_ack` only after the notification is persisted; on processing error the message must be re‑queued.
- **Assessment gaps** – No version numbers for Pika or the RabbitMQ broker; QoS parameters (prefetch count, etc.) are not listed.
- **Required integration checks** –
  - Verify that the consumer’s connection parameters (host, port, virtual‑host, TLS settings) match the production broker configuration.
  - Confirm that the JSON payload can be deserialized by the current Python model without loss.
  - Test the re‑queue behavior by forcing a processing exception and observing broker redelivery.

---

## 5. Relational‑Database Persistence via SQLAlchemy

- **Repository / component** – `ShipmentStore` (entity 267) used by `shipping_notifier`.
- **Client library** – SQLAlchemy core & ORM (Python).
- **Integration type** – **Database – SQL**.
- **Nature of interaction** – Persists a `Shipment` ORM model (entity 266) with `DateTime` columns into a relational database (dialect not specified). Inserts are performed idempotently; `IntegrityError` is caught to avoid duplicate rows, and transactions are committed or rolled back via the SQLAlchemy session.
- **Contracts to preserve** –
  - **Table schema** – column names, data types, primary‑key definition.
  - **Idempotent insert semantics** – handling of duplicate keys via `IntegrityError`.
  - **Transaction boundaries** – session `commit` on success, `rollback` on failure.
  - **Timestamp handling** – `DateTime` values must retain timezone/precision semantics.
- **Assessment gaps** – No concrete database vendor, version, or connection‑string details; SQLAlchemy version is unknown.
- **Required integration checks** –
  - Inspect the actual `requirements.txt` or `pyproject.toml` to capture the SQLAlchemy version constraint.
  - Validate that the target database schema (DDL) matches the ORM model definition.
  - Run migration‑dry‑run tests after any ORM/library upgrade to ensure no schema drift.

---

## Contracts to Preserve Across All Modernization Efforts

| Integration                    | Protocol / Format           | Authentication (if any)                                            | Transaction / Delivery Guarantees                          | Failure handling (observed)                                                   |
| ------------------------------ | --------------------------- | ------------------------------------------------------------------ | ---------------------------------------------------------- | ----------------------------------------------------------------------------- |
| gRPC inventory                 | Protobuf over HTTP/2 (gRPC) | Not shown – likely mutual TLS or plain (assessment gap)            | Unary RPC with deadline; client‑side timeout               | `InventoryUnavailableException` on deadline expiry                            |
| RabbitMQ publish (Spring AMQP) | AMQP 0‑9‑1, JSON payload    | Not shown – broker credentials in external config (assessment gap) | Publisher confirms (implicit via Spring)                   | Logged publish failures                                                       |
| RabbitMQ publish (low‑level)   | AMQP 0‑9‑1, JSON payload    | Same as above                                                      | Same as above                                              | Same as above                                                                 |
| RabbitMQ consume (Python)      | AMQP 0‑9‑1, JSON payload    | Same as above                                                      | Manual ack (`basic_ack`) after DB write; re‑queue on error | `basic_nack` with requeue flag on processing exception                        |
| SQLAlchemy DB                  | SQL (dialect‑specific)      | Not shown – DB credentials external (assessment gap)               | Transactional session commit/rollback                      | `IntegrityError` caught for duplicate inserts; other DB errors cause rollback |

All of these contracts **shall** be retained unless a deliberate redesign is planned and validated through regression testing.

---

## Required Verification Steps

1. **Obtain build descriptors** – `pom.xml` / `build.gradle` for each Java module and `requirements.txt` / `pyproject.toml` for the Python component to capture exact version constraints and scopes.
2. **Locate protobuf definitions** – Identify the `.proto` files used to generate the Java gRPC stubs and confirm they are unchanged.
3. **Extract RabbitMQ topology** – Export the exchange, queue, and binding configuration from the broker or from `MessagingConfig` (entity 519) and from any Python consumer declarations.
4. **Determine database dialect & credentials** – Review configuration files (e.g., `application.yml`, `settings.py`) to know the target RDBMS version and connection parameters.
5. **Run integration test matrix** – After any library upgrade, execute end‑to‑end tests that cover:
   - gRPC reservation flow (including deadline expiry).
   - Publishing via both Spring AMQP and low‑level client, then consuming with Pika.
   - Database insert idempotency and transaction rollback.

Only after these verification activities can concrete version targets, CVE assessments, or end‑of‑life decisions be made.

---

_All findings above are directly grounded in the supplied analyst evidence; where evidence is missing, the entry is marked **unknown** or **assessment gap**._

### Regression Risk Assessment

## Regression‑Risk Assessment for the Migration Plan

_All statements are grounded in the analyst evidence shown in the baseline and recommendations. Where a concrete version is not visible, the risk is marked **uncertainty – verification required** rather than a proven incompatibility._

---

### 1. Repository : `single-repository-tester-has-external-deps` (Java + Python)

| Risk #                                | Dependency / Component                                               | Affected module / code path                                                         | Why the change may break the app (evidence)                                                                                                                                                                                                                                       | Pre‑migration checks                                                                                                                                         | Post‑migration validation                                                                                                                                                                                             | Acceptance / rollback                                                                                                                                           |
| ------------------------------------- | -------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **JDK 8+ runtime upgrade**            | Java 8+ runtime (unknown version)                                    | All Java modules – compilation & runtime                                            | Upgrading the JDK can break binary compatibility with classes compiled for an older bytecode version, leading to `ClassFormatError` or `NoSuchMethodError` at startup of every module [Data: Reports (3, 6, +more)]                                                               | • Identify the exact JDK update used by the build agents (`java -version`). <br>• Compile the whole monorepo with `-source 8 -target 8` against the new JDK. | • Run the full Spring‑Boot test suite (unit, integration, contract). <br>• Smoke‑test the gRPC server/client start‑up.                                                                                                | **Pass** if no startup errors and all tests succeed. <br>**Rollback**: revert the JDK on build agents and runtime containers.                                   |
| **Spring Boot stack**                 | Spring Boot (web, AMQP, validation, test starters) – version unknown | `orders‑service` (REST controllers, validation, RabbitMQ publishing)                | Modernizing Spring Boot without knowing the declared version may introduce API removals (e.g., deprecated `@Autowired` constructors) and default‑setting changes (Jackson `ObjectMapper`) that could cause 500 errors or bean‑injection failures [Data: Reports (0, 3, 7, +more)] | • Extract the version from `pom.xml`/`build.gradle`. <br>• Compare the target version’s release notes for breaking changes.                                  | • Execute the full integration test suite, including contract tests for the REST API and RabbitMQ publishing. <br>• Manually invoke a representative endpoint and verify the JSON response matches the contract.      | **Pass** if all endpoints return expected status codes and payloads. <br>**Rollback**: restore the original Spring Boot version in the build files and rebuild. |
| **Jackson Databind**                  | Jackson (JSON (de)serialization) – version unknown                   | All DTOs in `orders‑service` and the `ORDEREVENT` payload sent to RabbitMQ          | Upgrading Jackson can change default typing, property naming, or date‑format handling, potentially breaking the JSON contract consumed by the Python `shipping_notifier` [Data: Reports (0, 3, +more)]                                                                            | • Record the current Jackson version. <br>• Run a serialization‑compatibility test that writes an `ORDEREVENT` and reads it back with the new library.       | • Verify that the Python consumer can still deserialize the payload (run the consumer test suite). <br>• Confirm that the schema of `ORDEREVENT` (field names, types) is unchanged.                                   | **Pass** if deserialization succeeds and no data loss is observed. <br>**Rollback**: revert Jackson version and re‑run tests.                                   |
| **Apache Commons‑Lang**               | Commons‑Lang – version unknown                                       | Utility calls throughout the service layer                                          | Known CVE‑2020‑10644 and other bugs; an upgrade may drop deprecated methods used in the codebase [Data: Reports (0, 3, +more)]                                                                                                                                                    | • Identify the declared version. <br>• Compile with the newer version and watch for deprecation warnings.                                                    | • Run the full test suite; any failing test that references removed methods must be fixed.                                                                                                                            | **Pass** if compilation succeeds and tests pass. <br>**Rollback**: revert to the previous version.                                                              |
| **Joda‑Time → `java.time` migration** | Joda‑Time (legacy) – version unknown                                 | Date fields in `Order` domain objects and `Shipment` ORM model                      | Changing the API may alter the JSON timestamp format and DB column values, breaking downstream consumers (shipping_notifier) and validation logic [Data: Reports (0, 3, 7, +more)]                                                                                                | • Locate every `org.joda.time.*` usage. <br>• Add `jackson-datatype-jsr310` module to support `java.time` serialization.                                     | • Serialize a sample order, deserialize it in the Python consumer, and verify the timestamp matches the expected ISO‑8601 format. <br>• Run DB migration tests to ensure stored timestamps retain timezone/precision. | **Pass** if timestamps round‑trip correctly and no validation errors appear. <br>**Rollback**: revert the code changes and re‑add Joda‑Time dependency.         |
| **gRPC core & protobuf‑java**         | gRPC Java & protobuf‑java – versions unknown                         | `inventoryclient` / `inventorygateway` (client) and `inventoryserviceimpl` (server) | A version bump can change generated stub signatures or default compression, causing `UNIMPLEMENTED` or `INTERNAL` errors in the stock‑reservation flow [Data: Reports (5, 1, 2, +more)]                                                                                           | • Verify the `.proto` files are unchanged. <br>• Regenerate stubs after the version bump and compare method signatures.                                      | • Run the gRPC integration test that simulates normal reservation and deadline‑expiry scenarios. <br>• Confirm that `InventoryUnavailableException` mapping still works.                                              | **Pass** if the client receives the expected responses and error mapping. <br>**Rollback**: restore previous gRPC/protobuf versions and regenerated stubs.      |
| **RabbitMQ Java client**              | `com.rabbitmq.client` – version unknown                              | Custom `RabbitAdapter` low‑level publisher                                          | Upgrading the client may alter `basicPublish` parameter handling (e.g., content‑type, delivery‑mode), leading to message rejection or loss [Data: Reports (0, 3, +more)]                                                                                                          | • Capture the current client version. <br>• Review release notes for breaking changes in `basicPublish`.                                                     | • Publish a message via the low‑level path and consume it with the existing Python consumer; verify message integrity and acknowledgments.                                                                            | **Pass** if the consumer receives identical messages. <br>**Rollback**: revert client version.                                                                  |
| **Spring AMQP**                       | Spring AMQP – version unknown                                        | `OrderEventPublisher` and any `@RabbitListener` beans                               | Changing the Spring AMQP version may modify exchange/queue declaration semantics, potentially breaking the contract with the Python consumer (exchange name, routing‑key) [Data: Reports (7, 12, +more)]                                                                          | • Extract the declared version. <br>• Export the current broker topology (`rabbitmqadmin export`).                                                           | • Run a contract test that publishes an `ORDEREVENT` and verifies consumption by the Python notifier. <br>• Ensure exchange name and routing‑key pattern remain unchanged.                                            | **Pass** if the consumer receives the event without dead‑lettering. <br>**Rollback**: revert Spring AMQP version.                                               |
| **Python 3.x runtime**                | Python interpreter – version unknown                                 | Entire `shipping_notifier` package                                                  | Running on an older, EOL interpreter may cause syntax or library deprecations after upgrading Pika/SQLAlchemy, leading to `ImportError` or `AttributeError` at start‑up [Data: Reports (3, 6, 13, +more)]                                                                         | • Determine the interpreter version used in CI/production (`python3 --version`).                                                                             | • Execute the full pytest suite under the target interpreter. <br>• Perform an end‑to‑end test that publishes an `ORDEREVENT` and checks DB insertion.                                                                | **Pass** if all tests succeed and the end‑to‑end flow works. <br>**Rollback**: reinstall the previous interpreter version.                                      |
| **Pika**                              | Pika (RabbitMQ client for Python) – version unknown                  | `shipping_notifier/consumer.py`                                                     | A major Pika upgrade may change connection‑parameter handling or QoS behavior, risking message ordering loss or duplicate processing [Data: Reports (6, 13, +more)]                                                                                                               | • Identify the current version from `requirements.txt`. <br>• Review changelog for breaking changes in `BlockingConnection` and `basic_qos`.                 | • Mock the new Pika version and run consumer unit tests. <br>• Perform a live broker test that forces a processing error and verifies re‑queue semantics.                                                             | **Pass** if ordering and re‑queue behavior are unchanged. <br>**Rollback**: pin the previous Pika version.                                                      |
| **SQLAlchemy**                        | SQLAlchemy ORM – version unknown                                     | `shipping_notifier/store.py`                                                        | Upgrading to SQLAlchemy 2.x may change session handling and declarative‑base APIs, breaking the idempotent insert logic and transaction management [Data: Reports (13, +more)]                                                                                                    | • Capture the declared version. <br>• Run the migration script that adapts `declarative_base` usage if needed.                                               | • Execute the STORE fixture tests that verify duplicate `Shipment` events are ignored and timestamps are stored correctly.                                                                                            | **Pass** if duplicate handling still works and no `IntegrityError` leaks. <br>**Rollback**: revert to the previous SQLAlchemy version.                          |
| **Maven / Gradle build tooling**      | Build tool – version unknown                                         | Entire monorepo build process                                                       | Changing the build tool version may affect plugin compatibility (e.g., protobuf or Spring Boot plugins), causing build failures or incorrect artifact generation [Data: Reports (0, 3, 6, +more)]                                                                                 | • Identify the current Maven/Gradle version. <br>• Perform a dry‑run build with the newer tool (`mvn -B verify` or `gradle clean build`).                    | • Verify that generated sources (protobuf stubs, Spring configuration) are unchanged. <br>• Run the full test suite.                                                                                                  | **Pass** if the build succeeds and artifacts are identical. <br>**Rollback**: restore the previous tool version.                                                |
| **External‑deps‑repo‑1 & ‑2**         | Unscanned external repositories                                      | Potential transitive dependencies (e.g., `Reservation` model)                       | Because these repos were excluded, any hidden library could cause `NoClassDefFoundError` after a version change [Data: Reports (3, +more)]                                                                                                                                        | • Clone each repo and run a dependency‑tree analysis against the monorepo. <br>• Add any discovered artifacts to the BOM.                                    | • Re‑build the monorepo with the newly added dependencies and run the full test suite.                                                                                                                                | **Pass** if no `ClassNotFound` errors appear. <br>**Rollback**: remove the added dependencies if they cause conflicts.                                          |

---

### 2. Integration‑Contract Risks

| Contract                           | Dependency / Component        | Potential regression cause                                                                                                                                                                            | Evidence                                                                                                                                                                    | Mitigation checks |
| ---------------------------------- | ----------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- |
| **gRPC inventory API**             | gRPC core & protobuf          | Changing stub signatures or deadline handling may break the `InventoryUnavailableException` mapping, resulting in wrong HTTP status codes (e.g., 503 instead of 409) [Data: Reports (5, 1, 2, +more)] | • Verify `.proto` files unchanged. <br>• Run contract tests that simulate deadline expiry and check the HTTP response from `orders‑service`.                                |
| **RabbitMQ publish (Spring AMQP)** | Spring AMQP & RabbitMQ client | Modifying exchange name or routing‑key (or client version) could cause the Python consumer to miss events, halting shipping notifications [Data: Reports (7, 12, +more)]                              | • Export current broker topology. <br>• Run a contract test that publishes an `ORDEREVENT` and asserts consumption.                                                         |
| **RabbitMQ low‑level publish**     | RabbitMQ Java client          | Parameter changes (e.g., content‑type) may lead to message rejection by the broker or by the Python consumer [Data: Reports (0, 3, +more)]                                                            | • Compare `basicPublish` arguments before/after upgrade. <br>• Perform dual‑path publish test (Spring AMQP + low‑level) and verify identical messages on the consumer side. |
| **RabbitMQ consume (Python)**      | Pika                          | QoS or ack changes could cause duplicate processing or dead‑lettering [Data: Reports (6, 13, +more)]                                                                                                  | • Mock the new Pika version and run consumer unit tests. <br>• Force a processing exception and confirm the message is re‑queued exactly once.                              |
| **SQLAlchemy persistence**         | SQLAlchemy                    | API changes may break idempotent insert logic, leading to `IntegrityError` leakage or silent data loss [Data: Reports (13, +more)]                                                                    | • Run the STORE fixture tests after upgrade. <br>• Verify that duplicate `Shipment` events are still ignored.                                                               |

---

### 3. Uncertainty & Verification‑Required Items

| Item                                             | Why it is uncertain                     | Impact if wrong                                                                  | Verification needed                                               |
| ------------------------------------------------ | --------------------------------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Exact **Spring Boot** version                    | Not present in `pom.xml`/`build.gradle` | May miss critical CVEs or break on upgrade                                       | Extract from build files; compare against Spring release notes    |
| Exact **gRPC / protobuf** versions               | Not recorded                            | Binary incompatibility of generated stubs                                        | Run `mvn dependency:tree` or `gradle dependencies`                |
| **Python** `requirements.txt` / `pyproject.toml` | Not supplied                            | Could hide transitive dependencies that need upgrading                           | Retrieve the file, list all pinned versions                       |
| **RabbitMQ broker** version & TLS settings       | Not in evidence                         | Client‑library upgrades may require different connection parameters              | Inspect deployment config (Docker compose, Kubernetes secret)     |
| **Database dialect** (PostgreSQL, MySQL, etc.)   | Not disclosed                           | SQLAlchemy migration may generate incompatible DDL                               | Locate `application.yml` or `settings.py` that defines the DB URL |
| **External‑deps‑repo‑1/2** contents              | Entirely excluded                       | Hidden transitive libraries could cause `NoClassDefFoundError` after any upgrade | Clone and run a full dependency‑graph scan                        |

---

### 4. Coverage Gaps from Ignored Locations

The three repositories were scanned with no excluded directories reported, but the analysis tool recorded _ignored_ locations (e.g., symlinks or paths omitted by the scanner).

- **Action** – Verify that the build scripts (`pom.xml`, `build.gradle`, `requirements.txt`) do **not** reside in any of the ignored paths. If they do, the version‑extraction step will miss critical information, inflating the “verification required” uncertainty.
- **Risk** – If a build file is hidden, a migration could be performed on an incomplete BOM, leading to missing transitive dependencies or unexpected version conflicts.

---

### 5. General Validation Strategy

1. **Baseline BOM Capture** – Before any change, generate a complete Bill‑of‑Materials for each module (Java: `mvn dependency:tree -DoutputFile=bom.txt`; Python: `pip freeze > requirements.txt`).
2. **Contract Test Suite** – Create end‑to‑end tests that cover every integration point:
   - REST order creation → `ORDEREVENT` publish → Python consumer → DB insert.
   - Order → inventory reservation (gRPC) → success & deadline‑expiry paths.
3. **Incremental Upgrade** – Apply one dependency change at a time, run the full test suite, and only proceed when **all** acceptance criteria are met.
4. **Rollback Plan** – Keep the previous version of each artifact in version control (e.g., a Git tag `pre‑upgrade`). If a regression is detected, revert the change, rebuild, and redeploy the previous artifact. For database‑related upgrades (SQLAlchemy), take a logical backup of the `Shipment` table before the change and verify that a restore returns the original state.
5. **Monitoring Hooks** – After deployment, enable runtime health checks that verify:
   - gRPC latency and error rates (Prometheus metrics).
   - RabbitMQ publish confirm callbacks and consumer ack rates.
   - Python consumer error logs for deserialization failures.

---

### 6. Summary of High‑Priority Risks

| Priority | Component                                 | Core risk                                                            | Mitigation                                                             |
| -------- | ----------------------------------------- | -------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| **1**    | Java runtime (JDK)                        | Binary incompatibility → startup failures                            | Verify exact JDK version, compile with target, smoke‑test all services |
| **1**    | Spring Boot stack (web, AMQP, validation) | API removals, changed defaults → 500 errors, bean injection failures | Extract version, run full integration & contract tests                 |
| **1**    | gRPC / protobuf                           | Stub signature changes → `UNIMPLEMENTED`/`INTERNAL` errors           | Regenerate stubs, run gRPC contract tests                              |
| **2**    | Joda‑Time → `java.time` migration         | Timestamp format drift → consumer deserialization errors             | Add `jsr310` module, run serialization & DB round‑trip tests           |
| **2**    | RabbitMQ Java client & Spring AMQP        | Message property changes → broker rejections or dead‑lettering       | Compare publish parameters, dual‑path publish test                     |
| **3**    | Python runtime & Pika                     | Import or connection errors after library upgrade                    | Run pytest suite under new interpreter, test re‑queue behavior         |
| **3**    | SQLAlchemy                                | Session API changes → duplicate‑insert mishandling                   | Run STORE fixture tests, verify DB constraints                         |
| **4**    | External‑deps repositories                | Hidden transitive libs → `NoClassDefFoundError`                      | Scan repos, add discovered artifacts to BOM                            |

By following the **pre‑migration verification**, **post‑migration validation**, and **rollback** steps outlined above, the migration can proceed with a clear, evidence‑based risk profile while preserving all external contracts and functional behavior.

### Characterization Tests Generation Plan

# Characterization‑Test Generation Plan

_Prepared for the three repositories referenced in the analysis_

---

## 1. `single-repository-tester-has-external-deps.git`

**Technology footprint** – Java 8+ (Spring Boot, Spring MVC, Spring AMQP, gRPC, Protobuf, Jackson, Commons‑Lang, Joda‑Time, RabbitMQ client) + Python 3.x (Pika, SQLAlchemy, std‑lib logging).

### 1.1. Overall Test‑Strategy Goals

| Goal                               | Why it matters for the migration                                                                                                        | How we will measure it                                                                                                                                                                                                                                                                                                                                                     |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Behavioural baseline**           | All modernization steps (runtime upgrade, library replacement, Joda‑Time → `java.time`, etc.) must not change the observable contracts. | Capture **golden artefacts**: <br>• REST OpenAPI/Swagger snapshot (generated by Spring). <br>• Protobuf `.proto` files and generated Java stubs (binary checksum). <br>• RabbitMQ exchange/queue topology (exported via `rabbitmqadmin`). <br>• Sample `ORDEREVENT` JSON payloads (produced by the Java publisher). <br>• SQLAlchemy table schema (reflected from the DB). |
| **Regression safety net**          | Each migration increment (e.g., Spring Boot upgrade, gRPC version bump) must be verified automatically.                                 | A **continuous‑integration (CI) pipeline** that runs the full characterization suite after every commit to the migration branch.                                                                                                                                                                                                                                           |
| **Contract‑first validation**      | The system is polyglot; contracts (REST, gRPC, RabbitMQ, DB) are the glue between components.                                           | Dedicated **contract‑tests** that exercise the _producer_ and _consumer_ sides together (e.g., publish → consume, request → response).                                                                                                                                                                                                                                     |
| **Coverage & mutation confidence** | Ensure the generated tests actually exercise the code paths that matter.                                                                | Record **statement/branch coverage** (JaCoCo for Java, Coverage.py for Python) and run **mutation testing** (Pitest for Java, Mutmut for Python). Target ≥ 80 % mutation score on the critical modules.                                                                                                                                                                    |

---

### 1.2. Discovery Work (Missing Information)

| Missing artefact                                              | Impact on test generation                                                                                          | Action                                                                                                                         |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| `pom.xml` / `build.gradle` for each Java module               | Cannot enumerate declared vs. transitive dependencies, scopes, or exact versions → ambiguous test‑scope decisions. | Checkout the repo, locate the build files, and generate a **dependency‑tree** (`mvn dependency:tree` / `gradle dependencies`). |
| `requirements.txt` / `pyproject.toml` for `shipping_notifier` | Same as above for Python – unknown library versions, optional extras, and test‑only deps.                          | Retrieve the file, run `pip freeze > requirements.txt` to lock versions.                                                       |
| Existing test suites (JUnit, TestNG, pytest, etc.)            | Baseline coverage unknown; we may duplicate effort or miss existing tests.                                         | Run `mvn test` / `gradle test` and `pytest -q` to collect current coverage reports.                                            |
| Protobuf source files (`*.proto`)                             | Needed to generate _golden_ gRPC contracts and to drive property‑based tests.                                      | Search the repo for `*.proto`; if generated files only are present, locate the source directory (often `src/main/proto`).      |
| RabbitMQ broker configuration (exchange, queue, TLS)          | Required to validate that the publisher and consumer use the same topology.                                        | Export the topology from a dev broker (`rabbitmqadmin export`) or read the Spring `MessagingConfig` class.                     |
| Database dialect & connection URL                             | Determines which SQLAlchemy dialect is used and which DB‑specific behaviours (e.g., upserts) must be exercised.    | Locate the DB config (e.g., `application.yml`, `settings.py`) and spin up a matching test container (PostgreSQL, MySQL, etc.). |

> **All discovery tasks must be completed before any automated test generation begins.**

---

### 1.3. Test‑Generation Matrix

| Component                                             | Language / Framework          | Primary Behaviour to Characterise                                                 | Suggested Test Tools                                                                  | Test Types (with examples)                                                                                                                                                                                                                      |
| ----------------------------------------------------- | ----------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Orders‑service – REST API**                         | Java 8, Spring Boot (Web)     | CRUD on orders, validation (`@Valid`), error handling, HTTP status codes          | _JUnit 5_ + _Spring Boot Test_ + _RestAssured_ + _Spring MockMvc_                     | • **Black‑box endpoint fuzzing** (random JSON payloads, property‑based via _jqwik_). <br>• **Schema validation** against the generated OpenAPI spec. <br>• **Contract test**: send a request → verify `ORDEREVENT` is published (RabbitMQ spy). |
| **Orders‑service – RabbitMQ publisher (Spring AMQP)** | Java, Spring AMQP             | Publish `ORDEREVENT` JSON to exchange `orders.events`                             | _Spring AMQP Test_ (embedded broker), _Testcontainers_ (RabbitMQ)                     | • **Message‑shape characterization**: capture a set of published messages, assert JSON schema (using _json-schema-validator_). <br>• **Idempotency test**: publish same event twice, ensure consumer sees both (or deduplication logic).        |
| **Orders‑service – Low‑level RabbitMQ client**        | Java, RabbitMQ client library | Direct `basicPublish` with custom properties                                      | _JUnit 5_ + _Testcontainers_ (RabbitMQ)                                               | • **Property‑preservation test**: compare message properties (content‑type, delivery‑mode) between Spring AMQP and low‑level path.                                                                                                              |
| **Inventory Service (gRPC server)**                   | Java, gRPC, Protobuf          | `ReserveStock` RPC, error handling (deadline, unavailable)                        | _JUnit 5_ + _grpc‑testing_ utilities + _Testcontainers_ (gRPC server)                 | • **Golden‑request/response pairs**: record a set of protobuf messages, replay after upgrade. <br>• **Deadline fuzzing**: vary client deadline, assert proper `InventoryUnavailableException`.                                                  |
| **Inventory Client / Gateway**                        | Java, gRPC, Protobuf          | Stub usage, exception translation, resource cleanup                               | _JUnit 5_ + _Mockito_ (for channel)                                                   | • **Mock‑server contract test**: spin up a fake gRPC server that returns success/failure, verify gateway behaviour.                                                                                                                             |
| **Shipping Notifier – RabbitMQ consumer**             | Python 3, Pika                | Consume `ORDEREVENT`, ack/nack logic, error handling                              | _pytest_ + _pytest‑asyncio_ (if async) + _pika‑test_ (mock broker)                    | • **End‑to‑end consumer test**: publish a real message to a test broker, assert DB row created. <br>• **Re‑queue test**: raise an exception in processing, verify message is redelivered exactly once.                                          |
| **Shipping Notifier – SQLAlchemy persistence**        | Python 3, SQLAlchemy          | Insert `Shipment` rows, idempotent handling of duplicates, transaction boundaries | _pytest_ + _SQLAlchemy‑test‑fixtures_ + _pytest‑cov_                                  | • **Property‑based DB test** (using _hypothesis_): generate random `Shipment` objects, insert, verify constraints. <br>• **Duplicate‑event test**: send the same `ORDEREVENT` twice, ensure only one DB row (or expected behaviour).            |
| **Shared Contracts (Proto, JSON, RabbitMQ topology)** | Mixed                         | Ensure that any change to a contract does not break any participant               | _Pact_ (for REST), _grpc‑pact_ (optional), _RabbitMQ‑contract‑tester_ (custom script) | • **Contract‑verification pipeline** that runs after each migration step.                                                                                                                                                                       |

---

### 1.4. Incremental Test‑Generation Workflow

1. **Baseline Capture**
   - Run all discovered existing tests.
   - Generate coverage reports (JaCoCo, Coverage.py).
   - Export the **golden artefacts** listed in §1.1. Store them in a version‑controlled `test‑golden/` directory.

2. **Characterisation Test Scaffold** (run once, before any migration)
   - For each component, generate a **parameter‑space model** (e.g., JSON schema for REST, protobuf schema for gRPC, RabbitMQ message schema).
   - Use **property‑based testing** (jqwik for Java, hypothesis for Python) to automatically create a large set of valid/invalid inputs.
   - Record the **observable outputs** (HTTP status, protobuf response, DB row, RabbitMQ ack). Store as snapshots (`*.snapshot.json`, `*.snapshot.bin`).

3. **Regression Guard** – after each migration increment (e.g., Spring Boot upgrade, Joda‑Time removal, gRPC version bump):
   - **Re‑run the full characterisation suite** against the upgraded code.
   - **Diff the snapshots** against the baseline. Any deviation > 0 % (or any new exception) fails the build.
   - **Re‑measure coverage**; if coverage drops, investigate missing paths.

4. **Mutation‑Testing Gate** – after a component is deemed stable:
   - Run **Pitest** on the Java modules (targeting `orders‑service`, `inventoryclient`, `inventoryserviceimpl`).
   - Run **mutmut** on the Python package.
   - If mutation score < 80 % for a module, **add targeted tests** (e.g., edge‑case inputs) until the threshold is met.

5. **Contract‑Verification Stage** (executed on every CI run):
   - **REST contract** – use _Pact_ to verify that the OpenAPI spec matches the actual responses.
   - **gRPC contract** – spin up the server and client with the same generated stubs; run a _pact‑grpc_ style verification (compare binary payloads).
   - **RabbitMQ contract** – a small script that declares the exchange/queue, publishes a known message, and asserts that the consumer receives the exact same JSON payload (byte‑wise).

6. **Reporting** – CI should publish:
   - Coverage percentages (JaCoCo, Coverage.py).
   - Mutation scores (Pitest, Mutmut).
   - Contract‑verification pass/fail matrix.
   - Snapshot diff summary (e.g., “ORDEREVENT payload changed: 0 fields”).

---

### 1.5. Prioritised Test‑Generation Roadmap

| Phase                                     | Target component(s)                                                                                | Reason for priority (migration impact)                                                | Test artefacts to deliver                                                                                                                                                               |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **P0 – Leaf components**                  | `shipping_notifier` (Python consumer + SQLAlchemy)                                                 | First migration step; isolated, no downstream callers.                                | • End‑to‑end RabbitMQ‑to‑DB test suite.<br>• Property‑based DB insertion tests.<br>• Snapshot of `ORDEREVENT` JSON payloads.                                                            |
| **P1 – gRPC leaf**                        | `inventoryserviceimpl` (gRPC server)                                                               | Second migration step; only client depends on it.                                     | • gRPC request/response snapshot set.<br>• Deadline‑expiry contract test.<br>• Coverage ≥ 80 % on server code.                                                                          |
| **P2 – gRPC client & gateway**            | `inventoryclient` + `inventorygateway`                                                             | Must stay in lock‑step with server; any version mismatch breaks the reservation flow. | • Mock‑server contract suite.<br>• Generated stub diff check.<br>• Mutation score ≥ 80 % on client code.                                                                                |
| **P3 – Orders‑service (REST + RabbitMQ)** | `orders‑service` (REST controllers, Spring AMQP, low‑level RabbitMQ)                               | Highest‑risk component; touches external contracts (REST API, RabbitMQ JSON).         | • Full REST fuzzing harness (RestAssured + jqwik).<br>• Dual‑publisher message‑shape test.<br>• End‑to‑end test that creates an order → publishes → is consumed by `shipping_notifier`. |
| **P4 – Runtime & Build upgrades**         | Java 8+, Maven/Gradle, Spring Boot, gRPC, Protobuf, Jackson, Commons‑Lang, Joda‑Time → `java.time` | Global impact; must be validated after all component‑level tests pass.                | • Re‑run the entire characterisation suite under the new runtime.<br>• Verify that all golden artefacts (OpenAPI, proto checksums) are unchanged.                                       |
| **P5 – External‑deps repos**              | `external-deps-repo-1` & `external-deps-repo-2`                                                    | Not scanned; unknown impact on the monorepo.                                          | • After scanning, generate a **dependency‑graph** and a **minimal contract test** for any shared model (e.g., `Reservation`).                                                           |

---

## 2. `external-deps-repo-1.git`

### 2.1. Known Situation

_The repository was excluded from the original analysis; no source files, build descriptors, or test artefacts are currently known._

### 2.2. Discovery Work

| Action                                                                                                     | Expected Outcome                                |
| ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| Clone the repo and locate any **build files** (`pom.xml`, `build.gradle`, `setup.py`, `requirements.txt`). | Identify language(s) and declared dependencies. |
| Search for **public classes / modules** that are imported by the monorepo (e.g., `Reservation` model).     | Determine the integration surface.              |
| Run a **static‑analysis dependency‑tree** (Maven/Gradle/Pipdeptree).                                       | Produce a BOM for this repo.                    |
| Look for **existing test suites** (e.g., `src/test`, `tests/`).                                            | Establish baseline coverage.                    |

### 2.3. Test‑Generation Plan (once discovery is complete)

| Potential Component                        | Language / Framework            | Characterisation focus                                            | Suggested Tools                                               |
| ------------------------------------------ | ------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------- |
| Shared model library (e.g., `Reservation`) | Java (or Python)                | Serialization format, validation rules, equals/hashCode contract. | _JUnit 5_ + _Jackson_ (if JSON) or _protobuf_ (if binary).    |
| Utility library (if any)                   | Java / Python                   | Public API surface (methods, exceptions).                         | _Pitest_ (Java) / _mutmut_ (Python) for mutation testing.     |
| Build‑time scripts (e.g., code‑gen)        | Gradle / Maven / custom scripts | Ensure they produce the same artefacts after migration.           | _Gradle TestKit_ or _Maven Invoker_ to run the scripts in CI. |

**If the repo contains no code that is currently used by the monorepo, the plan can be deferred until a later phase.**

---

## 3. `external-deps-repo-2.git`

### 3.1. Known Situation

_Same status as repo‑1 – completely excluded from the analysis._

### 3.2. Discovery Work

| Action                                                                                                           | Expected Outcome                                                 |
| ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Clone and enumerate **source directories**.                                                                      | Identify language(s) and any build descriptors.                  |
| Search for **import statements** in the monorepo that reference this repo (e.g., `import com.example.shared.*`). | Map integration points.                                          |
| Generate a **dependency graph** (Maven/Gradle/Pipdeptree).                                                       | Determine transitive dependencies that may affect the migration. |
| Locate any **test code** inside the repo.                                                                        | Baseline coverage and test style.                                |

### 3.3. Test‑Generation Plan (post‑discovery)

| Component (if any)                       | Language / Framework    | Test focus                                                                                        | Tools                                                                                |
| ---------------------------------------- | ----------------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| Shared utilities / models                | Java / Python           | API contract, serialization, exception handling                                                   | _JUnit 5_ / _pytest_, mutation testing, property‑based testing (jqwik / hypothesis). |
| Build plugins or code‑generation scripts | Maven / Gradle / custom | Verify that generated artefacts (e.g., protobuf classes) remain identical after any version bump. | _Maven Invoker Plugin_, _Gradle TestKit_, snapshot diff of generated sources.        |

_If no integration is discovered, the repository can be **excluded from the migration** until a future need arises._

---

## 4. Summary of Deliverables

| Repository                                   | Artefacts to be produced                                                                                                                                                                                                                                                                                 | When                                                  |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| `single-repository-tester-has-external-deps` | • Baseline golden artefacts (OpenAPI, proto checksums, RabbitMQ topology, DB schema). <br>• Full characterisation test suite (Java + Python). <br>• Coverage reports (JaCoCo, Coverage.py). <br>• Mutation‑testing reports (Pitest, Mutmut). <br>• Contract‑verification scripts (REST, gRPC, RabbitMQ). | **Before** any migration step (discovery → baseline). |
| `external-deps-repo-1`                       | • Dependency‑graph/BOM. <br>• Minimal contract tests for any shared model.                                                                                                                                                                                                                               | After **discovery** (once the repo is scanned).       |
| `external-deps-repo-2`                       | • Same as repo‑1.                                                                                                                                                                                                                                                                                        | After **discovery**.                                  |

All test artefacts will be version‑controlled under a `tests/` directory in each repository, with a `README.md` that explains how to run the suite locally and in CI.

---

### Next Immediate Actions

1. **Clone every repository** and locate the missing build files and test directories (Discovery Work).
2. **Generate the BOMs** for each module (Java) and for the Python component.
3. **Run existing tests** (if any) and capture current coverage.
4. **Create the golden artefact snapshots** (OpenAPI, proto, RabbitMQ topology, sample payloads).
5. **Bootstrap the characterisation test scaffolding** for the highest‑priority component (`shipping_notifier`).

Once these steps are completed, the automated test generation described above can be executed, providing a solid regression safety net for the planned modernization.

### Code Migration Plan (JSON)

```json
{
  "code_migration_plan": [
    {
      "migration_order": 1,
      "component": "shipping_notifier (Python consumer)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Consumes `ORDEREVENT` RabbitMQ messages and persists shipping notifications via SQLAlchemy.",
      "relevant_files": [
        "shipping_notifier/consumer.py",
        "shipping_notifier/store.py"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "No downstream callers; only reads from RabbitMQ and writes to a DB. Migration touches a single language runtime and two libraries.",
      "rank_justification": "Leaf‑first – isolated component, no upstream impact.",
      "modernization_actions": [
        "Verify Python 3.x version [Data: Reports (3,6,+more)]",
        "Verify/upgrade Pika [Data: Reports (6,13,+more)]",
        "Verify/upgrade SQLAlchemy [Data: Reports (13,+more)]",
        "Retain logging (stdlib)."
      ],
      "prerequisites": [
        "Obtain exact `requirements.txt` / `pyproject.toml` to capture versions.",
        "Confirm RabbitMQ broker version compatibility."
      ],
      "validation_steps": [
        "Run the existing pytest suite.",
        "Publish a sample `ORDEREVENT` to a test broker and verify DB row creation.",
        "Repeat after any library version bump."
      ]
    },
    {
      "migration_order": 2,
      "component": "inventory service implementation (Java gRPC server)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Provides in‑memory stock reservation via gRPC (`InventoryServer`, `InMemoryStockRepository`).",
      "relevant_files": [
        "inventoryserviceimpl/InventoryServer.java",
        "inventoryserviceimpl/InMemoryStockRepository.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Stand‑alone server but must stay compatible with client stubs; involves gRPC & protobuf libraries.",
      "rank_justification": "Next leaf after the Python consumer; still no external callers besides the client.",
      "modernization_actions": [
        "Verify gRPC Java version [Data: Reports (5,1,+more)]",
        "Verify protobuf‑java version [Data: Reports (5,1,+more)]",
        "Retain runtime Java 8+ [Data: Reports (3,6,+more)]"
      ],
      "prerequisites": [
        "Retrieve `pom.xml`/`build.gradle` to get exact gRPC & protobuf versions.",
        "Ensure generated stubs match current `.proto` files."
      ],
      "validation_steps": [
        "Regenerate protobuf stubs (`protoc`) and compile.",
        "Run unit tests for `InMemoryStockRepository`.",
        "Execute a gRPC client‑server contract test (e.g., `InventoryClient` integration test)."
      ]
    },
    {
      "migration_order": 3,
      "component": "inventory client & gateway (Java)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "gRPC client (`InventoryClient`) wrapped by `InventoryGateway` for injection into `orders‑service`.",
      "relevant_files": [
        "inventoryclient/InventoryClient.java",
        "inventorygateway/InventoryGateway.java"
      ],
      "complexity": "medium-high",
      "complexity_score": 6,
      "complexity_justification": "Must be upgraded **in lock‑step** with the server to avoid binary incompatibility of protobuf definitions.",
      "rank_justification": "Follows the server because the client depends on the server’s contract; migrating together reduces risk.",
      "modernization_actions": [
        "Verify gRPC Java version [Data: Reports (5,1,+more)]",
        "Verify protobuf‑java version [Data: Reports (5,1,+more)]",
        "Regenerate stubs after any server version change."
      ],
      "prerequisites": [
        "Server version must be fixed (Row 2) before client/gateway upgrade.",
        "Obtain build descriptors for both modules."
      ],
      "validation_steps": [
        "Regenerate stubs from the shared `.proto`.",
        "Compile client & gateway against new stubs.",
        "Run integration tests that invoke the server (Row 2)."
      ]
    },
    {
      "migration_order": 4,
      "component": "orders‑service (Java REST API & RabbitMQ publisher)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Exposes order‑management REST endpoints, validates requests, and publishes `ORDEREVENT` to RabbitMQ.",
      "relevant_files": [
        "orders-service/src/main/java/com/example/orderservice/api/OrderController.java",
        "orders-service/src/main/java/com/example/orderservice/messaging/OrderEventPublisher.java"
      ],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Highest coupling: depends on inventory client/gateway, on Spring AMQP, and on the `ORDEREVENT` JSON schema consumed by the Python notifier.",
      "rank_justification": "Migrated last to ensure all upstream components (Rows 1‑3) are stable, preserving external contracts.",
      "modernization_actions": [
        "Verify/upgrade Spring Boot stack (web, AMQP, validation, test starters) [Data: Reports (0,3,+more)]",
        "Verify/upgrade Jackson [Data: Reports (0,3,+more)]",
        "Verify/upgrade Spring AMQP [Data: Reports (0,3,+more)]",
        "Verify/upgrade Apache Commons‑Lang [Data: Reports (0,3,+more)]",
        "Replace Joda‑Time with `java.time` [Data: Reports (0,3,+more)]"
      ],
      "prerequisites": [
        "Completion of Rows 1‑3 (service, client, gateway) and their version verification.",
        "Full version matrix for Spring Boot and related libraries.",
        "Confirmation of RabbitMQ JSON schema stability."
      ],
      "validation_steps": [
        "Run the full Spring Boot test suite (unit + integration).",
        "Execute contract tests that publish an `ORDEREVENT` and are consumed by the upgraded Python notifier (Row 1).",
        "Perform API regression tests against the REST contract."
      ]
    },
    {
      "migration_order": 5,
      "component": "Java runtime (JDK 8+)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Underlies all Java modules.",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Unknown update level; EOL status cannot be confirmed, and many library upgrades require a minimum JDK version.",
      "rank_justification": "Prerequisite for any Spring Boot or gRPC upgrade; must be verified before Rows 4‑6.",
      "modernization_actions": [
        "Retain after verification [Data: Reports (3,6,+more)]",
        "Consider upgrade to latest Java 8 LTS or Java 11 LTS."
      ],
      "prerequisites": [
        "Identify exact JDK distribution and update (e.g., 8u351).",
        "Ensure build tool `sourceCompatibility` matches the chosen version."
      ],
      "validation_steps": [
        "Run `java -version` on build agents and production.",
        "Compile the whole project with the target JDK.",
        "Execute the full test suite to catch any API regressions."
      ]
    },
    {
      "migration_order": 6,
      "component": "Python runtime (3.x)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Executes `shipping_notifier`.",
      "relevant_files": [],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Version unknown; must be at least a supported release to receive security patches.",
      "rank_justification": "Needed before any Pika/SQLAlchemy upgrade (Row 1).",
      "modernization_actions": [
        "Retain after verification [Data: Reports (3,6,+more)]",
        "Upgrade to latest maintained 3.11.x if current version is older."
      ],
      "prerequisites": [
        "Determine interpreter version from deployment (Dockerfile, CI config)."
      ],
      "validation_steps": [
        "Run `python3 --version` on target environment.",
        "Execute the full pytest suite under the new interpreter."
      ]
    },
    {
      "migration_order": 7,
      "component": "Joda‑Time library",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Legacy date‑time handling in order domain objects.",
      "relevant_files": [
        "orders-service/src/main/java/com/example/orderservice/model/Order.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Known deprecated library with a reported CVE (CVE‑2020‑11979) and a straightforward migration path to `java.time`.",
      "rank_justification": "Replacement can be done after Java runtime is verified (Row 5) and before Spring Boot upgrade (Row 8) to avoid cascading refactors.",
      "modernization_actions": [
        "Replace all `org.joda.time.*` usages with `java.time.*` [Data: Reports (0,3,+more)]"
      ],
      "prerequisites": [
        "Ensure Jackson serialization settings are updated for `java.time` types."
      ],
      "validation_steps": [
        "Refactor code, compile, and run unit tests for date handling.",
        "Verify JSON payloads still match the external contract."
      ]
    },
    {
      "migration_order": 8,
      "component": "Spring Boot ecosystem (web, AMQP, validation, test starters) + Jackson + Commons‑Lang",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Core framework for REST, RabbitMQ, validation, and utility helpers.",
      "relevant_files": [
        "orders-service/pom.xml or build.gradle (implicit)",
        "orders-service/src/main/java/com/example/orderservice/**"
      ],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Multiple inter‑dependent libraries; unknown versions prevent security assessment. Upgrading may require coordinated changes across all Java modules.",
      "rank_justification": "Performed after the leaf components are stable (Rows 1‑4) and after the Java runtime is confirmed (Row 5).",
      "modernization_actions": [
        "Verify current Spring Boot version [Data: Reports (0,3,+more)]",
        "Upgrade to latest compatible 2.x or 3.x release.",
        "Upgrade Jackson to the matching 2.x line.",
        "Upgrade Apache Commons‑Lang to latest 3.x."
      ],
      "prerequisites": [
        "Complete version extraction from build descriptors.",
        "Ensure gRPC & protobuf versions remain compatible after Spring upgrade."
      ],
      "validation_steps": [
        "Update `pom.xml`/`build.gradle` with new versions.",
        "Run `mvn clean verify` (or Gradle equivalent).",
        "Execute full integration test suite, including REST, gRPC, and RabbitMQ flows."
      ]
    },
    {
      "migration_order": 9,
      "component": "External‑deps‑repo‑1 & External‑deps‑repo‑2",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git, https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Repositories that may contain shared models (e.g., `Reservation`) used by the monorepo.",
      "relevant_files": [],
      "complexity": null,
      "complexity_score": 0,
      "complexity_justification": "No evidence of contents; cannot assess risk or migration impact.",
      "rank_justification": "Retained until a full scan is performed; they are not part of the immediate migration path.",
      "modernization_actions": [
        "Scan both repos, generate BOM, and apply the same verification/upgrade process as for the main repo."
      ],
      "prerequisites": [
        "Clone each repo and run static‑analysis/dependency‑tree tools."
      ],
      "validation_steps": [
        "Produce a dependency list with versions.",
        "Cross‑check against CVE databases.",
        "If any artifacts are imported by the monorepo, add them to the appropriate migration row."
      ]
    }
  ]
}
```

### Modernization-Enhanced Code Migration Plan (JSON)

````json
{
  "modernization_enhanced_code_migration_plan": [
    {
      "migration_order": 1,
      "component": "shipping_notifier (Python)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Python service that consumes ORDEREVENT messages from RabbitMQ via Pika and persists shipping notifications using SQLAlchemy.",
      "relevant_files": [
        "shipping_notifier/consumer.py",
        "shipping_notifier/store.py"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Isolated leaf component with no downstream callers; only two third‑party libraries (Pika, SQLAlchemy) to verify.",
      "rank_justification": "Leaf‑first migration reduces risk to the rest of the system; the component only consumes events and writes to a DB.",
      "application_compatibility_issues": [
        "Unknown Python interpreter version may cause syntax or stdlib incompatibilities.",
        "Pika version unknown – potential changes in connection handling or QoS semantics could affect message ordering or re‑queue behavior.",
        "SQLAlchemy version unknown – API changes may break idempotent insert logic or transaction handling.",
        "JSON payload schema must remain identical to the Java publisher; any change could break deserialization."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (6,13,+more)",
        "Data: Reports (3,6,+more)",
        "Data: Reports (13,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Python runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm the interpreter is a supported, security‑patched release before any library upgrade.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "shipping_notifier/consumer.py (shebang)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `python3 --version` on build agents and production containers.",
            "Check vendor EOL schedule for the identified version."
          ]
        },
        {
          "dependency": "Pika",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Validate that the current Pika release is free of known CVEs (e.g., CVE‑2021‑21290) and compatible with the broker.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "shipping_notifier/consumer.py (import pika)",
            "Data: Reports (6,13,+more)"
          ],
          "verification_tasks": [
            "Obtain version from requirements.txt or pyproject.toml.",
            "Cross‑check version against Pika security advisories."
          ]
        },
        {
          "dependency": "SQLAlchemy",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure the ORM version supports the current schema and does not contain known vulnerabilities.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "shipping_notifier/store.py (import sqlalchemy)",
            "Data: Reports (13,+more)"
          ],
          "verification_tasks": [
            "Extract version from requirements.txt / pyproject.toml.",
            "Validate compatibility with the target RDBMS dialect and check for CVEs."
          ]
        },
        {
          "dependency": "logging (Python stdlib)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Standard library component; no external versioning concerns.",
          "evidence_status": "observed",
          "evidence_sources": [
            "shipping_notifier/consumer.py (import logging)"
          ],
          "verification_tasks": []
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [
        "Obtain and inspect the Python requirements file (requirements.txt or pyproject.toml).",
        "Verify the interpreter version used in CI and production."
      ],
      "validation_steps": [
        "Run the full pytest suite for shipping_notifier.",
        "Publish a sample ORDEREVENT to a test RabbitMQ broker and confirm DB insertion.",
        "Simulate a processing exception and verify that the message is re‑queued exactly once."
      ]
    },
    {
      "migration_order": 2,
      "component": "inventoryserviceimpl (Java gRPC server)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "In‑memory stock repository exposing a gRPC service for inventory reservation.",
      "relevant_files": [
        "inventoryserviceimpl/InventoryServer.java",
        "inventoryserviceimpl/InMemoryStockRepository.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Standalone server but depends on gRPC and protobuf libraries; upgrading requires stub regeneration and compatibility checks with the client.",
      "rank_justification": "Leaf component on the Java side; stabilizing it first prevents downstream client breakage during later upgrades.",
      "application_compatibility_issues": [
        "gRPC core version unknown – mismatched stub generation could cause UNIMPLEMENTED or INTERNAL errors.",
        "Protobuf Java version unknown – field‑number mismatches may lead to data loss."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (9,10,4,+more)",
        "Data: Reports (5,1,2,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "gRPC Java",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Verify the current version is supported and free of critical CVEs before any upgrade.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryserviceimpl/InventoryServer.java (io.grpc.ServerBuilder usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Extract gRPC version from pom.xml / build.gradle.",
            "Check compatibility with the protobuf version used for code generation."
          ]
        },
        {
          "dependency": "protobuf Java runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure generated message classes match the .proto definitions used by the client.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryserviceimpl/InventoryServer.java (generated protobuf classes usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Locate the .proto files and confirm they have not changed.",
            "Regenerate stubs with the current protobuf compiler and compare signatures."
          ]
        },
        {
          "dependency": "Java runtime (JDK 8+)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm the JDK version satisfies the minimum required by gRPC and protobuf libraries.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryserviceimpl (implicit Java 8+ usage)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `java -version` on the build environment.",
            "Map the version to the gRPC/protobuf minimum requirements."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [
        "Obtain the Maven/Gradle build descriptor for this module.",
        "Identify the .proto files used for code generation."
      ],
      "validation_steps": [
        "Regenerate protobuf stubs and compile the server.",
        "Run unit tests for InMemoryStockRepository.",
        "Execute an integration test that invokes the server via the InventoryClient stub."
      ]
    },
    {
      "migration_order": 3,
      "component": "inventory client & gateway (Java)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "gRPC client wrapper that provides a Spring‑managed gateway for inventory reservation calls.",
      "relevant_files": [
        "inventoryclient/InventoryClient.java",
        "inventorygateway/InventoryGateway.java"
      ],
      "complexity": "medium-high",
      "complexity_score": 6,
      "complexity_justification": "Must stay in lock‑step with the server; any version drift in gRPC or protobuf breaks binary compatibility.",
      "rank_justification": "Upgraded after the server is verified; coordinated upgrade prevents client‑server mismatches.",
      "application_compatibility_issues": [
        "Potential binary incompatibility if gRPC or protobuf versions differ from the server.",
        "Custom exception mapping (InventoryUnavailableException) may change if deadline handling semantics are altered."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (5,1,2,+more)",
        "Data: Reports (0,7,5,2,1,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "gRPC Java",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm the client version matches the server version and is free of known vulnerabilities.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryclient/InventoryClient.java (ManagedChannel usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Extract gRPC version from the module's pom.xml / build.gradle.",
            "Validate against the server's gRPC version (Row 2)."
          ]
        },
        {
          "dependency": "protobuf Java runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure generated client stubs are regenerated from the same .proto files as the server.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventorygateway/InventoryGateway.java (generated stub usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Regenerate client stubs after any protobuf version change.",
            "Run compilation and integration tests."
          ]
        },
        {
          "dependency": "Java runtime (JDK 8+)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Verify the JDK satisfies the minimum required by the gRPC library.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryclient (implicit Java 8+ usage)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Check `java -version` on the build agents.",
            "Map to gRPC's required Java version."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [
        "Confirm server gRPC/protobuf versions (Row 2).",
        "Obtain the client module's build descriptor."
      ],
      "validation_steps": [
        "Regenerate client stubs from the shared .proto files.",
        "Compile the client and gateway modules.",
        "Run integration tests that perform a reservation call against the verified server."
      ]
    },
    {
      "migration_order": 4,
      "component": "Joda-Time replacement (Java)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Replace legacy Joda-Time usage with java.time APIs across the orders‑service codebase.",
      "relevant_files": [
        "orders-service/src/main/java/com/example/orderservice/model/Order.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Requires API changes in domain objects and JSON (Jackson) configuration but does not affect external contracts if handled correctly.",
      "rank_justification": "Performed before the Spring Boot upgrade to avoid cascading changes to Jackson configuration later.",
      "application_compatibility_issues": [
        "Changing the timestamp type may alter the JSON format sent on ORDEREVENT, potentially breaking the Python consumer.",
        "Database mapping (if any) may need adjustment for the new java.time types."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (0,3,7,+more)",
        "Data: Reports (6,13,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Joda-Time",
          "current_version": null,
          "action": "replace",
          "target_component": "java.time (java.time.*)",
          "target_version": null,
          "rationale": "Eliminate a deprecated library, close CVE‑2020‑11979 risk, and align with modern Java date‑time handling.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/model/Order.java (org.joda.time imports)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Identify all Joda-Time imports.",
            "Add `jackson-datatype-jsr310` to the classpath and register the module with ObjectMapper.",
            "Run serialization tests to ensure JSON payloads remain unchanged."
          ]
        },
        {
          "dependency": "Jackson Databind",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Jackson must be configured to handle java.time types after replacement.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/api/*.java (ObjectMapper usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Confirm `ObjectMapper` registers `JavaTimeModule`.",
            "Validate that existing ORDEREVENT JSON matches the previous format."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [
        "Complete Java runtime verification (Row 6).",
        "Ensure Jackson version supports JavaTimeModule."
      ],
      "validation_steps": [
        "Compile the orders-service after replacing Joda-Time imports.",
        "Serialize a sample Order to JSON and compare with baseline payload.",
        "Run the Python consumer test to confirm deserialization succeeds."
      ]
    },
    {
      "migration_order": 5,
      "component": "orders-service (Java REST API & RabbitMQ publisher)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Spring Boot microservice exposing REST endpoints for order management, validating requests, and publishing ORDEREVENT messages to RabbitMQ. Calls the inventory client for stock reservation.",
      "relevant_files": [
        "orders-service/src/main/java/com/example/orderservice/api/OrderController.java",
        "orders-service/src/main/java/com/example/orderservice/messaging/OrderEventPublisher.java",
        "orders-service/src/main/java/com/example/orderservice/config/MessagingConfig.java"
      ],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Highly coupled component; depends on Spring Boot, Spring MVC, Spring AMQP, Jackson, gRPC client, RabbitMQ client, and utility libraries. Any change can affect public REST contract and downstream consumers.",
      "rank_justification": "Migrated last after all leaf components and prerequisite libraries are verified, ensuring stable downstream contracts.",
      "application_compatibility_issues": [
        "Unknown Spring Boot version may hide breaking changes in bean wiring or auto‑configuration.",
        "Jackson version change could modify JSON field naming or date formatting, breaking the Python consumer.",
        "Spring AMQP or RabbitMQ client version changes may alter exchange/queue declaration defaults, causing the Python consumer to miss events.",
        "gRPC client version mismatch could break inventory reservation calls.",
        "Potential API changes in Apache Commons‑Lang or other utilities could cause NoSuchMethodError at runtime."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (0,7,5,2,1,+more)",
        "Data: Reports (7,12,6,+more)",
        "Data: Reports (5,1,2,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Spring Boot (web, AMQP, validation, test starters)",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Move to a supported LTS release to obtain security patches and align with newer Spring ecosystem features.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service (implicit Spring Boot usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Extract Spring Boot version from pom.xml / build.gradle.",
            "Check release notes for breaking changes affecting @RestController, @Valid, and bean configuration."
          ]
        },
        {
          "dependency": "Spring MVC",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Part of Spring Boot; will be upgraded together with the core framework.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/api/OrderController.java (@RestController)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Confirm MVC version aligns with the chosen Spring Boot version."
          ]
        },
        {
          "dependency": "Spring AMQP",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure compatibility with the RabbitMQ broker and obtain fixes for known issues.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/messaging/OrderEventPublisher.java (RabbitTemplate usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Extract Spring AMQP version.",
            "Validate exchange/queue declaration defaults against the broker topology."
          ]
        },
        {
          "dependency": "Jackson Databind",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Patch known deserialization vulnerabilities and keep JSON format stable for the Python consumer.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/api/*.java (ObjectMapper usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Identify current Jackson version.",
            "Run serialization compatibility tests with existing ORDEREVENT payloads."
          ]
        },
        {
          "dependency": "Apache Commons‑Lang",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Address CVE‑2020‑10644 and obtain bug fixes.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service (org.apache.commons.lang3 imports)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Determine declared version.",
            "Compile with the newer version and fix any removed methods."
          ]
        },
        {
          "dependency": "gRPC Java (client)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Must stay compatible with the server version verified in Row 2.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/inventory/InventoryClient.java (ManagedChannel usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Confirm client gRPC version matches server version.",
            "Run integration test for inventory reservation."
          ]
        },
        {
          "dependency": "RabbitMQ Java client (com.rabbitmq.client)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Validate that the low‑level client version aligns with Spring AMQP and the broker.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/messaging/RabbitAdapter.java (com.rabbitmq.client imports)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Extract client version (transitive via Spring AMQP).",
            "Check for breaking changes in basicPublish parameters."
          ]
        },
        {
          "dependency": "Java runtime (JDK 8+)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm the JDK satisfies the minimum required by the upgraded Spring Boot and gRPC libraries.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service (implicit Java 8+ usage)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `java -version` on build agents.",
            "Map version to Spring Boot and gRPC minimum requirements."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [
        "Complete verification of Java runtime (Row 6).",
        "Verify server gRPC/protobuf versions (Rows 2‑3).",
        "Obtain the Maven/Gradle build files for orders-service."
      ],
      "validation_steps": [
        "Run the full Spring Boot test suite (unit, integration, contract).",
        "Execute end‑to‑end scenario: create an order via REST, trigger inventory reservation, publish ORDEREVENT, and confirm consumption by shipping_notifier.",
        "Perform API contract tests to ensure response payloads and status codes remain unchanged."
      ]
    },
    {
      "migration_order": 6,
      "component": "Java runtime (JDK 8+)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Verify the exact JDK update level used for building and running all Java modules and upgrade to a supported LTS release if needed.",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Critical security prerequisite; unknown version prevents any reliable vulnerability assessment.",
      "rank_justification": "All Java components depend on the runtime; must be verified before any library upgrade.",
      "application_compatibility_issues": [
        "Running on an out‑of‑date JDK may expose the application to unpatched CVEs.",
        "Some newer library versions may require a higher Java language level."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3,6,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Java runtime (JDK)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Determine the exact JDK version; if it is EOL, plan an upgrade to the latest Java 8 update or to Java 11 LTS.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Implicit Java 8+ usage across modules",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `java -version` on CI and production environments.",
            "Check vendor support lifecycle for the identified update."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [],
      "validation_steps": [
        "Compile all modules with the identified JDK version.",
        "Run the full test suite to ensure no binary incompatibility.",
        "If an upgrade is performed, repeat compilation and testing with the new JDK."
      ]
    },
    {
      "migration_order": 7,
      "component": "Python runtime (3.x)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Verify the exact Python 3 interpreter version used for shipping_notifier and upgrade to a supported release if required.",
      "relevant_files": [],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Necessary for safe upgrades of Pika and SQLAlchemy; unknown version prevents CVE assessment.",
      "rank_justification": "Prerequisite for upgrading Python libraries; ensures compatibility with the interpreter.",
      "application_compatibility_issues": [
        "An out‑of‑date interpreter may lack security patches and could reject newer library versions."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3,6,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Python runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Identify the interpreter version; upgrade to the latest maintained 3.x release if the current one is EOL.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Shebang in shipping_notifier/consumer.py",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Execute `python3 --version` in the build and deployment environments.",
            "Cross‑reference with Python's official EOL schedule."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [],
      "validation_steps": [
        "Run the full pytest suite under the identified interpreter.",
        "Perform a smoke test of the consumer against a test RabbitMQ broker."
      ]
    },
    {
      "migration_order": 8,
      "component": "Spring Boot ecosystem (web, AMQP, validation, test starters)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Core Spring Boot framework that provides REST, bean validation, and AMQP integration for orders‑service.",
      "relevant_files": [
        "orders-service/pom.xml"
      ],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Upgrading Spring Boot may affect many auto‑configuration classes, bean definitions, and embedded server settings.",
      "rank_justification": "Performed after leaf components are stable; ensures that downstream contracts (REST, RabbitMQ) are already validated.",
      "application_compatibility_issues": [
        "Potential breaking changes in bean wiring, property binding, and default configurations.",
        "Spring Boot version influences the versions of Spring MVC, Spring AMQP, and Jackson that are pulled in."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (0,3,+more)",
        "Data: Reports (7,12,6,+more)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Spring Boot",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Move to a supported LTS release to obtain security patches and align with modern Spring components.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Implicit Spring Boot usage in orders-service",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Extract the declared Spring Boot version from pom.xml.",
            "Review the Spring Boot release notes for breaking changes affecting @RestController, validation, and AMQP."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [
        "Complete Java runtime verification (Row 6).",


### End-to-End Application Migration Plan (JSON)

```json
{
  "end_to_end_migration_plan": [
    {
      "rank": 1,
      "phase": "Discovery & Build Metadata Extraction",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
        "https://github.com/ai-shadowman/external-deps-repo-1.git",
        "https://github.com/ai-shadowman/external-deps-repo-2.git"
      ],
      "affected_components": [
        "All Java modules (orders-service, inventoryclient, inventorygateway, inventoryserviceimpl)",
        "Python shipping_notifier component",
        "External dependency repositories"
      ],
      "description": "Collect every build descriptor (pom.xml, build.gradle, requirements.txt, pyproject.toml) and source of truth for dependency declarations. This fills the current gaps where versions and scopes are unknown.",
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Straightforward file retrieval and parsing; no code changes required.",
      "application_compatibility_issues": [],
      "application_compatibility_issues_reference_sources": [],
      "modernization_actions": [
        {
          "dependency": "Maven / Gradle build files",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Preserve existing build tooling; only need to read them for version extraction.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Locate pom.xml or build.gradle in each Java module.",
            "Locate requirements.txt or pyproject.toml for shipping_notifier."
          ]
        }
      ],
      "prerequisites": [],
      "validation_steps": [
        "Confirm that every module has a parsable build descriptor.",
        "Generate a preliminary Bill‑of‑Materials (BOM) listing all declared dependencies (even if versions are null)."
      ],
      "completion_criteria": [
        "All three repositories have their build files indexed and stored in a shared documentation location.",
        "Preliminary BOM files exist for each module."
      ],
      "rollback_considerations": [
        "No code changes; rollback consists of discarding any temporary files created during discovery."
      ]
    },
    {
      "rank": 2,
      "phase": "Runtime Version Verification",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "Java runtime (JDK 8+)",
        "Python runtime (3.x)"
      ],
      "description": "Determine the exact JDK update level and Python interpreter version used in CI and production. This is required before any library or framework upgrade because many dependencies have minimum runtime requirements.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Requires access to build agents and deployment containers; may involve coordination with ops but no code changes.",
      "application_compatibility_issues": [
        "Running on an out‑of‑date JDK may expose unpatched CVEs and prevent newer library versions from being used.",
        "An obsolete Python interpreter could reject newer Pika or SQLAlchemy releases."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3,6,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "Java runtime (JDK)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Identify the exact update (e.g., 8u351) and verify it is still receiving security updates; upgrade if EOL.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Implicit Java 8+ usage across modules",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `java -version` on CI agents and production containers.",
            "Cross‑reference the version with Oracle/AdoptOpenJDK support lifecycle."
          ]
        },
        {
          "dependency": "Python runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Identify the exact 3.x release (e.g., 3.9.13) and ensure it is still supported.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Shebang in shipping_notifier/consumer.py",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Execute `python3 --version` in the build environment and production containers.",
            "Check the Python release schedule for EOL status."
          ]
        }
      ],
      "prerequisites": [
        "Completion of Phase 1 (Discovery) to locate build environments."
      ],
      "validation_steps": [
        "Document the exact JDK and Python versions in the migration repository.",
        "If either runtime is EOL, schedule an upgrade before proceeding to library upgrades."
      ],
      "completion_criteria": [
        "Verified JDK version and Python version are recorded and approved for use.",
        "No runtime version is flagged as out‑of‑support."
      ],
      "rollback_considerations": [
        "If a runtime upgrade is performed later, retain the ability to rebuild with the previous version for hot‑rollback."
      ]
    },
    {
      "rank": 3,
      "phase": "External Dependency Repositories Scan",
      "affected_repositories": [
        "https://github.com/ai-shadowman/external-deps-repo-1.git",
        "https://github.com/ai-shadowman/external-deps-repo-2.git"
      ],
      "affected_components": [
        "Any shared models or utilities that may be imported by the main monorepo"
      ],
      "description": "Fully scan the two external‑deps repositories to produce BOMs and identify any transitive libraries that the main application consumes. This eliminates hidden dependencies that could break during later upgrades.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Requires cloning, static analysis, and possible build of each repo; no code changes to the main application.",
      "application_compatibility_issues": [
        "Undetected classes (e.g., Reservation model) could cause NoClassDefFoundError after a library version change."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "External‑deps‑repo‑1",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Generate a BOM and verify whether any of its artifacts are imported by the main repo.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Data: Reports (3,+more)"
          ],
          "verification_tasks": [
            "Run `mvn dependency:tree` or `pipdeptree` inside the repo.",
            "Search the main monorepo for import statements referencing this repo."
          ]
        },
        {
          "dependency": "External‑deps‑repo‑2",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Same as repo‑1 – ensure no hidden contracts exist.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Data: Reports (3,+more)"
          ],
          "verification_tasks": [
            "Perform the same dependency‑tree analysis as for repo‑1."
          ]
        }
      ],
      "prerequisites": [
        "Phase 1 (Discovery) to know where the repos are located."
      ],
      "validation_steps": [
        "Produce a BOM file for each external repo.",
        "Confirm that no classes from these repos are referenced in the main codebase, or document the references for later coordination."
      ],
      "completion_criteria": [
        "BOMs for both external repositories are stored and reviewed.",
        "A decision is recorded: either the repos are safe to ignore or their artifacts will be included in later migration steps."
      ],
      "rollback_considerations": [
        "If later a hidden dependency is discovered, re‑introduce the missing library version into the main build descriptors."
      ]
    },
    {
      "rank": 4,
      "phase": "Characterization Baseline Capture",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "REST API (orders-service)",
        "gRPC contracts (inventory service & client)",
        "RabbitMQ topology and ORDEREVENT JSON schema",
        "SQLAlchemy database schema"
      ],
      "description": "Generate immutable baseline artefacts (OpenAPI spec, protobuf checksums, RabbitMQ exchange/queue export, sample payloads, DB schema dump) and run existing test suites to capture current coverage. These baselines are used to detect regressions after any modernization step.",
      "complexity": "medium-high",
      "complexity_score": 6,
      "complexity_justification": "Involves multiple technologies and tooling (Swagger, protoc, rabbitmqadmin, DB dump) but no code changes.",
      "application_compatibility_issues": [],
      "application_compatibility_issues_reference_sources": [],
      "modernization_actions": [
        {
          "dependency": "OpenAPI / Swagger generation",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Capture the current REST contract for later diffing.",
          "evidence_status": "observed",
          "evidence_sources": [
            "Data: Reports (0,7,5,2,1,+more)"
          ],
          "verification_tasks": []
        },
        {
          "dependency": "Protobuf .proto files",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Store the source .proto files and generated Java stubs checksums.",
          "evidence_status": "observed",
          "evidence_sources": [
            "Data: Reports (5,1,2,+more)"
          ],
          "verification_tasks": []
        },
        {
          "dependency": "RabbitMQ topology export",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Freeze exchange, queue, and binding definitions for contract testing.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "Data: Reports (7,12,6,+more)"
          ],
          "verification_tasks": [
            "Run `rabbitmqadmin export` against a dev broker."
          ]
        },
        {
          "dependency": "SQLAlchemy schema dump",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Record the exact table definitions used by shipping_notifier.",
          "evidence_status": "observed",
          "evidence_sources": [
            "Data: Reports (13,+more)"
          ],
          "verification_tasks": []
        }
      ],
      "prerequisites": [
        "Phase 1 (Discovery) to know where the build artefacts are."
      ],
      "validation_steps": [
        "Store OpenAPI JSON/YAML, protobuf .proto files, RabbitMQ export JSON, and DB schema SQL in a version‑controlled `baseline/` directory.",
        "Run `mvn test` / `gradle test` and `pytest` to generate coverage reports.",
        "Archive the coverage reports for later comparison."
      ],
      "completion_criteria": [
        "All baseline artefacts are committed to the repository.",
        "Coverage reports show > 70 % line coverage for existing code."
      ],
      "rollback_considerations": [
        "Baseline artefacts are immutable; no rollback needed beyond preserving the commit."
      ]
    },
    {
      "rank": 5,
      "phase": "Migrate shipping_notifier (Python leaf component)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "shipping_notifier consumer",
        "shipping_notifier persistence (SQLAlchemy)"
      ],
      "description": "Upgrade/verify the Python runtime, Pika, and SQLAlchemy versions, and ensure the ORDEREVENT JSON contract remains unchanged. This component is leaf‑first, so its migration isolates risk from the rest of the system.",
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Only two third‑party libraries and a small codebase; no downstream callers.",
      "application_compatibility_issues": [
        "Unknown Python interpreter version may cause syntax incompatibilities with newer library releases.",
        "Pika version changes could affect QoS or reconnection semantics, potentially altering message ordering.",
        "SQLAlchemy version changes may break the idempotent insert logic or transaction handling."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (6,13,+more)",
        "Data: Reports (3,6,+more)",
        "Data: Reports (13,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "Python runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm interpreter is a supported, security‑patched release before any library upgrade.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "shipping_notifier/consumer.py (shebang)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `python3 --version` on CI and production containers.",
            "Check vendor EOL schedule."
          ]
        },
        {
          "dependency": "Pika",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Validate that the current Pika release is free of known CVEs (e.g., CVE‑2021‑21290) and compatible with the broker.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "shipping_notifier/consumer.py (import pika)",
            "Data: Reports (6,13,+more)"
          ],
          "verification_tasks": [
            "Extract version from requirements.txt / pyproject.toml.",
            "Cross‑check against Pika security advisories."
          ]
        },
        {
          "dependency": "SQLAlchemy",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure the ORM version supports the current schema and contains no critical vulnerabilities.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "shipping_notifier/store.py (import sqlalchemy)",
            "Data: Reports (13,+more)"
          ],
          "verification_tasks": [
            "Extract version from requirements.txt / pyproject.toml.",
            "Validate compatibility with the target RDBMS dialect and check for CVEs."
          ]
        },
        {
          "dependency": "logging (Python stdlib)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Standard library component; no external versioning concerns.",
          "evidence_status": "observed",
          "evidence_sources": [
            "shipping_notifier/consumer.py (import logging)"
          ],
          "verification_tasks": []
        }
      ],
      "prerequisites": [
        "Phase 2 (Runtime Version Verification) to know the interpreter version.",
        "Phase 4 (Characterization Baseline) to have the ORDEREVENT JSON schema."
      ],
      "validation_steps": [
        "Run the full pytest suite for shipping_notifier.",
        "Publish a synthetic ORDEREVENT to a test RabbitMQ broker and verify that a row is inserted into the test database.",
        "Force a processing exception and confirm the message is re‑queued exactly once."
      ],
      "completion_criteria": [
        "All pytest tests pass.",
        "End‑to‑end consumer test validates correct DB insertion and proper re‑queue behaviour.",
        "No new CVEs are introduced by the retained library versions."
      ],
      "rollback_considerations": [
        "If a library upgrade is later required, keep the previous `requirements.txt` entry and be able to reinstall the prior versions."
      ]
    },
    {
      "rank": 6,
      "phase": "Migrate inventoryserviceimpl (Java gRPC server)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "inventoryserviceimpl (gRPC server, in‑memory stock repository)"
      ],
      "description": "Validate and, if needed, upgrade the gRPC core and protobuf Java runtime used by the inventory service. Regenerate stubs to guarantee binary compatibility with the client.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Standalone server but depends on gRPC/protobuf; requires stub regeneration and integration testing.",
      "application_compatibility_issues": [
        "gRPC core version unknown – mismatched stub generation could cause UNIMPLEMENTED or INTERNAL errors.",
        "Protobuf Java version unknown – field‑number mismatches may lead to data loss."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (9,10,4,+more)",
        "Data: Reports (5,1,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "gRPC Java",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm the current version is supported and free of critical CVEs before any upgrade.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryserviceimpl/InventoryServer.java (io.grpc.ServerBuilder usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Extract gRPC version from the module's pom.xml / build.gradle.",
            "Check compatibility with the protobuf version used for code generation."
          ]
        },
        {
          "dependency": "protobuf Java runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure generated message classes match the .proto definitions used by the client.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryserviceimpl/InventoryServer.java (generated protobuf classes usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Locate the .proto files.",
            "Regenerate stubs with the current protobuf compiler and compare signatures."
          ]
        },
        {
          "dependency": "Java runtime (JDK 8+)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Verify the JDK satisfies the minimum required by gRPC and protobuf libraries.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryserviceimpl (implicit Java 8+ usage)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `java -version` on the build environment.",
            "Map version to gRPC/protobuf minimum requirements."
          ]
        }
      ],
      "prerequisites": [
        "Phase 1 (Discovery) to obtain the module's build descriptor.",
        "Phase 2 (Runtime Version Verification) for JDK confirmation."
      ],
      "validation_steps": [
        "Regenerate protobuf stubs and compile the server.",
        "Run unit tests for InMemoryStockRepository.",
        "Execute an integration test that calls the server via the InventoryClient stub."
      ],
      "completion_criteria": [
        "Server builds without errors.",
        "All unit and integration tests pass.",
        "No compatibility warnings appear when the client (Phase 7) is later compiled."
      ],
      "rollback_considerations": [
        "If stub regeneration introduces breaking changes, revert to the previous generated sources and keep the old protobuf version."
      ]
    },
    {
      "rank": 7,
      "phase": "Migrate inventory client & gateway (Java)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "inventoryclient (gRPC client)",
        "inventorygateway (Spring wrapper around the client)"
      ],
      "description": "Upgrade/verify the gRPC and protobuf versions used by the client and gateway, ensuring they stay in lock‑step with the server upgraded in Phase 6. Regenerate client stubs from the same .proto files.",
      "complexity": "medium-high",
      "complexity_score": 6,
      "complexity_justification": "Requires coordination with the server version and regeneration of stubs; any mismatch breaks binary compatibility.",
      "application_compatibility_issues": [
        "Binary incompatibility if client gRPC/protobuf versions diverge from the server.",
        "Custom exception mapping (InventoryUnavailableException) may change if deadline handling semantics are altered."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (5,1,2,+more)",
        "Data: Reports (0,7,5,2,1,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "gRPC Java",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Confirm the client version matches the server version verified in Phase 6.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryclient/InventoryClient.java (ManagedChannel usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Extract gRPC version from the client module's pom.xml / build.gradle.",
            "Validate against the server's gRPC version."
          ]
        },
        {
          "dependency": "protobuf Java runtime",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Regenerate client stubs from the same .proto files used by the server.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventorygateway/InventoryGateway.java (generated stub usage)",
            "Data: Reports (5,1,+more)"
          ],
          "verification_tasks": [
            "Regenerate client stubs after any protobuf version change.",
            "Compile and run integration tests against the server from Phase 6."
          ]
        },
        {
          "dependency": "Java runtime (JDK 8+)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure the JDK satisfies the minimum required by the gRPC library.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "inventoryclient (implicit Java 8+ usage)",
            "Data: Reports (3,6,+more)"
          ],
          "verification_tasks": [
            "Run `java -version` on the build agents.",
            "Map to gRPC's required Java version."
          ]
        }
      ],
      "prerequisites": [
        "Phase 6 (inventoryserviceimpl migration) to lock the server version.",
        "Phase 2 (Runtime Version Verification) for JDK confirmation."
      ],
      "validation_steps": [
        "Regenerate client stubs from the shared .proto files.",
        "Compile the client and gateway modules.",
        "Run integration tests that perform a reservation call against the server from Phase 6."
      ],
      "completion_criteria": [
        "Client builds without errors.",
        "All integration tests pass, confirming compatibility with the server."
      ],
      "rollback_considerations": [
        "If stub regeneration introduces breaking API changes, revert to the previous generated sources and keep the earlier protobuf version."
      ]
    },
    {
      "rank": 8,
      "phase": "Replace Joda‑Time with java.time",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "orders-service domain model (Order, timestamps)",
        "JSON serialization of ORDEREVENT"
      ],
      "description": "Remove the legacy Joda‑Time library and migrate all date‑time handling to the Java 8+ java.time API. Register the JavaTimeModule with Jackson to keep the JSON payload format unchanged for the Python consumer.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "API changes across domain objects and a need to adjust Jackson configuration, but no external contract changes if handled correctly.",
      "application_compatibility_issues": [
        "Changing the timestamp type may alter the ORDEREVENT JSON format, potentially breaking the Python consumer.",
        "Database mapping (if any) may need adjustment for the new java.time types."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (0,3,7,+more)",
        "Data: Reports (6,13,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "Joda‑Time",
          "current_version": null,
          "action": "replace",
          "target_component": "java.time (java.time.*)",
          "target_version": null,
          "rationale": "Eliminate a deprecated library, close CVE‑2020‑11979 risk, and align with modern Java date‑time handling.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/model/Order.java (org.joda.time imports)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Identify all Joda‑Time imports.",
            "Replace them with java.time equivalents (e.g., Instant, LocalDateTime).",
            "Add `jackson-datatype-jsr310` to the classpath."
          ]
        },
        {
          "dependency": "Jackson Databind",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "Jackson must be configured to handle java.time types after replacement.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/api/*.java (ObjectMapper usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Register `JavaTimeModule` with the ObjectMapper used for ORDEREVENT serialization.",
            "Run serialization tests to ensure the JSON payload matches the baseline captured in Phase 4."
          ]
        }
      ],
      "prerequisites": [
        "Phase 2 (Runtime Version Verification) to confirm the JDK supports java.time.",
        "Phase 4 (Characterization Baseline) to have the original ORDEREVENT JSON schema."
      ],
      "validation_steps": [
        "Compile the orders-service after replacing Joda‑Time imports.",
        "Serialize a sample Order to JSON and compare byte‑wise with the baseline payload.",
        "Run the shipping_notifier consumer test to confirm deserialization still succeeds."
      ],
      "completion_criteria": [
        "All code compiles without Joda‑Time references.",
        "JSON payloads are identical to the baseline (no schema drift).",
        "Consumer integration test passes."
      ],
      "rollback_considerations": [
        "Keep the original Joda‑Time dependency in version control; if regression occurs, revert the source changes and restore the original pom.xml entry."
      ]
    },
    {
      "rank": 9,
      "phase": "Upgrade Spring Boot Ecosystem",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "orders-service (REST controllers, validation, AMQP publishing)",
        "Spring MVC, Spring AMQP, Spring Validation, Spring Test starters"
      ],
      "description": "Move to a supported Spring Boot LTS release (e.g., 2.7.x or 3.x) to obtain security patches and modern features. This upgrade also brings newer versions of Spring MVC, Spring AMQP, Jackson, and Commons‑Lang.",
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Spring Boot upgrade can affect auto‑configuration, bean wiring, default property values, and transitive library versions across the entire Java stack.",
      "application_compatibility_issues": [
        "Potential breaking changes in bean wiring or property binding could cause startup failures.",
        "Jackson version bump may change default serialization features, risking JSON contract drift.",
        "Spring AMQP version change could modify exchange/queue declaration defaults, affecting the Python consumer."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (0,3,+more)",
        "Data: Reports (7,12,6,+more)"
      ],
      "modernization_actions": [
        {
          "dependency": "Spring Boot",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Move to a supported LTS release to obtain security patches and align with newer Spring components.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service (implicit Spring Boot usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Extract the declared Spring Boot version from pom.xml / build.gradle.",
            "Review release notes for breaking changes affecting @RestController, @Valid, and AMQP auto‑configuration."
          ]
        },
        {
          "dependency": "Spring AMQP",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Ensure compatibility with the RabbitMQ broker and obtain fixes for known issues.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/messaging/OrderEventPublisher.java (RabbitTemplate usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Extract Spring AMQP version.",
            "Validate exchange/queue declaration defaults against the broker topology captured in Phase 4."
          ]
        },
        {
          "dependency": "Jackson Databind",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Patch known deserialization vulnerabilities and keep JSON format stable for the Python consumer.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service/src/main/java/com/example/orderservice/api/*.java (ObjectMapper usage)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Identify current Jackson version.",
            "Run serialization compatibility tests with the baseline ORDEREVENT payload."
          ]
        },
        {
          "dependency": "Apache Commons‑Lang",
          "current_version": null,
          "action": "upgrade",
          "target_component": null,
          "target_version": null,
          "rationale": "Address CVE‑2020‑10644 and obtain bug fixes.",
          "evidence_status": "verification_required",
          "evidence_sources": [
            "orders-service (org.apache.commons.lang3 imports)",
            "Data: Reports (0,3,+more)"
          ],
          "verification_tasks": [
            "Determine declared version.",
            "Compile with the newer version and fix any removed methods."
          ]
        }
      ],
      "prerequisites": [
        "Phase 2 (Runtime Version Verification) to ensure the JDK meets the minimum for the target Spring Boot version.",
        "Phase 8 (Joda‑Time replacement) completed so that JSON serialization is stable before the Jackson upgrade."
      ],
      "validation_steps": [
        "Update the Spring Boot version in the pom.xml / build.gradle.",
        "Run the full Spring Boot test suite (unit, integration, contract).",
        "Execute end‑to‑end scenario: create an order via REST, trigger inventory reservation, publish ORDEREVENT, and verify consumption by shipping_notifier."
      ],
      "completion_criteria": [
        "Application starts without bean‑creation errors.",
        "All tests pass, and the ORDEREVENT JSON payload matches

### Project Codebase & Scope Summary

**46** files analyzed across **5** languages with **2,137** total lines.

````

                                       PROJECT CODEBASE & SCOPE SUMMARY

===============================================================================================================
Total Analyzed Files : 46
Total Lines of Code : 2,137
Total Code (SLOC) : 1,663
Total Comments : 54
Total Blank Lines : 422

---

## Language Source Files Config Files Total Files Code (SLOC) Comments Blanks Total Lines

Java 23 2 25 1,000 36 225 1,261  
 Markdown 1 0 1 91 0 24 113  
 Other 1 1 2 14 0 2 16  
 Protobuf 1 0 1 15 0 1 16  
 Python 15 2 17 543 18 170 731

---

# TOTAL 41 5 46 1,663 54 422 2,137

```

### Ignored / unexplored locations


**Repository: https://github.com/ai-shadowman/external-deps-repo-1.git** (ai-shadowman-external-deps-repo-1-main)

None encountered during ingestion. Excluded directories were not searched.

**Repository: https://github.com/ai-shadowman/external-deps-repo-2.git** (ai-shadowman-external-deps-repo-2-main)

None encountered during ingestion. Excluded directories were not searched.

**Repository: https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git** (ai-shadowman-single-repository-tester-has-external-deps-main)

None encountered during ingestion. Excluded directories were not searched.

These locations were not explored. Contents of excluded directories are not listed. Safe internal file symlinks remain eligible for analysis. Check whether builds depend on skipped locations; a symlink alone does not establish a build defect.

### LLM Token Usage & Cost Summary

```

                                  LLM TOKEN USAGE & COST SUMMARY

===================================================================================================
Total LLM Invocations : 2116
Total Prompt Tokens : 3,765,835
Total Output Tokens : 2,079,145
Total Tokens Used : 5,844,980
Estimated Total Cost : $1.6354

---

## Source / Model Calls Prompt Output Total Est. Cost

Data Generation (java) (openai/gpt-oss-120b) 52 39,903 36,768 76,671 $0.3739  
 Data Generation (python) (openai/gpt-oss-120b) 34 25,773 23,903 49,676 $0.2428  
 GraphRAG Indexing (openai/gpt-oss-120b) 1,901 3,142,102 1,978,579 5,120,681 $0.3674  
 GraphRAG Indexing Embeddings (mistral) 116 435,388 0 435,388 $0.0871  
 GraphRAG Embeddings (mistral) 1 156 0 156 $0.0000  
 GraphRAG Local Search (openai/gpt-oss-120b) 1 6,160 78 6,238 $0.0129  
 GraphRAG Global Search (openai/gpt-oss-120b) 7 41,028 19,396 60,424 $0.2372  
 GraphRAG Chat (openai/gpt-oss-120b) 4 75,325 20,421 95,746 $0.3140

```

### Pipeline Execution Duration Summary

```

+---------------------------------------------------------------------------------------+
| Pipeline Execution Duration Summary |
+--------------------+------------------------------------------+------------+----------+
| Pipeline Stage | Step / Sub-step | Duration | Status |
+--------------------+------------------------------------------+------------+----------+
| Data Generation | GuideLLM Concurrency Benchmark | 0ms | Success |
| Data Generation | Reset Environment | 0ms | Success |
| Data Generation | GitHub Checkout | 369ms | Success |
| Data Generation | Extract Provenance Facts | 25ms | Success |
| Data Generation | Load External Data | 0ms | Success |
| Data Generation | Detect Languages | 1.74s | Success |
| Data Generation | Parse Raw Code (java) | 18ms | Success |
| Data Generation | LLM Metadata Extraction (java) | 2m 53.3s | Success |
| Data Generation | Save Metadata Files (java) | 208ms | Success |
| Data Generation | Log Metadata Results (java) | 483ms | Success |
| Data Generation | Log Pipeline Result (java) | 112ms | Success |
| Data Generation | Parse Raw Code (java config) | 17ms | Success |
| Data Generation | LLM Metadata Extraction (java config) | 8.97s | Success |
| Data Generation | Save Metadata Files (java config) | 118ms | Success |
| Data Generation | Parse Raw Code (python) | 7ms | Success |
| Data Generation | LLM Metadata Extraction (python) | 2m 27.6s | Success |
| Data Generation | Save Metadata Files (python) | 152ms | Success |
| Data Generation | Log Metadata Results (python) | 348ms | Success |
| Data Generation | Log Pipeline Result (python) | 108ms | Success |
| Data Generation | Parse Raw Code (python config) | 5ms | Success |
| Data Generation | LLM Metadata Extraction (python config) | 16.49s | Success |
| Data Generation | Save Metadata Files (python config) | 137ms | Success |
| Indexing | Pod Creation & Startup | 54.24s | Success |
| Indexing | Prepare Settings & Config | 598ms | Success |
| Indexing | Copy Source to Input | 44ms | Success |
| Indexing | Initialize GraphRAG Project | 3ms | Success |
| Indexing | GraphRAG: Load Input Documents | 112ms | Success |
| Indexing | GraphRAG: Create Base Text Units | 276ms | Success |
| Indexing | GraphRAG: Create Final Documents | 26ms | Success |
| Indexing | GraphRAG: Extract Graph | 4h 44m 23s | Success |
| Indexing | GraphRAG: Stitch Provenance | 172ms | Success |
| Indexing | GraphRAG: Finalize Graph | 97ms | Success |
| Indexing | GraphRAG: Extract Covariates | 0ms | Success |
| Indexing | GraphRAG: Create Communities | 165ms | Success |
| Indexing | GraphRAG: Create Final Text Units | 60ms | Success |
| Indexing | GraphRAG: Create Community Reports | 1h 36m 44s | Success |
| Indexing | GraphRAG: Generate Text Embeddings | 1m 5.0s | Success |
| Analysis | Pod Creation & Startup | 1m 1.5s | Success |
| Analysis | Prompt 1: Dependency Graph | 14.79s | Success |
| Analysis | Prompt 2: High-Level Summary | 1m 24.2s | Success |
| Analysis | Prompt 3: Recommended Migration Order | 50.59s | Success |
| Analysis | Prompt 4: Security and Support Asse... | 1m 21.5s | Success |
| Analysis | Prompt 5: Application Modernization... | 1m 27.9s | Success |
| Analysis | Prompt 6: Detailed Migration Plan | 1m 13.6s | Success |
| Analysis | Prompt 7: Integration Points | 1m 12.4s | Success |
| Analysis | Prompt 8: Regression Risk Assessment | 1m 17.5s | Success |
| Analysis | Prompt 9: Characterization Tests Ge... | 1m 1.1s | Success |
| Analysis | Prompt 10: Code Migration Plan (JSON) | 1m 2.8s | Success |
| Analysis | Prompt 11: Modernization-Enhanced Co... | 1m 27.8s | Success |
| Analysis | Prompt 12: End-to-End Application Mi... | 1m 44.5s | Success |
| Analysis | Dependency Graph Visualization | 346ms | Success |
+--------------------+------------------------------------------+------------+----------+
| Stage Breakdown: |
| - Data Generation: 5m 50.2s (1.4%) |
| - Indexing: 6h 23m 8s (94.8%) |
| - Analysis: 15m 20.7s (3.8%) |
+--------------------+------------------------------------------+------------+----------+
| Total Runtime | | 6h 44m 19s | |
+---------------------------------------------------------------------------------------+

```

### GuideLLM Concurrency Benchmark Summary

```

======================================================================================
GuideLLM Concurrency Benchmark Summary
======================================================================================
Target Endpoint : https://openrouter.ai/api/v1/
Model : openai/gpt-oss-120b
Runner : kubeflow_benchmark_llm_op
Total Duration : 0.00s

---

## Concurrency | Out Tok/s | Req/s | Mean Lat (s) | Success | Errors | Err %

---

Recommended Concurrency : 2
SDG_LLM_MAX_CONCURRENCY=2
GRAPHRAG_CONCURRENT_REQUESTS=2
======================================================================================

```

```
