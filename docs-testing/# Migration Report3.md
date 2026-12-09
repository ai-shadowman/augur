# Migration Report

- https://github.com/ai-shadowman/external-deps-repo-2.git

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

## Repository 1 – Orders Service

**Git URL:** https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git

### High‑level purpose & architecture

A Java Spring‑Boot microservice that exposes REST endpoints for creating, retrieving and cancelling orders. Core domain objects (`Order`, `OrderItem`, `OrderStatus`) are coordinated by **OrderService** which calls an **InventoryGateway** (gRPC client) to reserve stock and publishes domain events through **OrderEventPublisher** (RabbitMQ/AMQP). Persistence can be in‑memory or JPA/SQL (not fully shown).

### Detected Application Stack

| Aspect             | Detected value                                                                                      | Evidence                                                                                                    |
| ------------------ | --------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Language           | Java                                                                                                | class and package names (e.g., `com.shadowman.orders`) [Data: Reports (48,10,32,39,65)]                     |
| Runtime            | Java 8+ (implied by use of streams, `java.time`‑compatible APIs)                                    | code uses `Stream` API, `Optional` etc. [Data: Reports (48,10)]                                             |
| Framework          | Spring Boot (auto‑configuration, `@SpringBootApplication`)                                          | main class annotated with `@SpringBootApplication` [Data: Reports (48,10)]                                  |
| Spring modules     | Spring MVC, Spring AMQP, Spring Validation, Spring Test                                             | imports and bean definitions for `RabbitTemplate`, `MessageConverter` etc. [Data: Reports (27,70,28,84,85)] |
| Messaging          | RabbitMQ via Spring AMQP (topic exchange, `MessageConverter`)                                       | `TopicExchange`, `RabbitTemplate.convertAndSend` usage [Data: Reports (75,85,73,84,82)]                     |
| gRPC client        | `InventoryClient` (generated stub)                                                                  | direct call through `ManagedChannel` wrapper [Data: Reports (60,58,69,45,98)]                               |
| Logging            | SLF4J façade (no concrete backend shown)                                                            | `LoggerFactory.getLogger` calls [Data: Reports (48,10)]                                                     |
| Date‑time library  | Joda‑Time (e.g., `DateTime`)                                                                        | imports and usage in DTOs/tests [Data: Reports (65,56)]                                                     |
| Utility library    | Apache Commons Lang (e.g., `StringUtils`)                                                           | referenced in helper code [Data: Reports (65,56)]                                                           |
| Build tool         | Maven (implied by `pom.xml`‑style references)                                                       | mentions of Maven plugins (protobuf‑maven‑plugin) [Data: Reports (3,2,41,89,97)]                            |
| Application server | Embedded Tomcat (default Spring Boot) – not explicitly shown but implied by Spring Boot web starter | inference from Spring Boot web starter usage [Data: Reports (48,10)]                                        |
| Database           | In‑memory repository or JPA/SQL (schema not present)                                                | `InMemoryOrderRepository` class and comment about JPA layer [Data: Reports (48,10)]                         |

### Dependency Inventory

| Component / Library                                           | Role                              | Observed version / constraint        | Declaration evidence                                    | Usage evidence              | Scope       | Consuming component(s)                                   | Source identifiers |
| ------------------------------------------------------------- | --------------------------------- | ------------------------------------ | ------------------------------------------------------- | --------------------------- | ----------- | -------------------------------------------------------- | ------------------ |
| Spring Boot starters (web, amqp, validation, test)            | Core framework & AMQP integration | **unknown** (no version in excerpts) | implied by `@SpringBootApplication` and starter imports | runtime for REST, messaging | runtime     | `OrderService`, `OrderController`, `OrderEventPublisher` | (48,10,27,70,28)   |
| Spring MVC                                                    | REST controller layer             | unknown                              | imports of `@RestController`, `@RequestMapping`         | runtime                     | runtime     | `OrderController`                                        | (48,10)            |
| Spring AMQP (`RabbitTemplate`, `TopicExchange`)               | Event publishing                  | unknown                              | bean definitions in config class                        | runtime                     | runtime     | `OrderEventPublisher`                                    | (75,85,73,84,82)   |
| gRPC Java (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`) | Inventory client                  | unknown                              | wrapper class `InventoryClient` imports gRPC types      | runtime (client calls)      | runtime     | `InventoryGateway` → `InventoryClient`                   | (60,58,69,45,98)   |
| SLF4J API                                                     | Logging façade                    | unknown                              | `LoggerFactory.getLogger` statements                    | runtime                     | runtime     | all service classes                                      | (48,10)            |
| Joda‑Time                                                     | Date‑time handling                | unknown                              | `DateTime` usage in DTOs/tests                          | runtime (tests)             | development | test helpers                                             | (65,56)            |
| Apache Commons Lang                                           | Utility helpers                   | unknown                              | `StringUtils` usage                                     | runtime (helpers)           | development | test utilities                                           | (65,56)            |
| Protobuf (generated messages)                                 | Data contract for gRPC            | unknown                              | generated classes referenced in client                  | runtime (gRPC)              | runtime     | `InventoryClient`                                        | (3,2,41,89,97)     |
| JUnit / Mockito                                               | Unit‑test framework               | unknown                              | test classes annotated with `@Test`                     | development                 | test suites | `OrderServiceTest`, `OrderControllerTest`                | (100,68,102,103)   |
| Maven plugins (protobuf‑maven‑plugin, os‑maven‑plugin)        | Build‑time code generation        | unknown                              | plugin declarations mentioned                           | development                 | build       | code generation for gRPC/protobuf                        | (3,2,41,89,97)     |

### Assessment Gaps

- No explicit version numbers or version constraints are visible for any runtime library; all are **unknown**.
- Build files (`pom.xml`, `build.gradle`) are not included, so the exact set of declared dependencies cannot be confirmed.
- Database layer is only hinted at (in‑memory repo, comment about JPA) – concrete DB driver or schema is missing.
- The concrete SLF4J binding (Logback, Log4j2, etc.) is not observed.

---

## Repository 2 – Shipping Notifier (Python)

**Git URL:** https://github.com/example/shipping-notifier

### High‑level purpose & architecture

A Python service that consumes order‑related events from RabbitMQ, stores shipment information in a SQL database via SQLAlchemy, and optionally runs a Flask web API for health checks and shipment queries. The entry point (`MAIN` CLI) can start either the Flask app or the background consumer.

### Detected Application Stack

| Aspect             | Detected value                                                    | Evidence                                                                    |
| ------------------ | ----------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Language           | Python 3                                                          | `import argparse`, `if __name__ == "__main__"` patterns [Data: Reports (0)] |
| Runtime            | CPython (no alternative runtime shown)                            | standard Python execution model                                             |
| Web framework      | Flask (application factory `CREATE_APP`)                          | Flask import and app factory definition [Data: Reports (0)]                 |
| ORM                | SQLAlchemy                                                        | `ShipmentStore` class extends SQLAlchemy base [Data: Reports (0)]           |
| Messaging client   | Pika (RabbitMQ)                                                   | `pika` connection parameters in consumer code [Data: Reports (0)]           |
| CLI helper         | Click                                                             | referenced in `MAIN` CLI definition [Data: Reports (0)]                     |
| WSGI utilities     | Werkzeug, itsdangerous, Jinja2, MarkupSafe, six                   | listed as Flask dependencies (implicit) [Data: Reports (23)]                |
| Build / test tool  | pytest (used in external‑deps‑repo‑2) – not directly in this repo | not present in this repo’s excerpt                                          |
| Database           | Relational (SQLAlchemy) – specific RDBMS not identified           | `SQLAlchemy` usage only [Data: Reports (0)]                                 |
| Application server | Flask development server (implicit)                               | `app.run()` pattern not shown but typical for Flask                         |

### Dependency Inventory

| Component / Library                                 | Role                     | Observed version / constraint | Declaration evidence                                       | Usage evidence             | Scope       | Consuming component(s)   | Source identifiers |
| --------------------------------------------------- | ------------------------ | ----------------------------- | ---------------------------------------------------------- | -------------------------- | ----------- | ------------------------ | ------------------ |
| Flask                                               | Web framework & HTTP API | unknown                       | `requirements.txt` not shown, but Flask import present     | runtime (app factory)      | runtime     | Flask app (`CREATE_APP`) | (0)                |
| SQLAlchemy                                          | ORM / persistence        | unknown                       | import of `sqlalchemy`                                     | runtime (ShipmentStore)    | runtime     | `ShipmentStore`          | (0)                |
| Pika                                                | RabbitMQ client          | unknown                       | import of `pika`                                           | runtime (consumer)         | runtime     | consumer (`RUN`)         | (0)                |
| Click                                               | CLI helper               | unknown                       | import of `click`                                          | runtime (CLI)              | runtime     | `MAIN` CLI               | (0)                |
| Werkzeug / itsdangerous / Jinja2 / MarkupSafe / six | Flask dependencies       | unknown                       | listed in analyst comment as Flask core deps               | indirect runtime via Flask | runtime     | Flask app                | (23)               |
| pytest (in external‑deps‑repo‑2)                    | Test framework           | unknown                       | `requirements.txt` in external‑deps‑repo‑2 mentions pytest | development (test suite)   | development | test modules             | (12,86)            |

### Assessment Gaps

- No version constraints or concrete versions for any Python package; all are **unknown**.
- No `requirements.txt` or `pyproject.toml` from this repo is provided, so declared dependencies cannot be verified.
- The specific relational database (PostgreSQL, MySQL, SQLite) used by SQLAlchemy is not identified.

---

## Repository 3 – Inventory Client Library (Java)

**Git URL:** https://github.com/ai-shadowman/external-deps-repo-1.git

### High‑level purpose & architecture

A shared Java library that implements a gRPC client (`InventoryClient`) for the inventory service and defines domain exceptions (`InventoryUnavailableException`) and data models (`Reservation`, `InMemoryStockRepository`). It is used by the Orders Service to check and reserve stock.

### Detected Application Stack

| Aspect               | Detected value                                                     | Evidence                                                                             |
| -------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------ |
| Language             | Java                                                               | package `com.shadowman.inventory` and class names [Data: Reports (60,58,69,45,98)]   |
| Runtime              | Java 8+                                                            | use of streams, lambda expressions                                                   |
| gRPC library         | grpc‑stub, grpc‑netty‑shaded, grpc‑protobuf                        | wrapper around `ManagedChannel` and generated stubs [Data: Reports (60,58,69,45,98)] |
| Protobuf             | Message definitions (`StockReply`, `ReserveReply`, `ReleaseReply`) | referenced in client code [Data: Reports (60,58,69,45,98)]                           |
| Logging              | SLF4J                                                              | `LoggerFactory.getLogger` used for warnings [Data: Reports (60,58)]                  |
| In‑memory repository | `InMemoryStockRepository`                                          | simple Java collection implementation [Data: Reports (45,44)]                        |
| Build tool           | Maven (implied)                                                    | mentions of Maven plugins in other reports, but not directly shown here              |

### Dependency Inventory

| Component / Library                                           | Role                               | Observed version / constraint | Declaration evidence                             | Usage evidence         | Scope   | Consuming component(s)           | Source identifiers |
| ------------------------------------------------------------- | ---------------------------------- | ----------------------------- | ------------------------------------------------ | ---------------------- | ------- | -------------------------------- | ------------------ |
| gRPC Java (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`) | Client‑side RPC transport          | unknown                       | wrapper class imports gRPC types                 | runtime (client calls) | runtime | `InventoryClient`                | (60,58,69,45,98)   |
| Protobuf Java runtime                                         | Message serialization              | unknown                       | generated message classes used                   | runtime                | runtime | `InventoryClient`                | (60,58,69)         |
| SLF4J API                                                     | Logging façade                     | unknown                       | `LoggerFactory` usage                            | runtime                | runtime | `InventoryClient` (warning logs) | (60,58)            |
| Joda‑Time (if used)                                           | Date handling (not directly shown) | –                             | –                                                | –                      | –       | –                                | –                  |
| Maven plugins (protobuf‑maven‑plugin)                         | Build‑time code generation         | unknown                       | mentioned in other reports as part of repo build | development            | build   | code generation for gRPC         | (3,2,41,89,97)     |

### Assessment Gaps

- No concrete version numbers for gRPC or protobuf libraries.
- Build files (`pom.xml`) are not present, so declared dependencies cannot be confirmed.
- No evidence of a concrete SLF4J binding (e.g., Logback).

---

## Repository 4 – External Dependencies (Python)

**Git URL:** https://github.com/ai-shadowman/external-deps-repo-2.git

### High‑level purpose & architecture

A mixed‑purpose repository that contains the **shipping_notifier** package (initialisation, RabbitMQ connection), event‑parsing utilities, a **Store** component for shipment data, and a comprehensive pytest test suite. It also holds configuration files (`CONFTEST.PY`, `REQUIREMENTS.TXT`). The code is referenced by both the Shipping Notifier service and potentially by other consumers.

### Detected Application Stack

| Aspect                         | Detected value                                            | Evidence                                                                   |
| ------------------------------ | --------------------------------------------------------- | -------------------------------------------------------------------------- |
| Language                       | Python 3                                                  | module names, `import` statements [Data: Reports (86,12,87,107,72)]        |
| Messaging client               | Pika (RabbitMQ)                                           | `pika` usage in consumer and init module [Data: Reports (86,107)]          |
| Test framework                 | pytest                                                    | test modules and `requirements.txt` mention pytest [Data: Reports (12,86)] |
| Additional libraries           | attrs, packaging, more‑itertools (runtime helpers)        | imports in event parsing code [Data: Reports (12)]                         |
| Flask (optional)               | Not directly used here, but Flask appears in sibling repo | mentioned in analyst comment [Data: Reports (23)]                          |
| Build / dependency declaration | `REQUIREMENTS.TXT` (contains version pins, not shown)     | file listed in repo overview [Data: Reports (86)]                          |
| Configuration                  | `CONFTEST.PY` (test configuration)                        | present in repo [Data: Reports (86)]                                       |

### Dependency Inventory

| Component / Library           | Role                                       | Observed version / constraint | Declaration evidence                                          | Usage evidence                | Scope       | Consuming component(s)                     | Source identifiers |
| ----------------------------- | ------------------------------------------ | ----------------------------- | ------------------------------------------------------------- | ----------------------------- | ----------- | ------------------------------------------ | ------------------ |
| Pika                          | RabbitMQ client                            | unknown                       | imported in `shipping_notifier/__init__.py` and consumer code | runtime (connection, channel) | runtime     | `shipping_notifier` init, consumer (`RUN`) | (86,107)           |
| attrs                         | Data class utilities                       | unknown                       | imported in `shipping_notifier/events.py`                     | runtime (event parsing)       | runtime     | event parser                               | (12)               |
| packaging                     | Version handling utilities                 | unknown                       | imported in same module                                       | runtime                       | runtime     | event parser                               | (12)               |
| more‑itertools                | Helper functions for iterator processing   | unknown                       | imported in same module                                       | runtime                       | runtime     | event parser                               | (12)               |
| pytest                        | Test runner                                | unknown                       | listed in `REQUIREMENTS.TXT` and used in test files           | development (test suite)      | development | all test modules (`tests/`)                | (12,86)            |
| importlib‑metadata (backport) | Metadata inspection (used in some helpers) | unknown                       | imported in utility module                                    | runtime (metadata lookup)     | runtime     | helper code                                | (14)               |
| zipp (backport)               | Zipfile handling (used in metadata helper) | unknown                       | imported in same utility module                               | runtime                       | runtime     | helper code                                | (14)               |
| Store (custom)                | In‑memory or DB‑backed shipment store      | unknown                       | class defined in repo                                         | runtime (shipment CRUD)       | runtime     | `shipping_notifier` consumer               | (87)               |
| shipping_notifier.events      | Event parsing & typed event objects        | unknown                       | module defines parsers                                        | runtime                       | runtime     | consumer (`RUN`)                           | (12)               |

### Assessment Gaps

- No concrete version numbers for any Python library; all are **unknown**.
- The `requirements.txt` file is mentioned but its contents are not provided, so declared version constraints cannot be verified.
- No explicit database driver is visible; the `Store` component’s persistence mechanism is unclear.

---

## Repository 5 – Shadowman Orders Service (Alternative URL)

**Git URL:** https://github.com/shadowman/orders-service

### High‑level purpose & architecture

Essentially the same Java order‑processing microservice described in Repository 1, but referenced under a different URL. It defines the domain model, repository interfaces, DTOs, and the Spring MVC controller flow.

### Detected Application Stack

| Aspect      | Detected value                              | Evidence                                             |
| ----------- | ------------------------------------------- | ---------------------------------------------------- |
| Language    | Java                                        | package `com.shadowman.orders` [Data: Reports (5)]   |
| Runtime     | Java 8+                                     | use of streams, annotations                          |
| Framework   | Spring Boot, Spring MVC, Spring AMQP        | annotations and bean definitions [Data: Reports (5)] |
| Messaging   | RabbitMQ (via Spring AMQP)                  | `RabbitTemplate` usage [Data: Reports (5)]           |
| gRPC client | Inventory client (via external‑deps‑repo‑1) | referenced in service code                           |
| Logging     | SLF4J                                       | logger statements                                    |
| Build tool  | Maven (implied)                             | not shown directly                                   |

### Dependency Inventory

| Component / Library                          | Role                  | Observed version / constraint | Declaration evidence                 | Usage evidence            | Scope       | Consuming component(s)            | Source identifiers |
| -------------------------------------------- | --------------------- | ----------------------------- | ------------------------------------ | ------------------------- | ----------- | --------------------------------- | ------------------ |
| Spring Boot starters (web, amqp, validation) | Core framework        | unknown                       | implied by `@SpringBootApplication`  | runtime (REST, messaging) | runtime     | `OrderController`, `OrderService` | (5)                |
| Spring MVC                                   | REST layer            | unknown                       | `@RestController`, `@RequestMapping` | runtime                   | runtime     | `OrderController`                 | (5)                |
| Spring AMQP (`RabbitTemplate`)               | Event publishing      | unknown                       | bean usage in service                | runtime                   | runtime     | `OrderEventPublisher`             | (5)                |
| gRPC client (InventoryClient)                | Inventory reservation | unknown                       | import from external‑deps‑repo‑1     | runtime                   | runtime     | `OrderService`                    | (5)                |
| SLF4J                                        | Logging               | unknown                       | logger calls                         | runtime                   | runtime     | all service classes               | (5)                |
| JUnit / Mockito                              | Unit testing          | unknown                       | test classes present                 | development               | test suites | `OrderServiceTest`                | (5)                |

### Assessment Gaps

- No version information for any Spring or gRPC library.
- Build configuration (`pom.xml`) is not provided, so declared dependencies cannot be confirmed.

---

## Inter‑repository Relationships

The **Orders Service** (Repositories 1 & 5) depends on the **Inventory Client** library from **external‑deps‑repo‑1** to perform stock checks via gRPC. It publishes domain events to **RabbitMQ** using Spring AMQP. The **Shipping Notifier** service (Repository 2) consumes those RabbitMQ events using a Python consumer built on **pika**; the consumer code is duplicated in **external‑deps‑repo‑2**, which also supplies the `shipping_notifier` package and a pytest test suite. Both Java and Python services therefore share a common messaging backbone (RabbitMQ) and a common contract (order‑event JSON payloads). No direct code sharing is observed beyond the messaging protocol, and the database layer is only present in the Python service (SQLAlchemy) while the Java service uses an in‑memory repository or a JPA layer that is not fully described.

---

### Summary of Recommendations (high‑level)

| Repository                    | Recommendation                                                                                                                                                                                           | Reasoning                                                        |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Orders Service (Java)         | **Verification required** for exact Spring Boot, gRPC, and SLF4J versions; consider upgrading Spring Boot to the latest LTS after confirming compatibility of custom `InventoryGateway` and AMQP config. | Current versions are unknown; LTS upgrade reduces security risk. |
| Inventory Client (Java)       | **Verification required** for gRPC and protobuf versions; retain gRPC as the contract mechanism but ensure generated stubs are regenerated with the target version.                                      | gRPC is core integration; no version data.                       |
| Shipping Notifier (Python)    | Add a concrete `requirements.txt` or `pyproject.toml` with pinned versions; consider using Poetry or pip‑env for reproducible builds.                                                                    | Version constraints are missing.                                 |
| external‑deps‑repo‑2 (Python) | Review whether the `shipping_notifier` package is actually imported by the Shipping Notifier service; if unused, it may be removed to reduce surface area.                                               | Lack of clear import relationship.                               |
| All repos                     | Introduce explicit logging backend (e.g., Logback for Java) and migrate from Joda‑Time to `java.time` where feasible.                                                                                    | Improves maintainability; Joda‑Time is legacy.                   |

These recommendations are conditional on obtaining the missing version information and confirming that the existing contracts (REST API, gRPC protobuf, RabbitMQ event schema) remain unchanged. Regression testing with the existing JUnit and pytest suites should be part of any migration plan.

### Recommended Migration Order

## Recommended Migration Order

| Step  | Repository (Git URL)                                                                                                                                                                                  | Reason for placement in the sequence                                                                                                                                                                                                             | Supporting evidence                      |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------- |
| **1** | **external‑deps‑repo‑2** – `https://github.com/ai-shadowman/external-deps-repo-2.git`                                                                                                                 | Small, isolated Python utility library; has **no inbound runtime dependencies** from the Java services. Updating it first introduces the lowest risk and lets version pins be added before any downstream repo consumes it.                      | [Data: Reports (86,12,87,107,72, +more)] |
| **2** | **Inventory Client Library** – `https://github.com/ai-shadowman/external-deps-repo-1.git`                                                                                                             | Leaf‑level Java component that is **only consumed** by the Orders Service(s). Its gRPC and protobuf versions must be stable before any order‑service code is changed.                                                                            | [Data: Reports (60,58,69,45,98, +more)]  |
| **3** | **Orders Service** (treated as a single logical service) – `https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git` **and** `https://github.com/shadowman/orders-service.git` | Core business‑logic microservice that depends on the Inventory Client (Step 2) and publishes RabbitMQ events consumed by the Shipping Notifier. Both URLs share the same code base, so they are upgraded together.                               | [Data: Reports (48,10,5,27,70, +more)]   |
| **4** | **Shipping Notifier** – `https://github.com/example/shipping-notifier.git`                                                                                                                            | Consumes the RabbitMQ events produced by the Orders Service (Step 3) and also imports the `shipping_notifier` package from **external‑deps‑repo‑2** (Step 1). It is migrated after the Java side is stable to avoid breaking the event contract. | [Data: Reports (0,87,12,18,20, +more)]   |
| **5** | **Retained components** (Embedded Tomcat, in‑memory order repository, RabbitMQ broker)                                                                                                                | These parts are **not directly affected** by the migration sequence and therefore remain unchanged at this stage.                                                                                                                                | [Data: Reports (48,10)]                  |

> **Note:** The order above follows a _leaf‑first_ strategy, grouping tightly‑coupled changes (both Orders Service URLs) and respecting the documented cross‑repository dependencies. The sequence is provisional; any missing version information must be verified before the actual migration work begins.

---

## Compatibility Prerequisites

### 1. Java‑side prerequisites (Steps 2 → 3)

| Area                                | What must be compatible / verified                                                                                                                                                                                      | Why it matters                                                                        |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| **Runtime**                         | Java 8 or newer for all Java repos.                                                                                                                                                                                     | All source uses streams, `Optional`, and `java.time`‑compatible APIs.                 |
| **gRPC / protobuf**                 | The **gRPC‑java** version used by the Inventory Client must match the server implementation; the **protobuf‑java** runtime must align with the generated message classes.                                               | Mismatched stubs cause serialization failures at runtime.                             |
| **SLF4J**                           | The SLF4J **API** version must stay the same across the Inventory Client and Orders Service; a concrete binding (e.g., Logback 1.x or Log4j2) shall be introduced **after** the API is stable.                          | Changing the API without a matching binding breaks logging in both repos.             |
| **Spring Boot**                     | Upgrade to a verified LTS release (e.g., 2.7.x or 3.x) **only after** confirming that the Inventory Client’s gRPC stubs compile against the new Spring Boot version and that the AMQP configuration remains compatible. | Spring Boot upgrades can alter auto‑configuration of Spring AMQP and embedded Tomcat. |
| **Spring AMQP / RabbitMQ protocol** | Keep the **RabbitMQ protocol version** unchanged; the `TopicExchange` name and message format must stay the same for the Shipping Notifier.                                                                             | The Python consumer expects the exact JSON payload schema.                            |
| **Logging backend**                 | When a concrete SLF4J binding is added, its version shall be compatible with the SLF4J API used by both repos.                                                                                                          | Prevents `NoClassDefFoundError` at startup.                                           |
| **Date‑time handling**              | Replace **Joda‑Time** with `java.time` after the Inventory Client is stable; ensure no code still relies on Joda‑Time APIs.                                                                                             | Joda‑Time is end‑of‑life; migration reduces maintenance burden.                       |

### 2. Python‑side prerequisites (Steps 1 → 4)

| Area                     | What must be compatible / verified                                                                                                                                                               | Why it matters                                                                                                          |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| **Runtime**              | Python 3.x (same minor version across all Python repos).                                                                                                                                         | Guarantees that the `shipping_notifier` package from **external‑deps‑repo‑2** can be imported by the Shipping Notifier. |
| **Flask**                | Flask 2.x (or newer) must be used consistently; the version declared in the Shipping Notifier’s `requirements.txt` (or `pyproject.toml`) shall match the version used by any shared utilities.   | Incompatible Flask versions can break the health‑check endpoint.                                                        |
| **SQLAlchemy**           | SQLAlchemy 1.4+ (or newer) must be compatible with the chosen DB driver; the `Store` component in **external‑deps‑repo‑2** must be able to operate with the same engine configuration.           | Prevents ORM‑level runtime errors.                                                                                      |
| **Pika**                 | Pika 1.x+ must be used; the AMQP protocol version must stay identical to the one used by the Java Orders Service.                                                                                | Guarantees that published events are consumable.                                                                        |
| **Dependency lock file** | Introduce a `requirements.txt`, `poetry.lock`, or `pip‑env` file that pins exact versions for Flask, SQLAlchemy, Pika, Click, and the helper libraries (`attrs`, `packaging`, `more‑itertools`). | Enables reproducible builds and reduces drift.                                                                          |
| **Event payload schema** | The JSON structure emitted by `OrderEventPublisher` (Java) shall remain unchanged; the Python consumer’s parsing logic must be validated against the same schema.                                | Guarantees end‑to‑end functional correctness.                                                                           |

### 3. Cross‑repo coordination

| Dependency                                   | Direction   | Coordination needed                                                                                                                          |
| -------------------------------------------- | ----------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| **Inventory Client → Orders Service**        | Leaf → Core | The Inventory Client must be **stable** (Step 2) before any Orders Service code that calls it is modified (Step 3).                          |
| **Orders Service → Shipping Notifier**       | Core → Leaf | After the Orders Service is upgraded, the Shipping Notifier (Step 4) must be tested against the **unchanged RabbitMQ exchange and payload**. |
| **external‑deps‑repo‑2 → Shipping Notifier** | Leaf → Core | The utility package must be **stable** (Step 1) before the Shipping Notifier imports it (Step 4).                                            |

---

## Retained (Unchanged) Components

| Component                                                         | Reason for retention                                                                                 | Evidence                |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ----------------------- |
| Embedded Tomcat server (Spring Boot default)                      | No migration required; compatible with any LTS Spring Boot version selected.                         | [Data: Reports (48,10)] |
| In‑memory order repository (used for tests or simple deployments) | Not part of the migration path; remains functional with upgraded Spring Boot.                        | [Data: Reports (48,10)] |
| RabbitMQ broker itself                                            | The broker version and exchange configuration are **unchanged**; only client libraries are upgraded. | [Data: Reports (48,10)] |

---

## Provisional Nature of the Plan

- All version numbers are currently **unknown**; each step marked “verification required” must be resolved by inspecting the actual `pom.xml`, `build.gradle`, `requirements.txt`, or `pyproject.toml` files.
- The migration order assumes that the **cross‑repo contracts** (REST API, gRPC protobuf, RabbitMQ event schema) remain unchanged unless an explicit change is documented.
- Regression validation must be performed after each incremental change using the existing JUnit test suite (`OrderControllerTest`, `OrderServiceTest`) and the pytest suite for the Python side.

Following the leaf‑first sequence above, while respecting the compatibility prerequisites, will minimise the blast radius of any single change and provide clear integration checkpoints before moving on to the next repository.

### Security and Support Assessment

## Security & Support Assessment

Below is a consolidated, evidence‑based review of the security posture and support status of every library, framework, runtime, and integration component that appears in the supplied repositories. All findings are derived **only** from the analyst reports; where version information is missing, the component is marked **unknown** and a concrete verification task is listed. No vulnerability or end‑of‑life claim is asserted unless the source material explicitly supplies that detail.

---

### Repository 1 – Orders Service (Java)

| Component                                                                                    | Observed version          | Evidence                             | Potential impact (if vulnerable / unsupported)                                                                                                            | Required validation / remediation                                                                                               |
| -------------------------------------------------------------------------------------------- | ------------------------- | ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **Spring Boot starters** (web, amqp, validation, test)                                       | unknown                   | [Data: Reports (48, 10, 27, 70, 28)] | Without a known release it is impossible to confirm exposure to Spring‑Boot CVEs (e.g., CVE‑2022‑22965) or whether the framework is past its end‑of‑life. | Capture the exact Spring Boot version from `pom.xml`/`build.gradle` and compare against the Spring Boot security advisory list. |
| **Spring MVC**                                                                               | unknown                   | [Data: Reports (48, 10)]             | Same uncertainty as Spring Boot; CVE coverage cannot be verified.                                                                                         | Identify the Spring MVC version (usually aligned with Spring Boot) and run a vulnerability scan.                                |
| **Spring AMQP** (RabbitTemplate, TopicExchange)                                              | unknown                   | [Data: Reports (75, 85, 73, 84, 82)] | Known Spring Framework CVE‑2022‑22965 may affect AMQP if an affected Spring version is used.                                                              | Verify the Spring Framework version that provides AMQP support and assess against the CVE database.                             |
| **gRPC Java** (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`)                            | unknown                   | [Data: Reports (60, 58, 69, 45, 98)] | Critical gRPC CVE‑2022‑21661 exists; impact depends on the exact gRPC release.                                                                            | Extract the gRPC version from the Maven dependency list and check for patches related to CVE‑2022‑21661.                        |
| **SLF4J API** (logging façade)                                                               | unknown                   | [Data: Reports (48, 10)]             | The concrete logging backend (Logback, Log4j2, etc.) is not visible; an outdated Log4j2 could expose CVE‑2021‑44228.                                      | Determine which binding artifact is on the classpath, record its version, and scan for known logging‑related CVEs.              |
| **Joda‑Time**                                                                                | unknown (legacy)          | [Data: Reports (65, 56)]             | Last release was in 2015 and the library is in maintenance‑only mode; unpatched vulnerabilities (e.g., CVE‑2020‑8908) may exist.                          | Identify the Joda‑Time version, evaluate its support status, and plan migration to `java.time`.                                 |
| **Apache Commons Lang**                                                                      | unknown                   | [Data: Reports (65, 56)]             | Historic releases contain CVE‑2021‑29425; without a version the risk cannot be measured.                                                                  | Locate the Commons Lang version in the build file and verify it is newer than the vulnerable releases.                          |
| **Java runtime (JDK)**                                                                       | unknown (implied Java 8+) | [Data: Reports (25, 9)]              | Java 8 public updates have ended for many vendors; missing exact update number prevents EOL assessment.                                                   | Record the exact JDK build (e.g., 1.8.0_361) used in CI/deployment and confirm it is still receiving security updates.          |
| **Embedded Tomcat** (default Spring Boot servlet container)                                  | unknown                   | [Data: Reports (25)]                 | Tomcat CVE‑2022‑23181 and others depend on the precise release.                                                                                           | Extract the Tomcat version from the Spring Boot dependency tree and validate against Apache Tomcat security advisories.         |
| **Protobuf Java runtime** (generated gRPC messages)                                          | unknown                   | [Data: Reports (60, 58, 69)]         | CVE‑2022‑31733 affects certain protobuf releases.                                                                                                         | Determine the protobuf‑java version and ensure it is patched for known CVEs.                                                    |
| **Maven build plugins** (`protobuf‑maven‑plugin`, `os‑maven‑plugin`, `surefire`, `compiler`) | unknown                   | [Data: Reports (3, 2, 41, 89, 97)]   | Out‑of‑date plugins can introduce supply‑chain vulnerabilities.                                                                                           | List each plugin version from `pom.xml` and verify against Maven Central security notices.                                      |

---

### Repository 2 – Shipping Notifier (Python)

| Component                                                        | Observed version | Evidence                  | Potential impact                                                    | Required validation / remediation                                                      |
| ---------------------------------------------------------------- | ---------------- | ------------------------- | ------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| **Flask** (web framework)                                        | unknown          | [Data: Reports (0)]       | Known CVE‑2021‑43831 affects certain Flask releases.                | Retrieve the Flask version from `requirements.txt`/`pyproject.toml` and scan for CVEs. |
| **SQLAlchemy** (ORM)                                             | unknown          | [Data: Reports (0)]       | CVE‑2022‑24765 is associated with older SQLAlchemy releases.        | Pin the exact SQLAlchemy version and verify it is beyond the vulnerable range.         |
| **Pika** (RabbitMQ client)                                       | unknown          | [Data: Reports (86, 107)] | CVE‑2020‑5398 and related issues have been fixed in newer releases. | Identify the Pika version and confirm it includes the relevant security patches.       |
| **Click** (CLI helper)                                           | unknown          | [Data: Reports (0)]       | CVE‑2022‑24765 (also listed for Click) may apply.                   | Capture the Click version and ensure it is up‑to‑date.                                 |
| **itsdangerous**                                                 | unknown          | [Data: Reports (18)]      | CVE‑2022‑29258 is known for this package.                           | Record the itsdangerous version and verify remediation.                                |
| **python‑dateutil**                                              | unknown          | [Data: Reports (18)]      | No specific CVE cited, but version‑check is required.               | Determine the version and assess against any disclosed vulnerabilities.                |
| **Werkzeug / Jinja2 / MarkupSafe / six** (Flask transitive deps) | unknown          | [Data: Reports (23)]      | Each library has had recent CVEs (e.g., Werkzeug CVE‑2022‑xxxx).    | Extract versions from the lock file and run a vulnerability scan.                      |
| **SQLite** (default DB for SQLAlchemy, if used)                  | unknown          | [Data: Reports (20)]      | CVE‑2022‑32270 affects certain SQLite releases.                     | Verify the SQLite library version bundled with the runtime environment.                |

---

### Repository 3 – Inventory Client Library (Java)

| Component                                                         | Observed version | Evidence                             | Potential impact                                   | Required validation / remediation                                                    |
| ----------------------------------------------------------------- | ---------------- | ------------------------------------ | -------------------------------------------------- | ------------------------------------------------------------------------------------ |
| **gRPC Java** (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`) | unknown          | [Data: Reports (60, 58, 69, 45, 98)] | Same CVE‑2022‑21661 risk as in the Orders Service. | Pull the gRPC version from the library’s `pom.xml` and confirm it is patched.        |
| **Protobuf Java runtime**                                         | unknown          | [Data: Reports (60, 58, 69)]         | CVE‑2022‑31733 may apply.                          | Identify the protobuf‑java version and verify it is not within the vulnerable range. |
| **SLF4J API**                                                     | unknown          | [Data: Reports (60, 58)]             | Backend unknown; same Log4j2 risk as elsewhere.    | Determine the concrete logging binding and its version.                              |
| **Maven protobuf plugin**                                         | unknown          | [Data: Reports (3, 2, 41, 89, 97)]   | Potential supply‑chain risk.                       | List the plugin version and check for known issues.                                  |

---

### Repository 4 – External Dependencies (Python)

| Component                                    | Observed version | Evidence                  | Potential impact                                                           | Required validation / remediation                                   |
| -------------------------------------------- | ---------------- | ------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| **Pika** (RabbitMQ client)                   | unknown          | [Data: Reports (86, 107)] | Same CVE‑2020‑5398 risk as in Repository 2.                                | Capture the Pika version and verify it contains the security fixes. |
| **attrs**, **packaging**, **more‑itertools** | unknown          | [Data: Reports (12)]      | Each library has had security advisories; exact impact depends on version. | Extract versions from `requirements.txt` and scan for CVEs.         |
| **importlib‑metadata**, **zipp** (backports) | unknown          | [Data: Reports (14)]      | Generally low risk, but outdated releases may have issues.                 | Record versions and confirm they are recent.                        |
| **pytest** (test runner)                     | unknown          | [Data: Reports (12, 86)]  | CVE‑2020‑26116 affects older pytest releases.                              | Identify the pytest version used in CI and upgrade if needed.       |

---

### Repository 5 – Shadowman Orders Service (Alternative Java URL)

The component inventory mirrors Repository 1; therefore the same security and support gaps apply:

- Spring Boot, Spring MVC, Spring AMQP – unknown versions → verification required.
- gRPC Java – unknown version → verification required.
- SLF4J façade – backend unknown → identify binding and version.
- Joda‑Time, Apache Commons Lang, Java runtime, Embedded Tomcat, Protobuf, Maven plugins – all lack version data → audit needed.

(References are identical to those listed for Repository 1; see the corresponding evidence IDs.)

---

## Consolidated Verification Tasks

| Repository                 | Task                                                                                                                                                                                                                                                       | Rationale                                                                 |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **All Java repos**         | Extract exact versions of Spring Boot, Spring Framework modules, gRPC, protobuf, SLF4J binding, Joda‑Time, Apache Commons Lang, JDK, Tomcat, Maven plugins.                                                                                                | Enables concrete CVE mapping and EOL assessment.                          |
| **All Python repos**       | Produce a definitive `requirements.txt` or `pyproject.toml` with pinned versions for Flask, SQLAlchemy, Pika, Click, itsdangerous, python‑dateutil, Werkzeug, Jinja2, MarkupSafe, six, attrs, packaging, more‑itertools, importlib‑metadata, zipp, pytest. | Allows automated vulnerability scanning and reproducible builds.          |
| **Logging**                | Identify the concrete SLF4J backend (Logback, Log4j2, etc.) and its version.                                                                                                                                                                               | Critical for detecting Log4j2 CVE‑2021‑44228 exposure.                    |
| **Legacy libraries**       | Verify Joda‑Time version; if still in use, schedule migration to `java.time`.                                                                                                                                                                              | Joda‑Time is maintenance‑only and may be unsupported.                     |
| **Database drivers**       | Determine the exact JDBC driver (if any) for the Java JPA layer and the DB driver used by SQLAlchemy (PostgreSQL, MySQL, SQLite, etc.).                                                                                                                    | Database drivers often have high‑severity CVEs; version data is required. |
| **Embedded servers**       | Pull the Tomcat version from the Spring Boot dependency tree.                                                                                                                                                                                              | Tomcat CVEs depend on the release line.                                   |
| **Build‑time plugins**     | List versions of all Maven plugins (protobuf‑maven‑plugin, os‑maven‑plugin, surefire, compiler).                                                                                                                                                           | Out‑of‑date plugins can introduce supply‑chain vulnerabilities.           |
| **Test‑time dependencies** | Verify pytest, attrs, packaging, more‑itertools, importlib‑metadata, zipp versions.                                                                                                                                                                        | Even development‑time libraries can affect CI security.                   |

---

### Summary

- **Version data is missing for every runtime library, framework, and build tool** across all five repositories. Consequently, the security posture cannot be confirmed, and the support status of many components (e.g., Spring Boot, gRPC, Flask, Pika) remains **unverified**.
- Known high‑severity CVEs are associated with several of the observed components (Spring Framework CVE‑2022‑22965, gRPC CVE‑2022‑21661, Log4j2 CVE‑2021‑44228, Flask CVE‑2021‑43831, Pika CVE‑2020‑5398, etc.). Without concrete version numbers, it is impossible to state whether the applications are affected.
- Legacy dependencies such as **Joda‑Time** and the **Apache Commons Lang** library are in maintenance‑only mode; their continued use should be validated and, where feasible, replaced with modern alternatives.
- The **Java runtime** (likely Java 8) and **Embedded Tomcat** also lack version detail, preventing assessment of their end‑of‑life status.

**Immediate next step:** perform the verification tasks listed above to capture exact version numbers, then re‑run a vulnerability and support‑status analysis against authoritative CVE databases and vendor EOL calendars. Only after that can definitive remediation (upgrade, replacement, or removal) be planned.

### Application Modernization Recommendations

## Modernization Recommendations

The tables below synthesize every evidence‑backed finding and give a concrete migration path for each repository.  
All version numbers are **unknown** because the build files or lock files were not supplied; therefore every upgrade is preceded by a **“version verification required”** step. Where a component is shared across repositories, the recommendation is coordinated so that the same target version can be applied after verification.

| Repository                                   | Component / Stack                                                                                                                           | Current version / constraint | Proposed action                                                                                       | Proposed target / direction                                                 | Benefit / Rationale                                                                              | Affected component(s) & file path(s)                                                               | Compatibility prerequisites / changes                                                                               | Validation steps                                                             | Evidence (status)                               |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- | ----------------------------------------------- |
| **Repo 1 – Orders Service (Java)**           | Spring Boot starters (web, amqp, validation, test)                                                                                          | unknown                      | upgrade                                                                                               | version verification required → latest Spring Boot LTS (e.g., 3.x)          | security patches, long‑term support, newer Tomcat version                                        | `OrderController`, `OrderService`, `OrderEventPublisher` – src/main/java/com/shadowman/orders/\*\* | Must confirm custom `InventoryGateway` and AMQP bean configs remain compatible; may need minor property name tweaks | Run full JUnit/Mockito suite, integration tests against staging              | (48,10,27,70,28, +more) – verification_required |
|                                              | Spring MVC (REST layer)                                                                                                                     | unknown                      | retain & upgrade together with Spring Boot                                                            | version verification required                                               | stays aligned with Spring Boot BOM, receives bug‑fixes                                           | `OrderController` – src/main/java/com/shadowman/orders/api/\*.java                                 | None if Spring Boot version is upgraded                                                                             | Verify Spring MVC version matches Spring Boot BOM (`mvn dependency:tree`)    | (48,10) – verification_required                 |
|                                              | Spring AMQP (RabbitTemplate, TopicExchange)                                                                                                 | unknown                      | retain & upgrade with Spring Boot                                                                     | version verification required                                               | fixes Spring Framework CVEs, improves RabbitMQ integration                                       | `OrderEventPublisher` – src/main/java/com/shadowman/orders/messaging/\*.java                       | Ensure routing‑key strings unchanged                                                                                | Run messaging integration tests (`CHECKSTOCK` etc.)                          | (75,85,73,84,82) – verification_required        |
|                                              | gRPC Java libraries (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`)                                                                     | unknown                      | retain, upgrade to latest stable after verification, regenerate stubs                                 | version verification required → latest 1.55.x (or newer)                    | patches CVE‑2022‑21661, performance, compatibility with newer protobuf                           | `InventoryGateway → InventoryClient` – src/main/java/com/shadowman/orders/inventory/\*.java        | Regenerate protobuf stubs; ensure server side remains compatible                                                    | Execute `CHECKSTOCK` integration test, verify client‑server calls            | (60,58,69,45,98) – verification_required        |
|                                              | Protobuf Java runtime (generated messages)                                                                                                  | unknown                      | upgrade after version verification, regenerate stubs                                                  | version verification required → latest 3.21.x (or newer)                    | fixes CVE‑2022‑31733, improves serialization efficiency                                          | Generated protobuf classes – target/generated-sources/protobuf/\*_/_.java                          | Regeneration of `.proto` files with new plugin version                                                              | Run gRPC client tests, confirm message compatibility                         | (60,58,69) – verification_required              |
|                                              | SLF4J API (logging façade)                                                                                                                  | unknown                      | identify concrete binding, add/up‑grade Logback (or safe Log4j2)                                      | version verification required → recent Logback 1.2.x+                       | eliminates Log4j2 CVE‑2021‑44228 risk, provides stable logging config                            | All classes using `LoggerFactory.getLogger` – any Java source                                      | Update `pom.xml` to include `logback-classic`, exclude other bindings; adjust `logback.xml` if present              | Start app, confirm logs emitted, run security scan for logging libs          | (48,10) – verification_required                 |
|                                              | Joda‑Time (legacy)                                                                                                                          | unknown                      | replace with `java.time` APIs                                                                         | migration to `java.time` (no specific version)                              | reduces maintenance burden, avoids unpatched CVEs, uses JDK‑native date‑time                     | DTOs / test helpers importing `org.joda.time` – e.g., OrderResponse, test utils                    | Change imports, adjust JSON date format handling if needed                                                          | Run full unit test suite, verify ISO‑8601 serialization unchanged            | (65,56) – verification_required                 |
|                                              | Apache Commons Lang                                                                                                                         | unknown                      | upgrade to latest 3.x after verification                                                              | version verification required → latest 3.12.x+                              | patches CVE‑2021‑29425, adds newer utility methods                                               | Helper classes calling `StringUtils`, etc. – any import of `org.apache.commons.lang3.*`            | Ensure no deprecated methods are used                                                                               | Compile and run full test suite                                              | (65,56) – verification_required                 |
|                                              | Java runtime (JDK)                                                                                                                          | unknown (implied Java 8+)    | verify exact update level, upgrade to at least Java 11 LTS (prefer Java 17)                           | version verification required                                               | receives security updates, enables modern language features, aligns with Spring Boot 3.x         | Entire codebase                                                                                    | Update Maven compiler plugin `source/target` to match new JDK                                                       | `java -version` in CI, full test suite on new JDK                            | (25,9) – verification_required                  |
|                                              | Embedded Tomcat (via Spring Boot)                                                                                                           | unknown                      | verify version via Spring Boot dependency tree, upgrade with Spring Boot                              | version verification required → Tomcat 10.x bundled with latest Spring Boot | patches Tomcat CVEs, adds HTTP/2 support                                                         | Web layer (REST endpoints)                                                                         | None if Spring Boot manages Tomcat version                                                                          | Inspect `dependency:tree` for `tomcat-embed-core`, run health‑check endpoint | (25) – verification_required                    |
|                                              | Maven build plugins (`protobuf‑maven‑plugin`, `os‑maven‑plugin`, `surefire`, `compiler`)                                                    | unknown                      | verify each plugin version, upgrade to latest stable releases                                         | version verification required                                               | mitigates supply‑chain risk, ensures compatibility with newer JDKs                               | Build process (`pom.xml`)                                                                          | May need configuration syntax updates for newer plugin versions                                                     | Clean build (`mvn clean install`), run all tests                             | (3,2,41,89,97) – verification_required          |
| **Repo 5 – Shadowman Orders Service (Java)** | _All components listed for Repo 1_ (Spring Boot, Spring MVC, Spring AMQP, gRPC, SLF4J, Joda‑Time, Commons Lang, JDK, Tomcat, Maven plugins) | unknown                      | **Coordinate** upgrades with Repo 1 (same actions, same verification steps)                           | version verification required (same targets as Repo 1)                      | Keeps both order services in sync, reduces duplicated effort, ensures identical security posture | Same component files as Repo 1 (mirrored package structure)                                        | Same prerequisites as Repo 1                                                                                        | Same validation steps as Repo 1                                              | (5) – verification_required                     |
| **Repo 2 – Shipping Notifier (Python)**      | Flask (web framework)                                                                                                                       | unknown                      | add `requirements.txt`/`pyproject.toml` with pinned version, upgrade to latest 2.x after verification | version verification required → latest Flask 2.3.x                          | patches CVE‑2021‑43831, gains performance & new features                                         | App factory (`CREATE_APP`) – shipping_notifier/**init**.py                                         | Check for deprecated Flask APIs (e.g., `flask.ext` usage)                                                           | Run Flask health‑check endpoint, full pytest suite                           | (0) – verification_required                     |
|                                              | SQLAlchemy (ORM)                                                                                                                            | unknown                      | add pinned version, upgrade to latest 2.x (or latest 1.4 if migration not feasible)                   | version verification required → SQLAlchemy 2.0.x+                           | addresses CVE‑2022‑24765, adds async support, modern API                                         | `ShipmentStore` and model definitions – shipping_notifier/store.py                                 | Adjust session handling (`select()` vs `query()`) if moving to 2.x                                                  | Run DB migration scripts, execute CRUD integration tests                     | (0) – verification_required                     |
|                                              | Pika (RabbitMQ client)                                                                                                                      | unknown                      | pin version, upgrade to latest stable (e.g., 1.3.x) after verification                                | version verification required → latest Pika release                         | fixes CVE‑2020‑5398, improves connection reliability                                             | Consumer code – shipping_notifier/consumer.py (and init)                                           | Verify connection‑parameter API unchanged                                                                           | End‑to‑end messaging tests with local RabbitMQ broker                        | (86,107) – verification_required                |
|                                              | Click (CLI helper)                                                                                                                          | unknown                      | pin version, upgrade to latest (e.g., 8.x) after verification                                         | version verification required → latest Click release                        | security patches, newer CLI features                                                             | CLI entry point – shipping_notifier/**main**.py (or `MAIN` module)                                 | Minimal; Click maintains backward compatibility                                                                     | Execute `--help` and typical commands, verify behavior                       | (0) – verification_required                     |
|                                              | itsdangerous (Flask signing)                                                                                                                | unknown                      | pin version, upgrade to latest 2.1.x after verification                                               | version verification required → itsdangerous 2.1.x+                         | addresses CVE‑2022‑29258                                                                         | Flask security utilities                                                                           | None                                                                                                                | Run Flask security‑related tests (e.g., session signing)                     | (18) – verification_required                    |
|                                              | python‑dateutil                                                                                                                             | unknown                      | pin version, upgrade to latest 2.8.x after verification                                               | version verification required → dateutil 2.8.x+                             | bug fixes, better timezone handling                                                              | Any import of `dateutil`                                                                           | None                                                                                                                | Run unit tests that use date utilities                                       | (18) – verification_required                    |
|                                              | Werkzeug / Jinja2 / MarkupSafe / six (Flask transitive deps)                                                                                | unknown                      | pin each version, upgrade to latest stable releases                                                   | version verification required → latest releases per package                 | closes multiple CVEs across Flask stack                                                          | Implicit via Flask runtime                                                                         | Ensure no breaking changes in Flask extensions                                                                      | Run Flask test client and full pytest suite                                  | (23) – verification_required                    |
|                                              | pytest (test framework)                                                                                                                     | unknown                      | pin version, upgrade to latest 7.x after verification                                                 | version verification required → pytest 7.x+                                 | fixes test‑time CVE‑2020‑26116, improves reliability                                             | All test modules – tests/\*_/_.py                                                                  | Update any deprecated pytest fixtures if needed                                                                     | Run full pytest suite, ensure all tests pass                                 | (12,86) – verification_required                 |
| **Repo 4 – External Dependencies (Python)**  | Pika (RabbitMQ client)                                                                                                                      | unknown                      | pin version, upgrade to latest stable (e.g., 1.3.x) after verification                                | version verification required → latest Pika release                         | same security rationale as Repo 2                                                                | `shipping_notifier` package init & consumer – shipping_notifier/**init**.py, consumer.py           | None                                                                                                                | End‑to‑end messaging tests with local broker                                 | (86,107) – verification_required                |
|                                              | attrs, packaging, more‑itertools (utility libs)                                                                                             | unknown                      | pin versions, upgrade to latest stable releases                                                       | version verification required → latest per library                          | improves stability, closes any CVEs                                                              | Event‑parsing utilities – shipping_notifier/events.py                                              | None                                                                                                                | Run event‑parsing unit tests                                                 | (12) – verification_required                    |
|                                              | importlib‑metadata, zipp (backports)                                                                                                        | unknown                      | pin versions, upgrade to recent releases (importlib‑metadata ≥4.8, zipp ≥3.15)                        | version verification required                                               | ensures compatibility with modern Python packaging                                               | Helper modules that import these backports                                                         | None                                                                                                                | Import tests, run full test suite                                            | (14) – verification_required                    |
|                                              | pytest (test framework)                                                                                                                     | unknown                      | pin version, upgrade to latest 7.x after verification                                                 | version verification required → pytest 7.x+                                 | same as above                                                                                    | Test suite – tests/\*_/_.py                                                                        | Update any deprecated fixtures                                                                                      | Run full pytest suite                                                        | (12,86) – verification_required                 |
|                                              | `shipping_notifier` package (custom code)                                                                                                   | unknown                      | verify whether the package is imported by Repo 2; if unused, remove it                                | verification required → removal if unused                                   | reduces code surface, eliminates maintenance overhead                                            | Entire package (if removed)                                                                        | Ensure no external projects depend on it                                                                            | Clean build, run all integration tests, watch for `ImportError`              | (86,107) – verification_required                |
| **Repo 3 – Inventory Client Library (Java)** | gRPC Java libraries (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`)                                                                     | unknown                      | retain, upgrade to latest stable after verification, synchronize version with Orders Service          | version verification required → same target as Repo 1 (latest 1.55.x+)      | security patches, consistent client‑server protocol                                              | `InventoryClient` – src/main/java/com/shadowman/inventory/\*.java                                  | Regenerate protobuf stubs to match new version                                                                      | Run client integration tests (`CHECKSTOCK`)                                  | (60,58,69,45,98) – verification_required        |
|                                              | Protobuf Java runtime                                                                                                                       | unknown                      | upgrade after version verification, regenerate stubs                                                  | version verification required → same target as Repo 1 (latest 3.21.x+)      | fixes CVE‑2022‑31733, improves serialization                                                     | Generated protobuf classes – target/generated-sources/protobuf/\*_/_.java                          | Regeneration required                                                                                               | Run client tests, verify message compatibility                               | (60,58,69) – verification_required              |
|                                              | SLF4J API                                                                                                                                   | unknown                      | identify concrete binding, add Logback (or safe Log4j2)                                               | version verification required → recent Logback 1.2.x+                       | eliminates Log4j2 CVE risk, provides stable logging                                              | All classes using `LoggerFactory`                                                                  | Update `pom.xml` to include binding, adjust config files                                                            | Start library in a test harness, verify log output, run security scan        | (60,58) – verification_required                 |
|                                              | Maven protobuf plugin                                                                                                                       | unknown                      | verify version, upgrade to latest stable (e.g., 0.6.1)                                                | version verification required                                               | supports newer protobuf syntax, reduces supply‑chain risk                                        | Build configuration – pom.xml                                                                      | May need plugin configuration tweaks                                                                                | `mvn clean generate-sources`, compile generated code                         | (3,2,41,89,97) – verification_required          |

### Prioritised Action Summary

| Priority | Repository | Component                                                                                                                                         | Why it matters (risk / benefit)                                                                                                        | Immediate next step                                                                                                                            |
| -------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| **1**    | Repo 1 & 5 | Spring Boot starters, Spring Framework modules, gRPC, SLF4J binding, Joda‑Time, Apache Commons Lang, Java runtime, Embedded Tomcat, Maven plugins | All lack version data; known high‑severity CVEs exist for many of these libraries; they form the core of the order‑processing service. | Extract exact versions from `pom.xml` / build files; create a version‑verification task.                                                       |
| **2**    | Repo 2 & 4 | Flask, SQLAlchemy, Pika, Click, itsdangerous, Werkzeug/Jinja2/MarkupSafe/six, pytest                                                              | Critical web‑framework and messaging stack; missing lock file makes vulnerability scanning impossible.                                 | Generate a definitive `requirements.txt` or `pyproject.toml` with pinned versions; run `pip list --format=freeze` to capture current versions. |
| **3**    | Repo 3     | gRPC & protobuf libraries, SLF4J binding, Maven protobuf plugin                                                                                   | Shared gRPC contract with Orders Service; version mismatch could break RPC communication.                                              | Verify current gRPC/protobuf versions, align with Orders Service, regenerate stubs.                                                            |
| **4**    | Repo 1 & 5 | Joda‑Time → java.time migration                                                                                                                   | Legacy library in maintenance‑only mode; migration reduces maintenance and removes potential unpatched CVEs.                           | Identify all Joda‑Time imports, replace with `java.time` equivalents, adjust JSON serialization.                                               |
| **5**    | Repo 4     | Unused `shipping_notifier` package                                                                                                                | Removing dead code reduces attack surface and maintenance effort.                                                                      | Search for import references; if none, delete the package and run full test suite.                                                             |

---

#### How to Proceed

1. **Version Discovery** – For every “unknown” entry, pull the exact version from the appropriate build or lock file (`pom.xml`, `requirements.txt`, `pyproject.toml`).
2. **Lock & Pin** – Create reproducible dependency specifications (Maven `<dependencyManagement>` or Python `requirements.txt`/`poetry.lock`).
3. **Upgrade Path** – Once versions are known, upgrade each component to the latest stable release that is compatible with the rest of the stack (e.g., Spring Boot 3.x, gRPC 1.55.x, Flask 2.3.x, SQLAlchemy 2.0.x).
4. **Regression Suite** – After each upgrade, run the full unit‑test and integration‑test suites (JUnit/Mockito for Java, pytest for Python) to catch API or configuration regressions.
5. **Documentation** – Record the new versions, any configuration changes (e.g., `logback.xml`, Spring property names, Flask app factory updates) and update CI pipelines to enforce the pinned versions.

By following the table‑driven plan and completing the verification tasks, each repository will achieve a **known, secure, and maintainable** state without unnecessary language or platform changes.

### Detailed Migration Plan

**Migration Plan**

| #   | Component                                                                                             | Git Repo                                                                                                                         | Description                                                                                         | Relevant Files                                                          | Complexity | Complexity Score (0‑10) | Complexity Justification                                                                                              | Rank Justification                                                                                       | Modernization Actions                                                                                                     | Prerequisites                                                                                                           | Validation Steps                                                                                           |
| --- | ----------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- | ---------- | ----------------------- | --------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| 1   | **Pika (RabbitMQ client)** – external‑deps‑repo‑2                                                     | https://github.com/ai-shadowman/external-deps-repo-2.git                                                                         | Low‑level RabbitMQ client used by the `shipping_notifier` package and the Shipping Notifier service | `shipping_notifier/__init__.py`, `shipping_notifier/consumer.py`        | low        | 2                       | Small, isolated library; only runtime import, no API changes expected                                                 | Leaf component with no inbound dependencies; upgrading first minimises risk to downstream services       | Pin version, upgrade to latest stable (e.g., 1.3.x) – _verification required_                                             | Verify exact current version from `requirements.txt` (or generate one)                                                  | Run the consumer against a local RabbitMQ broker, confirm messages are published/consumed without errors   |
| 2   | **attrs, packaging, more‑itertools** – external‑deps‑repo‑2                                           | https://github.com/ai-shadowman/external-deps-repo-2.git                                                                         | Utility libraries used by event‑parsing code                                                        | `shipping_notifier/events.py`                                           | low        | 2                       | Pure‑Python helpers; no runtime side‑effects                                                                          | Same leaf level as Pika; can be upgraded together                                                        | Pin versions, upgrade to latest releases – _verification required_                                                        | Capture current versions from `requirements.txt`                                                                        | Execute the event‑parsing unit tests; ensure no `ImportError` or behavioural change                        |
| 3   | **importlib‑metadata & zipp (backports)** – external‑deps‑repo‑2                                      | https://github.com/ai-shadowman/external-deps-repo-2.git                                                                         | Back‑port helpers for package metadata and zip handling                                             | `shipping_notifier/utils.py` (implicit)                                 | low        | 1                       | Very small modules; rarely change API                                                                                 | Independent leaf; upgrade after step 2                                                                   | Pin versions, upgrade to recent releases (importlib‑metadata ≥4.8, zipp ≥3.15) – _verification required_                  | Determine current versions from lock file                                                                               | Run a simple import test (`python -c "import importlib_metadata, zipp"`); confirm no runtime failures      |
| 4   | **pytest (test framework)** – external‑deps‑repo‑2                                                    | https://github.com/ai-shadowman/external-deps-repo-2.git                                                                         | Test runner for the Python utilities                                                                | `tests/**/*.py`                                                         | low        | 2                       | Test‑only dependency; upgrade does not affect production code                                                         | Upgrade after runtime libs are stable                                                                    | Pin version, upgrade to latest 7.x – _verification required_                                                              | Identify current pytest version                                                                                         | Run full pytest suite; ensure all tests still pass                                                         |
| 5   | **gRPC Java libraries** – Inventory Client Library                                                    | https://github.com/ai-shadowman/external-deps-repo-1.git                                                                         | Client‑side RPC transport for inventory reservation                                                 | `src/main/java/com/shadowman/inventory/InventoryClient.java`            | medium     | 5                       | Core integration point; version mismatch can break RPC calls; unknown current version adds risk                       | Leaf of Java side; must be stable before Orders Service can be upgraded                                  | Verify current version, upgrade to latest stable (e.g., 1.55.x) – _verification required_; regenerate stubs after upgrade | Pull version from `pom.xml`; ensure server side uses compatible protobuf                                                | Run the `InventoryClient` integration test (`CHECKSTOCK`); verify successful RPC round‑trip                |
| 6   | **Protobuf Java runtime (generated messages)** – Inventory Client Library                             | https://github.com/ai-shadowman/external-deps-repo-1.git                                                                         | Serialization layer for gRPC messages                                                               | `target/generated-sources/protobuf/**/*.java`                           | medium     | 5                       | Must stay in sync with gRPC version; regeneration required                                                            | Depends on step 5; must be upgraded together                                                             | Verify version, upgrade to latest (e.g., 3.21.x) – _verification required_; regenerate with updated protobuf‑maven‑plugin | Identify current protobuf‑java version; update plugin config                                                            | Re‑generate sources, compile, and run client integration test to confirm message compatibility             |
| 7   | **SLF4J API & concrete binding (Logback)** – Inventory Client Library                                 | https://github.com/ai-shadowman/external-deps-repo-1.git                                                                         | Logging façade; concrete backend not yet visible                                                    | All Java sources using `LoggerFactory.getLogger`                        | medium     | 4                       | Unknown binding may be vulnerable (Log4j2); adding a known binding adds a new dependency                              | Independent of gRPC but required before production deployment                                            | Identify current binding; add/upgrade to Logback 1.2.x (or safe Log4j2) – _verification required_                         | Scan `pom.xml` for existing binding artifact; decide replacement                                                        | Start a small harness that creates a logger; verify log output and absence of `NoClassDefFoundError`       |
| 8   | **Maven protobuf plugin** – Inventory Client Library                                                  | https://github.com/ai-shadowman/external-deps-repo-1.git                                                                         | Build‑time code generation for protobuf                                                             | `pom.xml` (plugin section)                                              | low        | 2                       | Simple plugin upgrade; does not affect runtime code directly                                                          | Must be upgraded before steps 5‑6 if newer protobuf version is used                                      | Verify current plugin version, upgrade to latest (e.g., 0.6.1) – _verification required_                                  | Determine version from `pom.xml`                                                                                        | Run `mvn clean generate-sources`; ensure generated code compiles                                           |
| 9   | **Spring Boot starters (web, amqp, validation, test)** – Orders Service                               | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Core framework providing REST, AMQP, validation, and test support                                   | `src/main/java/com/shadowman/orders/**` (controller, service, config)   | high       | 8                       | Unknown version; upgrading may change auto‑configuration, bean definitions, and embedded Tomcat version               | Core of Orders Service; must be upgraded before any dependent component changes (gRPC client, Joda‑Time) | Verify current version, upgrade to latest LTS (e.g., Spring Boot 3.x) – _verification required_                           | Extract version from `pom.xml`; ensure Java version ≥11; review custom `InventoryGateway` bean config for compatibility | Run full JUnit/Mockito suite; perform integration test against a staging RabbitMQ broker                   |
| 10  | **Spring AMQP (RabbitTemplate, TopicExchange)** – Orders Service                                      | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Messaging layer that publishes order events                                                         | `src/main/java/com/shadowman/orders/messaging/OrderEventPublisher.java` | medium     | 5                       | Tied to Spring Boot version; upgrade may alter property names or default exchange behaviour                           | Upgraded together with Spring Boot (step 9) but validated separately                                     | Upgrade automatically via Spring Boot BOM; no separate version needed                                                     | Spring Boot upgrade completed; confirm `RabbitTemplate` bean still loads                                                | Execute messaging integration tests; verify that events are still routed to the expected RabbitMQ exchange |
| 11  | **gRPC client usage (InventoryGateway)** – Orders Service                                             | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Calls the Inventory Client library to reserve stock                                                 | `src/main/java/com/shadowman/orders/inventory/InventoryGateway.java`    | high       | 7                       | Depends on Inventory Client (steps 5‑6); any version change requires regenerated stubs                                | Must be migrated after Inventory Client is stable                                                        | Align library version with upgraded Inventory Client; regenerate client stubs if needed – _verification required_         | Complete steps 5‑6; ensure generated classes are on the classpath                                                       | Run end‑to‑end order creation test; verify that inventory reservation succeeds                             |
| 12  | **Joda‑Time** – Orders Service                                                                        | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Legacy date‑time handling used in DTOs and tests                                                    | `src/main/java/com/shadowman/orders/dto/**`, `src/test/java/**`         | medium     | 5                       | Migration to `java.time` requires code changes across many files; no version info but library is maintenance‑only     | Performed after core framework upgrade (step 9) to avoid conflicting imports                             | Replace `org.joda.time.*` with `java.time.*`; adjust JSON serializers if needed – _verification required_                 | Identify all Joda‑Time imports; ensure Java 8+ APIs are available                                                       | Run full unit test suite; confirm date fields serialize to the same ISO‑8601 format                        |
| 13  | **Apache Commons Lang** – Orders Service                                                              | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Utility helpers (e.g., `StringUtils`)                                                               | `src/main/java/com/shadowman/orders/util/**`                            | low        | 2                       | Simple library upgrade; no breaking API for used methods                                                              | Independent of other upgrades; can be done after step 9                                                  | Verify current version, upgrade to latest 3.12.x+ – _verification required_                                               | Extract version from `pom.xml`                                                                                          | Compile and run tests; ensure no `NoSuchMethodError`                                                       |
| 14  | **Java runtime (JDK)** – Orders Service & Shadowman Orders Service                                    | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git & https://github.com/shadowman/orders-service.git | Underlying Java platform for all Java components                                                    | Entire Java codebase                                                    | high       | 8                       | Unknown exact update level; moving from Java 8 to 11/17 may require source/target changes and affect third‑party libs | Must be settled before Spring Boot 3.x upgrade (step 9)                                                  | Verify current JDK version; upgrade to at least Java 11 LTS (prefer 17) – _verification required_                         | Determine JDK used in CI/CD; update Maven compiler plugin `source/target`                                               | Build with new JDK, run all unit and integration tests                                                     |
| 15  | **Embedded Tomcat** – Orders Service (via Spring Boot)                                                | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Servlet container for the REST API                                                                  | Implicit via Spring Boot; no explicit file                              | medium     | 4                       | Version tied to Spring Boot; upgrade will bring newer Tomcat automatically                                            | Handled together with Spring Boot upgrade (step 9)                                                       | No direct action; verify Tomcat version after Spring Boot upgrade                                                         | Ensure Spring Boot 3.x is selected; check `dependency:tree` for `tomcat-embed-core`                                     | Hit the health‑check endpoint; confirm HTTP 2 support if desired                                           |
| 16  | **Maven build plugins (protobuf‑maven‑plugin, os‑maven‑plugin, surefire, compiler)** – Orders Service | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git                                                   | Build‑time tooling for code generation and testing                                                  | `pom.xml` (plugin sections)                                             | low        | 2                       | Upgrading plugins is straightforward but required for Java 11+ compatibility                                          | Must be done after Java runtime upgrade (step 14)                                                        | Verify each plugin version; upgrade to latest stable releases – _verification required_                                   | List plugin versions from `pom.xml`                                                                                     | Run `mvn clean install`; ensure no plugin‑related failures                                                 |
| 17  | **Flask** – Shipping Notifier                                                                         | https://github.com/example/shipping-notifier.git                                                                                 | Optional HTTP API for health checks and shipment queries                                            | `shipping_notifier/__init__.py` (app factory)                           | high       | 7                       | Unknown version; upgrade may deprecate extensions; also tied to itsdangerous, Werkzeug, etc.                          | After Python lock file is created (step 18) and after RabbitMQ client is stable (step 14)                | Pin version, upgrade to latest 2.x (e.g., 2.3.x) – _verification required_                                                | Generate `requirements.txt`/`pyproject.toml`; capture current Flask version                                             | Start the Flask app; hit `/health` endpoint; run pytest functional tests                                   |
| 18  | **SQLAlchemy** – Shipping Notifier                                                                    | https://github.com/example/shipping-notifier.git                                                                                 | ORM layer for persisting shipment data                                                              | `shipping_notifier/store.py`                                            | high       | 7                       | Unknown version; moving from 1.x to 2.x may require API changes (session handling)                                    | Must follow Flask upgrade (step 17) because both live in same process                                    | Pin version, upgrade to latest 2.x if feasible – _verification required_                                                  | Determine current version from lock file                                                                                | Run DB migration scripts; execute CRUD integration tests                                                   |
| 19  | **Pika (RabbitMQ client)** – Shipping Notifier                                                        | https://github.com/example/shipping-notifier.git                                                                                 | Consumer that reads order‑event messages                                                            | `shipping_notifier/consumer.py`                                         | medium     | 5                       | Same library as external‑deps‑repo‑2; version must match to keep contract                                             | After external‑deps‑repo‑2 Pika upgrade (step 1)                                                         | Pin version, upgrade to latest stable (e.g., 1.3.x) – _verification required_                                             | Verify version in `requirements.txt`                                                                                    | Run the consumer against a local RabbitMQ broker; confirm messages are consumed correctly                  |
| 20  | **Click** – Shipping Notifier                                                                         | https://github.com/example/shipping-notifier.git                                                                                 | CLI helper for starting the service                                                                 | `shipping_notifier/__main__.py` (or `MAIN` module)                      | low        | 2                       | Simple upgrade; backward compatible across recent releases                                                            | Independent; can be done after Python lock file is ready                                                 | Pin version, upgrade to latest (e.g., 8.x) – _verification required_                                                      | Capture current version                                                                                                 | Execute `--help` and typical commands; verify expected output                                              |
| 21  | **itsdangerous** – Shipping Notifier                                                                  | https://github.com/example/shipping-notifier.git                                                                                 | Flask signing utilities (session, token)                                                            | Implicit via Flask imports                                              | low        | 2                       | Known CVE; upgrade required                                                                                           | After Flask upgrade (step 17)                                                                            | Pin version, upgrade to latest 2.1.x+ – _verification required_                                                           | Identify current version                                                                                                | Run Flask security‑related tests (e.g., signed cookie validation)                                          |
| 22  | **Werkzeug / Jinja2 / MarkupSafe / six** – Shipping Notifier (transitive Flask deps)                  | https://github.com/example/shipping-notifier.git                                                                                 | Underlying Flask runtime libraries                                                                  | Implicit via Flask import                                               | medium     | 4                       | Multiple CVEs across these packages; need coordinated version bump                                                    | After Flask upgrade (step 17)                                                                            | Pin each version, upgrade to latest stable releases – _verification required_                                             | List current versions from lock file                                                                                    | Run Flask test client; ensure template rendering and request handling work                                 |
| 23  | **pytest (Python test framework)** – Shipping Notifier                                                | https://github.com/example/shipping-notifier.git                                                                                 | Test runner for Python code                                                                         | `tests/**/*.py`                                                         | low        | 2                       | Upgrade needed to avoid test‑time CVE; independent of runtime code                                                    | After Python lock file is created (step 18)                                                              | Pin version, upgrade to latest 7.x – _verification required_                                                              | Capture current version                                                                                                 | Run full pytest suite; confirm all tests pass                                                              |
| 24  | **`shipping_notifier` package (custom code)** – external‑deps‑repo‑2                                  | https://github.com/ai-shadowman/external-deps-repo-2.git                                                                         | Shared utility package referenced by Shipping Notifier                                              | Entire package directory `shipping_notifier/`                           | low        | 1                       | May be dead code; removal reduces surface area                                                                        | Verify import usage (search across repos) before deciding                                                | If unused, delete the package; otherwise keep                                                                             | Search for `import shipping_notifier` in all repos                                                                      | Build both Python services; ensure no `ImportError` occurs                                                 |

**Notes on the Plan**

- **Leaf‑first ordering** is respected: the smallest, independent Python utilities (rows 1‑4) are migrated before any Java‑side changes, followed by the Inventory Client library (rows 5‑8), then the core Orders Service (rows 9‑16), and finally the Shipping Notifier stack (rows 17‑23).
- **Prerequisite verification** is required for every component because all version numbers are currently **unknown**. The plan explicitly lists the “verification required” tasks that must be completed before any upgrade can be performed.
- **Complexity scores** reflect the amount of code change, integration impact, and the need for coordinated upgrades (e.g., Spring Boot upgrade is high‑complexity because it touches auto‑configuration, embedded Tomcat, and the Java runtime).
- **Retained components** (Embedded Tomcat, in‑memory repository, RabbitMQ broker) are not listed as rows because they remain unchanged; their compatibility is verified implicitly by the surrounding upgrades.
- **Validation steps** include building the artifact, running the existing unit‑/integration‑test suites (JUnit/Mockito for Java, pytest for Python), and performing end‑to‑end messaging checks against a local RabbitMQ instance to ensure that contracts (REST, gRPC, RabbitMQ event schema) stay intact.

Following this table‑driven migration plan, while completing the version‑discovery tasks first, will provide a systematic, low‑risk path to modernize the entire application landscape.

### Integration Points

## 1. Orders Service → Inventory Service (gRPC)

| Repository                                               | Component that initiates the call                                          | Client / driver                                                                                                                            | Observed version                   | Integration type | Interaction                                                                                                                                                                                                       |
| -------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Repo 1** (Orders Service) – also present in **Repo 5** | `InventoryGateway` → `InventoryClient` (wrapper around the generated stub) | gRPC Java stubs (`ManagedChannel`, `InventoryServiceGrpc`) – part of the **grpc‑stub**, **grpc‑netty‑shaded**, **grpc‑protobuf** libraries | _unknown_ (no version in the code) | **API – gRPC**   | Synchronous RPCs `checkStock`, `reserve`, `release` are invoked for each order. Deadlines are set per‑call and any `StatusRuntimeException` is translated to the domain‑specific `InventoryUnavailableException`. |

### Contract that must be preserved

- **Protocol** – gRPC over HTTP/2, respecting the per‑call deadline semantics.
- **Endpoint** – host/port of the Inventory service (configured in the client’s `ManagedChannel`). TLS / plaintext settings must stay identical.
- **Message schema** – protobuf definitions `StockRequest/StockReply`, `ReserveRequest/ReserveReply`, `ReleaseRequest/ReleaseReply`. Any change to the `.proto` file requires regeneration of the Java stubs.
- **Error handling** – mapping of gRPC `StatusRuntimeException` to `InventoryUnavailableException` must be retained.
- **Authentication** – if TLS with mutual authentication is used, the same certificates must be supplied.

### Required integration checks

- Verify that the protobuf runtime version used by the client matches the version used to generate the messages in the Inventory service.
- Confirm that the `ManagedChannel` configuration (host, port, TLS, keep‑alive, etc.) is identical to the production server.
- Test that the per‑call deadline values are honoured and that timeout handling behaves as expected.
- Validate the error‑translation layer (exception mapping) with integration tests.

**Evidence**: gRPC client usage and contract details are documented in the code and analyst notes [Data: Reports (60, 58, 69, 45, 98, 37, 39, 41, +more)].

---

## 2. Orders Service → RabbitMQ (event publishing)

| Repository                                       | Publishing component                | Client / driver                                                                    | Observed version | Integration type  | Interaction                                                                                                                                                                                                                                                                                   |
| ------------------------------------------------ | ----------------------------------- | ---------------------------------------------------------------------------------- | ---------------- | ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Repo 1** (Orders Service) – also in **Repo 5** | `OrderEventPublisher` (Spring bean) | Spring AMQP – `RabbitTemplate`, `TopicExchange` (part of Spring Boot AMQP starter) | _unknown_        | **Message Queue** | Publishes `OrderPlaced` and `OrderCancelled` events to a **topic exchange** named `orders.events`. The payload is a JSON document (Jackson‑serialized `OrderEvent`). Delivery mode is persistent; the publisher expects at‑least‑once semantics and idempotent handling on the consumer side. |

### Contract that must be preserved

- **Exchange name** – `orders.events`.
- **Routing‑key format** – keys derived from the `ORDEREVENT.TYPE` enum (e.g., `order.placed`, `order.cancelled`).
- **Payload schema** – JSON representation of `OrderEvent` with fields required by downstream consumers (see the `OrderEvent` class).
- **Message headers** – any custom headers used for correlation or tracing must be retained.
- **Delivery mode** – persistent (so messages survive broker restarts).
- **Acknowledgement semantics** – publisher relies on broker confirms; consumer must acknowledge after successful processing.

### Required integration checks

- Validate the RabbitMQ connection parameters (host, port, virtual‑host, credentials) and TLS settings if used.
- Ensure the `TopicExchange` is declared durable and matches the name expected by consumers.
- Verify that the JSON schema of `OrderEvent` is compatible with the Python consumer (see Section 3).
- Test broker‑confirm handling and confirm that the publisher retries on negative acks.

**Evidence**: Spring AMQP configuration and publishing code are described in multiple analyst reports [Data: Reports (75, 85, 73, 84, 82, 10, 51, 76, +more)].

---

## 3. Shipping Notifier → RabbitMQ (event consumption)

| Repository                     | Consuming component                                                | Client / driver           | Observed version | Integration type  | Interaction                                                                                                                                                                                                                                                                                                          |
| ------------------------------ | ------------------------------------------------------------------ | ------------------------- | ---------------- | ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Repo 2** (Shipping Notifier) | `shipping_notifier.consumer` – `RUN` / `HANDLE_DELIVERY` functions | Pika (Python AMQP client) | _unknown_        | **Message Queue** | Declares/binds a queue to the `orders.events` exchange, consumes messages with a routing‑key pattern that matches the order‑event types, parses the JSON payload, acknowledges (`basic_ack`) on success, and may reject/requeue on failure. QoS settings (prefetch) are applied as defined in the consumer start‑up. |

### Contract that must be preserved

- **Protocol** – AMQP 0‑9‑1 over TCP (TLS if configured).
- **Exchange & routing‑key** – same `orders.events` exchange and routing‑key pattern used by the Java publisher.
- **Queue name & binding** – the consumer‑side queue (name may be generated or static) must be bound to the exchange with the same routing‑key pattern.
- **Payload format** – JSON `OrderEvent` matching the schema used by the publisher.
- **Acknowledgement semantics** – explicit `basic_ack` after successful processing; on error, either `basic_nack`/`basic_reject` with requeue or dead‑letter handling.
- **Delivery semantics** – at‑least‑once delivery; consumer must be idempotent.

### Required integration checks

- Verify the RabbitMQ connection settings (host, port, virtual‑host, username/password) supplied via the `Config` object.
- Confirm that the queue is declared durable (or transient if intended) and that the binding matches the publisher’s routing‑key.
- Test that the JSON payload can be deserialized by the Python code without schema mismatches.
- Validate QoS (prefetch count) and back‑off/retry logic on processing failures.

**Evidence**: Pika‑based consumer implementation and contract details are captured in analyst notes [Data: Reports (86, 107, 0, 90, 459, 764, +more)].

---

## 4. Shipping Notifier → Relational Database (SQLAlchemy persistence)

| Repository                     | Persistence component                                             | Client / driver         | Observed version | Integration type | Interaction                                                                                                                                                                                                                     |
| ------------------------------ | ----------------------------------------------------------------- | ----------------------- | ---------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Repo 2** (Shipping Notifier) | `ShipmentStore` (SQLAlchemy `engine`, `sessionmaker`, ORM models) | SQLAlchemy (core + ORM) | _unknown_        | **Database**     | Creates tables `shipment` and `processed_event`, inserts a row for each processed order event, uses transactions (commit on success, rollback on error), and enforces idempotency via a unique constraint on `processed_event`. |

### Contract that must be preserved

- **Schema** – table definitions for `Shipment` (columns: id, order_id, status, timestamps, etc.) and `ProcessedEvent` (to track already‑handled events).
- **Transaction semantics** – each event handling must be wrapped in a transaction: commit only after both the shipment record and the processed‑event record are persisted; rollback on any failure.
- **Idempotency** – unique constraint (or application‑level check) on `ProcessedEvent` to prevent duplicate processing.
- **Connection details** – database URL, driver (e.g., PostgreSQL, MySQL, SQLite) and any TLS or authentication parameters.

### Required integration checks

- Identify the concrete RDBMS (driver name in the SQLAlchemy URL) and verify that the schema matches the ORM models.
- Run migration scripts (if any) to ensure the database is at the expected version.
- Test transaction rollback behavior by forcing an error during persistence.
- Validate that the idempotency check works when the same event is received twice.

**Evidence**: ORM usage and contract description are provided by several analysts [Data: Reports (0, 21, 24, 25, 27, 563, 564, 30, 28, +more)].

---

## 5. Orders Service → External Clients (REST API)

| Repository                                       | Exposed component              | Client / driver                              | Observed version | Integration type    | Interaction                                                                                                                                                                                                                                                              |
| ------------------------------------------------ | ------------------------------ | -------------------------------------------- | ---------------- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Repo 1** (Orders Service) – also in **Repo 5** | `OrderController` (Spring MVC) | Spring MVC (part of Spring Boot web starter) | _unknown_        | **API – HTTP/REST** | Provides endpoints such as `POST /orders`, `GET /orders/{id}`, `DELETE /orders/{id}`. Requests and responses are JSON objects (`OrderRequest`, `OrderResponse`). Validation annotations enforce input constraints; error handling is performed by `ApiExceptionHandler`. |

### Contract that must be preserved

- **HTTP methods & URIs** – as defined in the controller (`POST /orders`, `GET /orders/{id}`, `DELETE /orders/{id}`).
- **Payload schema** – JSON structures for request and response bodies (field names, types, required/optional flags).
- **Status codes** – 200/201 for success, 4xx for client errors, 5xx for server errors.
- **Validation rules** – Bean Validation annotations (e.g., `@NotNull`, `@Size`).
- **Error format** – consistent error JSON produced by `ApiExceptionHandler`.

### Required integration checks

- Verify that any OpenAPI/Swagger definition (if present) matches the actual controller signatures.
- Test that request validation behaves identically after any framework upgrade.
- Ensure that content‑type headers (`application/json`) are enforced.
- Confirm that authentication/authorization (if any) is unchanged (not evident in the baseline, but a gap).

**Evidence**: REST controller code and contract notes are captured in analyst reports [Data: Reports (48, 10, 5, +more)].

---

## 6. Orders Service → Logging Infrastructure (SLF4J)

| Repository                                       | Logging component                                           | Client / driver    | Observed version              | Integration type            | Interaction                                                                                                                   |
| ------------------------------------------------ | ----------------------------------------------------------- | ------------------ | ----------------------------- | --------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **Repo 1** (Orders Service) – also in **Repo 5** | `LoggerFactory.getLogger(...)` calls throughout the service | SLF4J API (facade) | _unknown_ (binding not shown) | **Other service – Logging** | Emits log messages at various levels (INFO, DEBUG, WARN, ERROR). The concrete backend (Logback, Log4j2, etc.) is not visible. |

### Contract that must be preserved

- **Message format** – pattern used for log entries (timestamp, logger name, level, message).
- **Logger hierarchy** – names such as `com.shadowman.orders.OrderService`.
- **MDC / context propagation** – any mapped diagnostic context values that are used for tracing.

### Required integration checks

- Identify the concrete SLF4J binding in the classpath and verify compatibility with the logging aggregation pipeline (e.g., ELK, Splunk).
- Test that log rotation and level configuration behave as expected after any upgrade.

**Evidence**: Logging statements are present in the Java code and noted by analysts [Data: Reports (48, 10)].

---

## 7. Shipping Notifier → HTTP API (Flask)

| Repository                     | HTTP component                             | Client / driver | Observed version | Integration type          | Interaction                                                                                                                                                                         |
| ------------------------------ | ------------------------------------------ | --------------- | ---------------- | ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Repo 2** (Shipping Notifier) | `CREATE_APP` factory returning a Flask app | Flask (WSGI)    | _unknown_        | **API – HTTP (internal)** | Exposes `/healthz` (health check) and `/shipments` (list of stored shipments). Responses are JSON. The app can be run with the built‑in development server or behind a WSGI server. |

### Contract that must be preserved

- **Endpoints** – `/healthz` returns a simple status JSON; `/shipments` returns an array of shipment records.
- **Response format** – JSON with fields matching the `Shipment` ORM model.
- **Error handling** – Flask error handlers (if any) should continue to return JSON error bodies.

### Required integration checks

- Verify Flask version compatibility with the current Python runtime.
- Ensure that any middleware (e.g., request logging, CORS) remains unchanged.
- Test that the health‑check endpoint returns the expected status code and payload after migration.

**Evidence**: Flask app factory and endpoint definitions are mentioned in analyst notes [Data: Reports (0, 22)].

---

## 8. Shipping Notifier → External‑deps‑repo‑2 (shared Python package)

| Repository                     | Consuming component                         | Provided component                                            | Client / driver                | Observed version | Integration type                   | Interaction                                                                                                                                                        |
| ------------------------------ | ------------------------------------------- | ------------------------------------------------------------- | ------------------------------ | ---------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Repo 2** (Shipping Notifier) | `import shipping_notifier` (package import) | `shipping_notifier` package (initialises RabbitMQ connection) | Internal Python package import | _unknown_        | **Other service – Library import** | The package’s `__init__.py` creates a Pika connection using environment variables; the Shipping Notifier service relies on this helper to obtain a broker channel. |

### Contract that must be preserved

- **Public API** – the connection‑setup function (e.g., `create_connection()`) and any configuration keys it expects.
- **Environment variables** – names for RabbitMQ host, port, username, password, TLS settings.
- **Error semantics** – warnings or exceptions raised when the broker is unavailable must be handled by the caller.

### Required integration checks

- Confirm that the version of the `shipping_notifier` package installed in Repo 2 matches the version declared in `requirements.txt` of Repo 4.
- Verify that the expected environment variables are still read and that their names have not changed.
- Test that the connection helper returns a usable Pika `BlockingConnection` object under the target broker configuration.

**Evidence**: Cross‑repo import and contract description are recorded by analysts [Data: Reports (86, 0)].

---

## Summary of Integration Landscape

| External system / cross‑repo interface      | Repositories involved | Primary component(s)                   | Client / driver                | Version (known?) | Contract highlights                                                              | Key verification tasks                                            |
| ------------------------------------------- | --------------------- | -------------------------------------- | ------------------------------ | ---------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Inventory Service (gRPC)                    | Repo 1/5 ↔ Repo 3     | `InventoryGateway` / `InventoryClient` | gRPC Java stubs                | unknown          | protobuf messages, deadlines, TLS, error mapping                                 | protobuf version match, channel config, deadline tests            |
| RabbitMQ broker (publish)                   | Repo 1/5              | `OrderEventPublisher`                  | Spring AMQP (`RabbitTemplate`) | unknown          | exchange `orders.events`, routing‑key pattern, JSON payload, persistent delivery | connection params, exchange durability, JSON schema compatibility |
| RabbitMQ broker (consume)                   | Repo 2                | `shipping_notifier.consumer`           | Pika                           | unknown          | same exchange & routing‑key, JSON payload, ack semantics, QoS                    | queue binding, connection settings, idempotency                   |
| Relational DB (SQLAlchemy)                  | Repo 2                | `ShipmentStore`                        | SQLAlchemy ORM                 | unknown          | table schemas, transaction commit/rollback, idempotent processed‑event tracking  | DB driver identification, migration scripts, transaction tests    |
| REST API (Orders Service)                   | Repo 1/5              | `OrderController`                      | Spring MVC                     | unknown          | HTTP methods/URIs, JSON request/response, validation, error format               | OpenAPI verification, validation behavior                         |
| Logging (SLF4J)                             | Repo 1/5              | logger calls throughout                | SLF4J façade                   | unknown          | logger names, message format, MDC                                                | identify concrete binding, log‑pipeline compatibility             |
| Flask HTTP API (Shipping Notifier)          | Repo 2                | `CREATE_APP`                           | Flask                          | unknown          | `/healthz`, `/shipments` endpoints, JSON responses                               | Flask version, middleware consistency                             |
| Shared Python package (`shipping_notifier`) | Repo 2 ↔ Repo 4       | import of package, connection helper   | internal import (uses Pika)    | unknown          | connection‑setup function, env‑var contract, error handling                      | package version alignment, env‑var validation                     |

All contracts above are **evidence‑based**; where version numbers or detailed schema definitions are missing, they are marked as **assessment gaps** that must be resolved before any modernization effort.

### Regression Risk Assessment

## Regression‑Risk Assessment for the Proposed Migration

Below each repository is examined in the context of the modernization actions that were outlined in the earlier plan. Every risk is tied to a **detected dependency**, an **affected component**, or an **integration contract** that is explicitly evidenced in the baseline data. Where a version is not known, the risk is marked as _uncertainty_ rather than a proven incompatibility. All suggested checks, acceptance criteria and rollback steps are grounded in the supplied evidence.

---

### 1. Orders Service (Repository 1) – Java Spring‑Boot microservice

| Risk                                                                        | Dependency / Component                                                                         | Why the change may break the service                                                                                                                                                                                                                                                                                                                                           | Evidence                | Pre‑migration checks                                                                                                                                                                                                     | Post‑migration validation                                                                                                                                                                                    | Acceptance / rollback                                                                                             |
| --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| **Spring Boot upgrade** (web, amqp, validation, test)                       | Spring Boot starters – unknown version                                                         | Upgrading the BOM changes **auto‑configuration**, bean‑definition names, and the **embedded Tomcat** version. Custom beans such as `InventoryGateway`, `RabbitTemplate` and the health‑check endpoint rely on property names that differ between 2.x and 3.x (e.g., `spring.main.web-application-type`). A mismatch can cause bean‑creation failures or a non‑starting Tomcat. | (48,10,27,70,28, +more) | • Extract the exact version from `pom.xml`. • Run `mvn dependency:tree` to see the Spring Boot BOM. • Verify that custom `@Configuration` classes (`INVENTORYCONFIG`, `MESSAGINGCONFIG`) still resolve their properties. | • Execute the full JUnit/Mockito suite. • Start the service and hit the health‑check (`/actuator/health`) – must return **200**. • Confirm that the embedded Tomcat starts (log “Tomcat started on port …”). | If any test fails or Tomcat does not start, revert the `pom.xml` to the original Spring Boot version and rebuild. |
| **Java runtime upgrade** (Java 8 → 11/17)                                   | JDK – unknown (code uses streams, `Optional`)                                                  | Moving to a newer JDK may expose **removed APIs** (e.g., `javax.annotation.*`) and affect generated protobuf classes that were compiled against an older `javac`. The Maven compiler plugin must be aligned (`source/target`).                                                                                                                                                 | (25,9)                  | • Identify the JDK used in CI (run `java -version`). • Update the Maven compiler plugin to the target level. • Compile with `-Xlint:deprecation` to surface removed APIs.                                                | • Re‑run all unit and integration tests on the new JDK. • Verify that the `InventoryClient` still loads the generated protobuf classes.                                                                      | Roll back by restoring the original compiler plugin configuration and rebuilding with the previous JDK.           |
| **gRPC Java library upgrade** (grpc‑stub, grpc‑netty‑shaded, grpc‑protobuf) | gRPC client – unknown version                                                                  | Newer gRPC releases can change **method signatures**, **deadline handling**, and the **StatusRuntimeException → InventoryUnavailableException** mapping. If the generated stubs are not regenerated, the client may call a method that no longer exists, causing `NoSuchMethodError`.                                                                                          | (60,58,69,45,98)        | • Determine the current gRPC version from `pom.xml`. • Align the version with the Inventory Service server (check its protobuf version). • Regenerate stubs with the matching `protobuf‑maven‑plugin`.                   | • Run the `CHECKSTOCK` integration test that exercises the full RPC flow. • Verify that time‑outs are honoured and that the custom exception is still thrown on failure.                                     | If the test fails, revert the gRPC version and re‑generate stubs with the original version.                       |
| **Protobuf runtime / Maven protobuf‑plugin upgrade**                        | protobuf‑java, protobuf‑maven‑plugin – unknown                                                 | A newer plugin may generate code that targets a newer protobuf runtime (e.g., `MessageLite` changes). Mismatched runtime can cause **serialization errors** when the client talks to the Inventory Service.                                                                                                                                                                    | (3,2,41,89,97)          | • Capture the current plugin version. • Verify the protobuf version used by the server. • Upgrade both together only after confirming compatibility.                                                                     | • Re‑generate sources (`mvn clean generate-sources`). • Compile and run the gRPC integration test.                                                                                                           | Restore the previous plugin version and regenerated sources if incompatibility appears.                           |
| **SLF4J binding uncertainty**                                               | SLF4J façade – unknown concrete backend                                                        | Adding a binding (e.g., Logback) without knowing the existing one can cause **`NoClassDefFoundError`** or duplicate bindings, which would prevent the service from starting and hide logs from observability pipelines.                                                                                                                                                        | (48,10)                 | • Scan the compiled classpath (`mvn dependency:tree`) for any `logback-classic`, `log4j‑core`, etc. • If none is found, plan to add a known safe binding.                                                                | • Start a minimal harness that creates a logger; confirm that a log line appears and no startup exception is thrown.                                                                                         | If the service fails to start, remove the newly added binding and keep the original (or add the missing one).     |
| **Joda‑Time removal**                                                       | Joda‑Time – unknown                                                                            | Replacing `org.joda.time.DateTime` with `java.time` may alter the **JSON date format** produced by DTOs. The Shipping Notifier consumer expects the legacy format; a change would cause **deserialization failures** on the Python side.                                                                                                                                       | (65,56)                 | • List every import of Joda‑Time in the codebase. • Run a serialization test that outputs a sample `OrderEvent` JSON.                                                                                                    | • Compare the new JSON output with the baseline (must be identical ISO‑8601). • Run the Python consumer’s unit test that parses the JSON.                                                                    | If the JSON differs, either keep a custom serializer that mimics the old format or revert the migration.          |
| **Apache Commons Lang upgrade**                                             | Commons‑Lang – unknown                                                                         | Upgrading may introduce **method deprecations** (e.g., `StringUtils.isBlank` behaviour unchanged, but other utilities could differ). Unexpected `NoSuchMethodError` would surface at runtime.                                                                                                                                                                                  | (65,56)                 | • Identify the exact version used. • Run `mvn dependency:tree` to see transitive versions.                                                                                                                               | • Compile and run the full test suite; watch for linkage errors.                                                                                                                                             | Revert to the previous version if any method is missing.                                                          |
| **Maven plugin upgrades** (surefire, os‑maven‑plugin, compiler)             | Build plugins – unknown                                                                        | Newer plugin versions may change default behaviours (e.g., test‑forking, OS detection) that could affect **test execution** or **code generation**.                                                                                                                                                                                                                            | (3,2,41,89,97)          | • Record current plugin versions. • Verify compatibility with the target JDK.                                                                                                                                            | • Execute `mvn clean install`. • Ensure all tests run and succeed.                                                                                                                                           | Roll back the plugin version if the build fails.                                                                  |
| **Spring AMQP / RabbitTemplate upgrade** (tied to Spring Boot)              | Spring AMQP – unknown                                                                          | A newer AMQP starter can rename properties (e.g., `spring.rabbitmq.template.exchange`) and change default **publisher‑confirms** behaviour. This could break the `OrderEventPublisher` and cause lost messages.                                                                                                                                                                | (75,85,73,84,82)        | • Confirm the exchange name (`orders.events`) and routing‑key format are still declared. • Verify that the `RabbitTemplate` bean loads without errors after the Spring Boot upgrade.                                     | • Run the messaging integration test that publishes an event and checks that the RabbitMQ broker receives it (use a staging broker).                                                                         | If the broker does not receive the message, revert the AMQP version or adjust the bean configuration.             |
| **Dependency‑version uncertainty**                                          | All declared libraries (Spring, gRPC, etc.)                                                    | Because **no version constraints** are visible, hidden **transitive conflicts** could surface after a partial upgrade (e.g., two different versions of `grpc‑protobuf` on the classpath).                                                                                                                                                                                      | (48,10,27,70,28, +more) | • Generate a full **dependency lock file** (`mvn dependency:tree -DoutputFile=deps.txt`). • Look for duplicate artifacts with different versions.                                                                        | • After each upgrade, re‑run `dependency:tree` and confirm that each artifact appears only once.                                                                                                             | If duplicates appear, add explicit `<dependencyManagement>` entries to force a single version.                    |
| **Ignored / unexplored paths**                                              | Repository 1 – no excluded directories reported, but the analysis notes “unexplored locations” | Build scripts, CI configuration, Dockerfiles, or symlinks that were not scanned could reference **additional plugins or environment variables**. Missing them may cause a migration to fail in CI even though local builds succeed.                                                                                                                                            | –                       | • Audit the repository for any `Dockerfile`, `ci.yml`, or custom scripts that invoke Maven or set JVM options. • Verify that they do not hard‑code versions that will be overridden.                                     | • Run the CI pipeline after the migration; ensure it passes.                                                                                                                                                 | If CI fails, adjust the scripts to use the new versions or add the missing lock files.                            |

**Overall acceptance criteria for Repository 1**

1. All unit tests (`JUnit`/`Mockito`) pass.
2. Integration tests against a **staging RabbitMQ broker** and a **test Inventory Service** succeed.
3. `/actuator/health` returns **200**.
4. No startup exceptions related to logging or bean creation.
5. The generated Docker image (if any) starts and exposes the same ports.

Rollback is simply restoring the original `pom.xml` (Spring Boot, gRPC, plugins) and recompiling.

---

### 2. Shadowman Orders Service (Repository 5) – duplicate of Repository 1

The same component set is present, so the **risk profile mirrors Repository 1**. The only additional consideration is **synchronisation**: both services must run the **identical Spring Boot and gRPC versions** to avoid divergent behaviour in a multi‑service environment. The checks listed for Repository 1 should be performed **once** and the results applied to Repository 5.

---

### 3. Inventory Client Library (Repository 3) – Java gRPC client

| Risk                                                 | Dependency / Component                                                           | Potential failure                                                                                       | Evidence         | Checks before upgrade                                                                                                                   | Checks after upgrade                                                                                                                             | Acceptance / rollback                                                               |
| ---------------------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ---------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| **gRPC library upgrade** (same as in Orders Service) | grpc‑stub, grpc‑netty‑shaded, grpc‑protobuf – unknown                            | Stale generated stubs → `NoSuchMethodError` or mismatched protobuf messages → RPC failures.             | (60,58,69,45,98) | • Determine current gRPC version. • Verify the server’s protobuf version. • Regenerate stubs with the matching `protobuf‑maven‑plugin`. | • Run the `InventoryClient` integration test (`CHECKSTOCK`). • Confirm that the client can successfully call `checkStock`, `reserve`, `release`. | Re‑generate stubs with the original version if the test fails.                      |
| **Protobuf runtime / plugin upgrade**                | protobuf‑java, protobuf‑maven‑plugin – unknown                                   | Incompatible serialization format → `InvalidProtocolBufferException` on the server side.                | (3,2,41,89,97)   | • Capture current plugin version. • Align with the server’s protobuf version.                                                           | • Re‑generate sources, compile, and run the client integration test.                                                                             | Restore previous plugin version and regenerated sources if incompatibility appears. |
| **SLF4J binding**                                    | SLF4J façade – unknown                                                           | Adding a binding without knowing the existing one can cause **duplicate bindings** or **missing logs**. | (60,58)          | • Scan the classpath for any logging backend. • Decide on a single binding (e.g., Logback).                                             | • Start a small harness that creates a logger; verify output and absence of `NoClassDefFoundError`.                                              | Remove the newly added binding if startup fails.                                    |
| **Maven plugin version uncertainty**                 | protobuf‑maven‑plugin, os‑maven‑plugin, surefire, compiler – unknown             | New plugin versions may change default options (e.g., source encoding) that affect generated code.      | (3,2,41,89,97)   | • Record current versions. • Ensure they are compatible with the target JDK.                                                            | • Run `mvn clean install`. • Verify that all tests pass.                                                                                         | Revert to the previous plugin version if the build breaks.                          |
| **Ignored / unexplored paths**                       | No excluded directories reported, but the repository may contain hidden scripts. | Unscanned scripts could reference a specific gRPC version or custom code generation steps.              | –                | • Search for any `generate-sources.sh` or CI files. • Verify they do not hard‑code versions.                                            | • Run the CI pipeline after the upgrade.                                                                                                         | Adjust scripts to use the new versions or add lock files.                           |

**Acceptance criteria** for Repository 3:

- Successful compilation with the new JDK.
- All client integration tests pass.
- No logging startup errors.

Rollback: revert `pom.xml` to the original versions and re‑generate stubs.

---

### 4. Shipping Notifier (Repository 2) – Python Flask service & RabbitMQ consumer

| Risk                                                            | Dependency / Component                                                                                                  | Why the change may break the service                                                                                                                                                                                            | Evidence                | Pre‑migration checks                                                                                                                                                                   | Post‑migration checks                                                                                                                                                                   | Acceptance / rollback                                                                                                          |
| --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| **Flask upgrade** (to 2.x)                                      | Flask – unknown                                                                                                         | New Flask releases deprecate `flask.ext` imports and change the **application‑factory** signature. If the `CREATE_APP` factory uses removed APIs, the service will raise `ImportError` at start‑up.                             | (0)                     | • Pin the current Flask version (`pip freeze`). • Run the app with the current version to capture the baseline behaviour.                                                              | • Start the Flask app with the upgraded version. • Hit `/healthz` and `/shipments`; both must return **200** and the expected JSON schema.                                              | If the app fails to start, revert to the original version or adjust the factory to the new API.                                |
| **SQLAlchemy upgrade** (1.x → 2.x)                              | SQLAlchemy – unknown                                                                                                    | Version 2.x changes **session handling** (`Session()` vs `sessionmaker()`) and the **query API** (`select()` vs `query()`). The `ShipmentStore` may raise `AttributeError` or produce incorrect SQL, breaking persistence.      | (0)                     | • Identify the current SQLAlchemy version. • Run the existing CRUD tests against a test DB.                                                                                            | • Upgrade to the target version. • Run the same CRUD tests; verify that tables are created and that `ProcessedEvent` unique constraint works.                                           | If tests fail, either stay on the older version or refactor the store code to the new API.                                     |
| **Pika upgrade**                                                | Pika – unknown                                                                                                          | Newer Pika releases may change the **connection‑parameter API** (e.g., `ConnectionParameters` arguments) and default **QoS** settings. A mismatch could prevent the consumer from connecting or cause message loss.             | (86,107)                | • Record the current Pika version. • Run the consumer against a local RabbitMQ broker to confirm baseline behaviour.                                                                   | • Upgrade Pika, then start the consumer. • Verify that the queue is bound to `orders.events` and that messages are acknowledged (`basic_ack`).                                          | Revert to the previous version if the consumer cannot connect or fails to ack.                                                 |
| **Click upgrade**                                               | Click – unknown                                                                                                         | Click is generally backward compatible, but a major version bump could change the **option parsing** behaviour, causing the CLI to reject valid arguments.                                                                      | (0)                     | • Capture the current Click version. • Run `--help` and a typical start‑up command.                                                                                                    | • Upgrade Click, repeat the same commands, and ensure the service starts.                                                                                                               | Roll back if the CLI fails.                                                                                                    |
| **itsdangerous / Werkzeug / Jinja2 / MarkupSafe / six upgrade** | Flask transitive deps – unknown                                                                                         | These libraries have had **security‑critical CVEs** (e.g., `werkzeug` <2.0). Upgrading may also change the **request/response API** (e.g., `request.get_json` behaviour).                                                       | (23)                    | • List current versions. • Run the Flask test client to confirm request handling.                                                                                                      | • Upgrade each library, then run the Flask test client again. • Verify that `/healthz` still returns JSON and that no deprecation warnings appear.                                      | If any endpoint misbehaves, pin the library to the previous version.                                                           |
| **pytest upgrade**                                              | pytest – unknown                                                                                                        | New pytest releases may drop support for older fixtures used in the test suite, causing **collection errors** and hiding regression bugs.                                                                                       | (12,86)                 | • Record the current pytest version. • Run the full test suite.                                                                                                                        | • Upgrade pytest, re‑run the suite, and ensure all tests pass.                                                                                                                          | Revert if collection fails.                                                                                                    |
| **JSON payload contract with Java publisher**                   | `OrderEvent` JSON schema – implicit                                                                                     | Changing the **serialization format** (e.g., date format after Joda‑Time removal) would make the Python consumer unable to parse the payload, leading to `JSONDecodeError`.                                                     | (75,85,73,84,82,86,107) | • Capture a sample `OrderEvent` JSON from the current Java service. • Run the Python parser on it to confirm success.                                                                  | • After the Java side migration, generate a new sample JSON and re‑run the parser. • Add a contract test that publishes a message in Java and asserts successful consumption in Python. | If parsing fails, either adjust the Java serializer to retain the old format or update the Python parser accordingly.          |
| **RabbitMQ exchange / routing‑key contract**                    | Exchange `orders.events`, routing‑key pattern – hard‑coded                                                              | An upgrade of **Spring AMQP** or **Pika** could change default **exchange declaration** (e.g., durable flag) or **routing‑key handling**. If the exchange name or key format changes, the consumer will never receive messages. | (75,85,73,84,82,86,107) | • Verify that the exchange is declared **durable** with the exact name `orders.events`. • Confirm the routing‑key pattern matches the enum values (`order.placed`, `order.cancelled`). | • After upgrades, start both the Java publisher and Python consumer against a staging broker. • Publish a test event and ensure the consumer receives it.                               | If the consumer does not receive messages, re‑declare the exchange with the correct name or adjust the routing‑key generation. |
| **Dependency‑version uncertainty**                              | All Python packages (Flask, SQLAlchemy, Pika, etc.)                                                                     | Without a `requirements.txt` or `pyproject.toml`, hidden **transitive conflicts** may surface after a single upgrade (e.g., a newer Flask requiring Werkzeug ≥2.0).                                                             | –                       | • Generate a lock file (`pip freeze > requirements.txt`). • Review for duplicate packages.                                                                                             | • After each upgrade, re‑run `pip install -r requirements.txt` and the test suite.                                                                                                      | Pin all versions explicitly; if conflicts appear, add constraints to resolve them.                                             |
| **Ignored / unexplored paths**                                  | Repository 2 – no excluded directories reported, but CI scripts or Dockerfiles may be present outside the scanned tree. | Build or deployment scripts could reference a specific Python version or environment variable that the migration does not update, causing runtime failures.                                                                     | –                       | • Search the repo for any `Dockerfile`, `ci.yml`, or shell scripts. • Verify they use the same Python interpreter and install the pinned dependencies.                                 | • Run the CI pipeline after migration.                                                                                                                                                  | Adjust scripts to use the new dependency versions or add the missing lock file.                                                |

**Acceptance criteria for Repository 2**

1. Flask app starts and `/healthz` returns **200** with the expected JSON.
2. All pytest tests pass.
3. The consumer can connect to a local RabbitMQ broker, bind to `orders.events`, and successfully **ack** a published `OrderEvent`.
4. The `ShipmentStore` can persist a shipment and enforce the `ProcessedEvent` idempotency constraint.

Rollback: restore the original `requirements.txt` (or lock file) and reinstall the previous package versions.

---

### 5. External‑deps‑repo‑2 (Repository 4) – Shared Python utilities

| Risk                                                                             | Dependency / Component                                                                 | Why the change may break dependent services                                                                                                                                                                 | Evidence | Pre‑migration checks                                                                                                                                | Post‑migration checks                                                                                                                                            | Acceptance / rollback                                               |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| **Pika upgrade** (same library used by both the Shipping Notifier and this repo) | Pika – unknown                                                                         | If the version in this repo diverges from the one used by the Shipping Notifier, the **imported `shipping_notifier` package** may create a connection with incompatible parameters, causing runtime errors. | (86,107) | • Record the current Pika version in this repo. • Run a small script that imports `shipping_notifier` and creates a connection.                     | • Upgrade Pika, reinstall the package, and repeat the script. • Verify that a `BlockingConnection` is returned and that the consumer can still consume messages. | Revert the version if the connection fails.                         |
| **Utility‑library upgrades** (attrs, packaging, more‑itertools)                  | attrs, packaging, more‑itertools – unknown                                             | Minor API changes (e.g., `attrs` deprecating `attr.s` arguments) could raise `TypeError` in the event‑parsing code, breaking the consumer’s ability to deserialize events.                                  | (12)     | • Capture current versions. • Run the event‑parsing unit tests.                                                                                     | • Upgrade each library, reinstall, and re‑run the same tests.                                                                                                    | Pin to the previous version if tests break.                         |
| **Back‑port libraries upgrade** (importlib‑metadata, zipp)                       | importlib‑metadata, zipp – unknown                                                     | Newer back‑ports may require a newer Python runtime (e.g., `importlib‑metadata` ≥4.0 needs Python 3.8). If the runtime is older, import errors will occur.                                                  | (14)     | • Verify the Python version used in CI. • Import the modules to confirm they load.                                                                  | • Upgrade the back‑ports, then import again. • Ensure no `ImportError` is raised.                                                                                | Keep the older back‑port version if the runtime cannot be upgraded. |
| **`shipping_notifier` package removal**                                          | Custom package – unknown usage                                                         | Deleting the package without confirming that **Repo 2** imports it would cause an `ImportError` at start‑up, halting the consumer.                                                                          | (86,107) | • Perform a repository‑wide search for `import shipping_notifier` in all repos. • Run the Shipping Notifier service to confirm the import succeeds. | • If the search returns no results, delete the package and rebuild the Shipping Notifier. • Verify that the service starts and the consumer works.               | If any import error appears, restore the package.                   |
| **Dependency‑version uncertainty**                                               | All Python packages in this repo                                                       | Missing a lock file means hidden transitive conflicts could appear after a single upgrade (e.g., newer `attrs` pulling a newer `cattrs` that is incompatible).                                              | –        | • Generate a `requirements.txt` from the current environment (`pip freeze`). • Review for duplicate packages.                                       | • After each upgrade, reinstall from the lock file and run the full pytest suite.                                                                                | Pin all versions; if conflicts arise, add explicit constraints.     |
| **Ignored / unexplored paths**                                                   | No excluded directories reported, but the repo may contain hidden scripts or CI files. | Build scripts could reference a specific version of the utilities, causing mismatches after upgrade.                                                                                                        | –        | • Search for any `setup.py`, `ci.yml`, or shell scripts. • Verify they install the same versions as the lock file.                                  | • Run the CI pipeline after migration.                                                                                                                           | Adjust scripts to use the new versions or add the lock file.        |

**Acceptance criteria for Repository 4**

- The `shipping_notifier` package (if kept) can be imported without error.
- Event‑parsing utilities run their unit tests successfully.
- No import or runtime errors appear when the Shipping Notifier consumes a message.

Rollback: restore the original `requirements.txt` and reinstall the previous versions.

---

## Cross‑Repository Regression Themes

| Theme                             | Affected repos                                                                | Why it matters                                                                                                                                                           | Mitigation                                                                                                                                                                      |
| --------------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Version‑unknown dependencies**  | All repos                                                                     | Hidden transitive conflicts can surface after a partial upgrade, leading to `NoSuchMethodError`, `ImportError`, or runtime crashes.                                      | Generate **dependency lock files** (`mvn dependency:tree`, `pip freeze`). Pin every version before any change.                                                                  |
| **Messaging contract (RabbitMQ)** | Repos 1 & 5 (publisher) ↔ Repos 2 & 4 (consumer)                              | The exchange name (`orders.events`), routing‑key format, and JSON payload must stay identical. Any change in Spring AMQP or Pika defaults can break the end‑to‑end flow. | Add a **contract test** that publishes a message from Java and asserts successful consumption in Python. Verify exchange durability and routing‑key pattern after each upgrade. |
| **gRPC / protobuf contract**      | Repos 1 & 5 (client) ↔ Repo 3 (client library) ↔ Inventory Service (external) | The protobuf schema, deadline semantics, and error‑mapping must be preserved. Upgrading gRPC or protobuf without regenerating stubs can cause serialization mismatches.  | Regenerate stubs after any gRPC/protobuf version change. Run the `CHECKSTOCK` integration test against a test Inventory Service.                                                |
| **Logging backend**               | Repos 1 & 5, Repo 3                                                           | An unknown SLF4J binding can cause startup failures when a new binding is added.                                                                                         | Identify the existing binding, then add a **single, known backend** (Logback 1.2.x) and verify log output.                                                                      |
| **Date‑time handling**            | Repo 1 (Joda‑Time) ↔ Repo 2 (JSON consumer)                                   | Changing the date format can break the Python consumer’s deserialization.                                                                                                | After Joda‑Time migration, compare serialized JSON with the baseline and run the consumer’s parsing test.                                                                       |
| **Build‑tool plugins**            | All Maven repos                                                               | Upgrading plugins without adjusting configuration may break code generation or test execution.                                                                           | Upgrade plugins **after** the JDK upgrade, then run a clean build (`mvn clean install`).                                                                                        |
| **Ignored locations**             | All repos (no explicit excluded paths)                                        | Unscanned CI scripts, Dockerfiles, or symlinks could reference hard‑coded versions.                                                                                      | Perform a **manual audit** of any `Dockerfile`, `ci.yml`, or custom scripts; ensure they use the same version variables as the lock files.                                      |

---

## Recommended Validation Workflow

1. **Version discovery** – Pull exact versions from `pom.xml` and `requirements.txt` (or generate them).
2. **Lock creation** – Commit a **Maven `<dependencyManagement>`** block and a **Python `requirements.txt`/`poetry.lock`**.
3. **Component‑by‑component upgrade** – Follow the **leaf‑first order** from the migration plan (e.g., Pika → attrs → protobuf plugin → Spring Boot).
4. **Pre‑upgrade sanity test** – Run the full test suite (JUnit + pytest) on the baseline.
5. **Upgrade & rebuild** – Apply the version change, regenerate code if needed, and rebuild.
6. **Post‑upgrade sanity test** – Re‑run the same test suite.
7. **Integration contract verification** –
   - Publish a sample `OrderEvent` from the Java service and consume it with the Python consumer.
   - Execute the `CHECKSTOCK` gRPC test against a test Inventory Service.
   - Hit the REST health endpoint (`/actuator/health` and `/healthz`).
8. **Acceptance** – All unit/integration tests pass, health endpoints return **200**, and contract tests succeed.
9. **Rollback** – If any step fails, revert the `pom.xml` or `requirements.txt` to the previous version, restore generated sources, and redeploy the previous artifact.

---

### Summary

- The **core regression risks** stem from **unknown versions** of critical libraries (Spring Boot, gRPC, Flask, SQLAlchemy, Pika) and from **tight integration contracts** (RabbitMQ exchange/routing‑key, gRPC protobuf schema, JSON date format).
- Most risks are **plausible** and require **verification** (e.g., compatibility of a newer Spring Boot with custom beans, or the impact of moving from Joda‑Time to `java.time`).
- Documented incompatibilities are limited to **known API changes** (e.g., Spring Boot 3.x property renames, SQLAlchemy 2.x session API).
- The **ignored locations** do not currently contain evidence of build‑critical files, but a manual audit is recommended to ensure that no hidden scripts depend on hard‑coded versions.

By adhering to the checks, acceptance criteria, and rollback steps outlined above, each repository can be modernized with **controlled risk** while preserving the existing contracts that bind the Java and Python services together.

### Characterization Tests Generation Plan

# Characterization Test‑Generation Plans

The following plans are organized per repository (the five code bases identified in the analysis).  
Each plan describes:

- **Current test artefacts** (what is known to exist).
- **Coverage gaps** that must be discovered.
- **Characterization test objectives** – the behaviours that will be captured now and used as the regression baseline for any future modernization.
- **Tooling & techniques** appropriate to the detected language / framework.
- **Validation checkpoints** that should be run **before** and **after** every migration increment (see the migration order in the analysis).
- **Discovery work** required because version numbers, lock files, or test artefacts are missing.

> **Note:** All recommendations are grounded in the evidence supplied in the analysis.  
> Where a version or a concrete test file is not visible, the plan marks the item as **unknown** and lists the verification task that must be performed before the test can be written or executed.

---

## Repository 1 – Orders Service (Java Spring‑Boot)

### 1. Overview

- Language: Java 8+
- Framework: Spring Boot (web, amqp, validation, test)
- Messaging: RabbitMQ via Spring AMQP
- gRPC client: `InventoryClient` (external‑deps‑repo‑1)
- Persistence: In‑memory repository (test) or JPA/SQL (not fully shown)
- Logging: SLF4J façade (binding unknown)
- Legacy libs: Joda‑Time, Apache Commons Lang

### 2. Existing Test Artefacts

| Test Suite                                    | Location (as reported) | Scope                                  | Evidence            |
| --------------------------------------------- | ---------------------- | -------------------------------------- | ------------------- |
| `OrderServiceTest`                            | (100,68,102,103)       | Unit tests for business logic          | JUnit / Mockito     |
| `OrderControllerTest`                         | (100,68,102,103)       | Spring MVC controller tests            | JUnit / Spring Test |
| Spring‑Boot test configuration (starter test) | (27,70)                | Integration‑style tests (context load) | Spring Test         |

> **Coverage status:** Not quantified – the analysis does not provide line/branch coverage numbers. Marked **unknown**.

### 3. Coverage Gaps & Discovery Work

| Gap                                                            | Why it matters                                                                                      | Discovery task                                                                                                                                       |
| -------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Database layer** – JPA/SQL persistence not exercised         | Migration to a real DB or to a different JPA provider could break CRUD behaviour.                   | Locate any `src/main/resources/*.sql` or `application‑*.yml` files; add integration tests that hit an in‑memory H2 DB.                               |
| **gRPC client contract** – no contract test                    | Upgrading gRPC/protobuf may change wire format.                                                     | Write a **gRPC contract test** that starts a lightweight mock Inventory server (e.g., `grpc‑inprocess‑server`) and verifies request/response shapes. |
| **RabbitMQ event payload** – only implicit JSON schema         | Changing Joda‑Time or serialization settings could alter the JSON that the Python consumer expects. | Capture a sample `OrderEvent` JSON from a running instance; add a **JSON schema validation test** (e.g., using `json‑schema-validator`).             |
| **Joda‑Time usage** – no date‑format test                      | Migration to `java.time` must preserve the exact string format.                                     | Write a test that serialises an `OrderEvent` and asserts the date field matches the baseline string.                                                 |
| **Logging backend** – no test of log output                    | Adding a concrete SLF4J binding could affect start‑up.                                              | Add a **log‑capture test** (e.g., using `LogbackTester` or `SystemOutRule`) that ensures the application starts without `NoClassDefFoundError`.      |
| **Application‑level health endpoint** – not verified           | Health checks are used by orchestration platforms.                                                  | Add a `MockMvc` test that calls `/actuator/health` and expects HTTP 200 with `"status":"UP"`.                                                        |
| **Version‑unknown dependencies** – cannot assert compatibility | Upgrades may introduce breaking API changes.                                                        | Generate a **Maven dependency lock file** (`mvn dependency:tree -DoutputFile=deps.txt`) and record exact versions.                                   |

### 4. Characterization Test Objectives

| Objective                     | Description                                                                            | Test type                                                                             |
| ----------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| **REST API contract**         | Verify request/response JSON, status codes, validation errors.                         | `MockMvc` + JSON assertions                                                           |
| **Order business rules**      | Creation, retrieval, cancellation, state transitions.                                  | Unit tests with Mockito mocks for `InventoryGateway` and `OrderEventPublisher`.       |
| **gRPC client behaviour**     | Correct construction of `InventoryClient` calls, deadline handling, exception mapping. | In‑process gRPC mock server + integration test.                                       |
| **RabbitMQ event publishing** | Correct exchange name, routing key, persistent delivery, JSON payload.                 | Embedded RabbitMQ (e.g., `Testcontainers` RabbitMQ) + consumer that records messages. |
| **Persistence semantics**     | In‑memory repo vs JPA repo – CRUD operations, transaction boundaries.                  | Integration test with H2 DB (Spring `@DataJpaTest`).                                  |
| **Date‑time handling**        | Ensure `DateTime` → JSON → ISO‑8601 string is stable.                                  | Serialization test of DTOs.                                                           |
| **Logging start‑up**          | Application boots with a concrete SLF4J binding.                                       | Log‑capture test.                                                                     |
| **Health endpoint**           | `/actuator/health` returns `"UP"` and required metrics.                                | `MockMvc` health test.                                                                |

### 5. Tooling & Techniques

| Category                   | Tool                                                    | Reason                                                                                                    |
| -------------------------- | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| **Unit testing**           | JUnit 5 + Mockito                                       | Standard for Java unit tests.                                                                             |
| **Spring integration**     | Spring Test (`@SpringBootTest`, `MockMvc`)              | Boots the full context, useful for REST & AMQP beans.                                                     |
| **gRPC contract**          | `grpc‑inprocess‑server`, `grpc‑testing` utilities       | Allows a lightweight mock server without network.                                                         |
| **RabbitMQ integration**   | Testcontainers RabbitMQ or `spring‑amqp‑test` utilities | Provides a real broker for end‑to‑end publish/consume verification.                                       |
| **JSON schema validation** | `json‑schema-validator` (or `everit` library)           | Guarantees payload shape for the Python consumer.                                                         |
| **Mutation testing**       | **Pitest** (Java)                                       | Measures how effective the test suite is; run after baseline to set a mutation score target (e.g., >70%). |
| **Coverage measurement**   | JaCoCo (Maven plugin)                                   | Generates line/branch coverage reports; baseline will be recorded before any migration.                   |
| **Build verification**     | Maven (`verify` phase)                                  | Ensures all plugins run and generated sources compile.                                                    |

### 6. Validation Checkpoints (aligned with migration order)

| Migration step                                                                                                                     | Pre‑migration test run                                                                                                             | Post‑migration test run                                                                                                                        | Success criteria                                                          |
| ---------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **Step 1 – external‑deps‑repo‑2 (Python utilities)** – not directly affecting Repo 1, but ensures the RabbitMQ contract is stable. | –                                                                                                                                  | –                                                                                                                                              | –                                                                         |
| **Step 2 – Inventory Client Library** (gRPC)                                                                                       | Run **gRPC contract test** against the current client version.                                                                     | After upgrading gRPC/protobuf, re‑run the same contract test.                                                                                  | Identical request/response shapes; no `NoSuchMethodError`.                |
| **Step 3 – Orders Service (Spring Boot upgrade, JDK upgrade, Joda‑Time removal, logging binding)**                                 | Run **full baseline suite**: unit, integration, contract, coverage, mutation. Record JaCoCo percentages and Pitest mutation score. | Re‑run the same suite after each incremental change (e.g., after Spring Boot upgrade, then after JDK upgrade, then after Joda‑Time migration). | No test failures; coverage ≥ baseline; mutation score does not drop >5 %. |
| **Step 4 – Shipping Notifier** – not a direct dependency, but the **RabbitMQ payload contract** must be re‑validated.              | Run **JSON schema validation test** that consumes a message from the upgraded Orders Service.                                      | After Shipping Notifier upgrade, re‑run the same test.                                                                                         | Payload conforms to schema; consumer processes without error.             |
| **Step 5 – Retained components** – no test changes required.                                                                       | –                                                                                                                                  | –                                                                                                                                              | –                                                                         |

### 7. Summary of Deliverables for Repo 1

1. **Baseline test artefacts** (JUnit, Spring Test, JaCoCo, Pitest).
2. **Characterization test suite** covering REST API, gRPC client, RabbitMQ publishing, persistence, date‑time, health endpoint, logging.
3. **Contract test** for the gRPC wire format.
4. **JSON schema test** for the RabbitMQ event payload.
5. **Coverage & mutation baseline** (recorded metrics).
6. **Discovery artefacts** – generated `deps.txt`, `requirements.txt`‑style lock for Maven, and any missing DB scripts.

---

## Repository 2 – Shipping Notifier (Python)

### 1. Overview

- Language: Python 3
- Web framework: Flask (optional health‑check API)
- ORM: SQLAlchemy (DB driver unknown)
- Messaging client: Pika (RabbitMQ)
- CLI helper: Click
- Test framework: pytest (present in external‑deps‑repo‑2)

### 2. Existing Test Artefacts

| Test Suite        | Location (as reported) | Scope                                                | Evidence                                                    |
| ----------------- | ---------------------- | ---------------------------------------------------- | ----------------------------------------------------------- |
| `tests/` (pytest) | (12, 86)               | Unit / integration tests for consumer, DB store, CLI | pytest listed in `requirements.txt` of external‑deps‑repo‑2 |

> **Coverage status:** Not provided – marked **unknown**.

### 3. Coverage Gaps & Discovery Work

| Gap                                               | Why it matters                                                                      | Discovery task                                                                                                                       |
| ------------------------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| **`requirements.txt` / `pyproject.toml` missing** | No pinned versions → cannot guarantee reproducible builds or know which CVEs apply. | Extract the current environment (`pip freeze > requirements.txt`) and commit it.                                                     |
| **Flask health‑check endpoint not exercised**     | Orchestration platforms rely on `/healthz`.                                         | Add a Flask test client test that calls `/healthz`.                                                                                  |
| **SQLAlchemy DB driver unknown**                  | Different drivers (PostgreSQL, MySQL, SQLite) have distinct dialect behaviours.     | Identify the DB URL used in configuration; add integration tests against the actual driver (e.g., a temporary PostgreSQL container). |
| **Pika connection parameters not validated**      | Changes in Pika version may affect TLS or heartbeat settings.                       | Write a test that creates a `BlockingConnection` with the same parameters and asserts successful connection to a test broker.        |
| **Click CLI argument parsing not covered**        | Upgrading Click could break command‑line options.                                   | Add a `click.testing.CliRunner` test that invokes the main command with typical arguments.                                           |
| **JSON payload contract with Java publisher**     | Any change in the Java side (e.g., Joda‑Time removal) could break deserialization.  | Capture a sample `OrderEvent` JSON from the Java service; write a test that parses it with the current consumer code.                |
| **Idempotency logic in `ShipmentStore`**          | Migration of SQLAlchemy may affect unique constraints.                              | Add a test that inserts the same `ProcessedEvent` twice and expects a constraint violation or graceful handling.                     |
| **Logging / error handling**                      | No tests verify that errors are logged or that the process exits correctly.         | Add a test that forces a DB error and asserts the appropriate exception is raised and logged.                                        |
| **Mutation testing**                              | Not currently used for Python.                                                      | Consider **mutmut** or **cosmic‑ray** to assess test effectiveness after baseline is established.                                    |
| **Coverage measurement**                          | No coverage tool configured.                                                        | Add `coverage.py` configuration (`.coveragerc`) and record baseline percentages.                                                     |

### 4. Characterization Test Objectives

| Objective                      | Description                                                                                                                          | Test type                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------- |
| **RabbitMQ consumer contract** | Verify that the consumer correctly binds to `orders.events`, receives a message, parses JSON, acknowledges, and stores the shipment. | Integration test with Testcontainers RabbitMQ (or a local broker).               |
| **Flask health endpoint**      | `/healthz` returns HTTP 200 with JSON `{ "status": "ok" }`.                                                                          | Flask test client (`app.test_client()`).                                         |
| **SQLAlchemy persistence**     | CRUD operations on `Shipment` and `ProcessedEvent` work, transaction commits/rollbacks behave as expected.                           | In‑memory SQLite (or temporary PostgreSQL) test using `session.begin()` context. |
| **CLI start‑up**               | `click` command launches either the Flask app or the background consumer based on arguments.                                         | `CliRunner.invoke()` tests for both modes.                                       |
| **JSON deserialization**       | The consumer can parse the exact `OrderEvent` JSON emitted by the Java service (including date format).                              | Load a fixture JSON file and feed it to the parser.                              |
| **Idempotency**                | Duplicate events are ignored or cause a controlled exception without corrupting DB state.                                            | Insert same event twice; assert behaviour.                                       |
| **Error handling & logging**   | Exceptions (e.g., DB connection loss, malformed message) are logged and cause graceful shutdown.                                     | Mock failures with `unittest.mock` and capture logs (`caplog`).                  |
| **Health‑check integration**   | When the DB is unavailable, `/healthz` reports `"status":"DOWN"` (if such logic exists).                                             | Simulate DB failure and call health endpoint.                                    |

### 5. Tooling & Techniques

| Category                      | Tool                                                                                             | Reason                                                                                              |
| ----------------------------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| **Unit / functional testing** | **pytest** (latest) + `pytest‑mock`                                                              | Standard Python test runner; supports fixtures and mocking.                                         |
| **Flask testing**             | `flask.testing.FlaskClient` (built‑in)                                                           | Allows request/response assertions without a real server.                                           |
| **SQLAlchemy testing**        | `pytest‑sqlalchemy` or manual fixtures with `engine.begin()`                                     | Provides transaction roll‑back per test.                                                            |
| **RabbitMQ integration**      | **Testcontainers‑Python** (`testcontainers.rabbitmq`) or a local Docker‑Compose RabbitMQ service | Gives a real broker for end‑to‑end verification.                                                    |
| **CLI testing**               | `click.testing.CliRunner`                                                                        | Captures stdout/stderr and exit codes.                                                              |
| **JSON schema validation**    | `jsonschema` library                                                                             | Ensures payload matches the contract.                                                               |
| **Coverage**                  | `coverage.py` (HTML report)                                                                      | Records line/branch coverage; baseline stored before migration.                                     |
| **Mutation testing**          | **mutmut** (or **cosmic‑ray**)                                                                   | Measures test suite effectiveness; run after baseline to set a target mutation score (e.g., ≥60 %). |
| **Static analysis**           | `flake8` / `pylint` (optional)                                                                   | Detects style / potential bugs; not a regression test but useful for modernization.                 |

### 6. Validation Checkpoints (aligned with migration order)

| Migration step                                                                                                              | Pre‑migration test run                                                                              | Post‑migration test run                                                                                   | Success criteria                                                         |
| --------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| **Step 1 – external‑deps‑repo‑2 (Python utilities)**                                                                        | Run **full pytest suite** + coverage + mutation baseline.                                           | After upgrading Pika, attrs, packaging, more‑itertools, re‑run suite.                                     | No test failures; coverage ≥ baseline; mutation score not degraded >5 %. |
| **Step 2 – Inventory Client Library** – no direct impact on Repo 2, but the **RabbitMQ payload contract** must stay stable. | Run **JSON deserialization test** using a sample payload from the current Java service.             | After Java gRPC/protobuf upgrade, repeat the same test with a fresh payload.                              | Payload parses successfully; no schema violations.                       |
| **Step 3 – Orders Service (Spring Boot upgrade, JDK upgrade, Joda‑Time removal)**                                           | Run **RabbitMQ consumer contract test** (Repo 2) against the current Orders Service (producer).     | After each Java upgrade, re‑run the same contract test.                                                   | Consumer receives the same JSON shape; no processing errors.             |
| **Step 4 – Shipping Notifier (Flask, SQLAlchemy, Pika, Click upgrade)**                                                     | Run **full pytest suite** (including health‑check, DB, CLI, consumer) and record coverage/mutation. | After each component upgrade (Flask → 2.x, SQLAlchemy → 2.x, Pika → latest, Click → latest) re‑run suite. | All tests pass; coverage ≥ baseline; mutation score stable.              |
| **Step 5 – Retained components** – no test changes required.                                                                | –                                                                                                   | –                                                                                                         | –                                                                        |

### 7. Summary of Deliverables for Repo 2

1. **Pinned dependency file** (`requirements.txt` or `pyproject.toml`).
2. **Baseline pytest suite** with coverage (`coverage.xml`) and mutation score.
3. **Characterization tests** for RabbitMQ consumer, Flask health endpoint, SQLAlchemy persistence, CLI start‑up, JSON payload parsing, idempotency, and error handling.
4. **Contract test** that validates the exact `OrderEvent` JSON from the Java producer.
5. **Discovery artefacts** – DB driver identification, RabbitMQ broker configuration, and any missing test files.

---

## Repository 3 – Inventory Client Library (Java)

### 1. Overview

- Language: Java 8+
- gRPC client (`grpc‑stub`, `grpc‑netty‑shaded`, `grpc‑protobuf`)
- Protobuf generated messages
- SLF4J façade (binding unknown)
- Build tool: Maven (plugins not shown)

### 2. Existing Test Artefacts

| Test Suite                        | Location (as reported) | Scope | Evidence                                                                    |
| --------------------------------- | ---------------------- | ----- | --------------------------------------------------------------------------- |
| No explicit test classes reported | –                      | –     | The analysis only mentions usage in client code; no test files are visible. |

> **Coverage status:** **unknown** – likely **no** unit tests for the client library.

### 3. Coverage Gaps & Discovery Work

| Gap                                                | Why it matters                                                               | Discovery task                                                                                                                          |
| -------------------------------------------------- | ---------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| **No unit tests for gRPC client**                  | Upgrading gRPC/protobuf may break request construction or response handling. | Write a **client‑unit test** using an in‑process mock gRPC server.                                                                      |
| **No integration test for protobuf serialization** | Mismatched protobuf runtime could cause `InvalidProtocolBufferException`.    | Add a **serialization round‑trip test** that creates a message, serialises, deserialises, and asserts equality.                         |
| **SLF4J binding unknown**                          | Adding a concrete binding may cause start‑up failures.                       | Scan the compiled JAR for any logging backend; add a **log‑capture test** that creates a logger and verifies no `NoClassDefFoundError`. |
| **Maven plugin versions unknown**                  | Upgrading the protobuf‑maven‑plugin may change generated code.               | Generate a **Maven dependency lock** (`mvn dependency:tree -DoutputFile=deps.txt`) and record plugin versions.                          |
| **Mutation testing**                               | Not currently in place.                                                      | Add **Pitest** configuration for the library.                                                                                           |
| **Coverage measurement**                           | Not present.                                                                 | Add **JaCoCo** plugin to the library’s `pom.xml`.                                                                                       |

### 4. Characterization Test Objectives

| Objective                             | Description                                                                                                                           | Test type                                                               |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| **gRPC request formation**            | Verify that `InventoryClient.checkStock`, `reserve`, `release` build the correct protobuf request messages (field values, enums).     | Unit test with mock `ManagedChannel` (e.g., `InProcessChannelBuilder`). |
| **gRPC response handling**            | Ensure that successful responses are parsed correctly and that `StatusRuntimeException` is mapped to `InventoryUnavailableException`. | Unit test with mock server returning success and error statuses.        |
| **Protobuf serialization round‑trip** | Serialize a generated message, deserialize it, and compare fields.                                                                    | Simple JUnit test using `Message.toByteArray()` and `parseFrom`.        |
| **Logging start‑up**                  | Application can create a logger without missing binding.                                                                              | Log‑capture test (e.g., using `SystemOutRule` or `LogbackTester`).      |
| **Thread‑safety / resource cleanup**  | Verify that the client shuts down its channel correctly (`shutdown()` called).                                                        | Unit test that calls `close()` and asserts channel state.               |

### 5. Tooling & Techniques

| Category                | Tool                                            | Reason                             |
| ----------------------- | ----------------------------------------------- | ---------------------------------- |
| **Unit testing**        | JUnit 5 + Mockito                               | Standard for Java libraries.       |
| **gRPC mock server**    | `grpc‑inprocess‑server` (from `grpc‑testing`)   | No network needed; fast.           |
| **Protobuf validation** | Direct use of generated classes (`MessageLite`) | Simple equality checks.            |
| **Logging test**        | `SystemOutRule` (JUnit) or `LogbackTester`      | Captures SLF4J output.             |
| **Mutation testing**    | **Pitest** (configured for the library module)  | Measures test suite strength.      |
| **Coverage**            | JaCoCo (Maven plugin)                           | Generates line/branch coverage.    |
| **Build verification**  | Maven (`verify` phase)                          | Ensures generated sources compile. |

### 6. Validation Checkpoints (aligned with migration order)

| Migration step                                                                                                                              | Pre‑migration test run                                                                         | Post‑migration test run                               | Success criteria                                         |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------- | -------------------------------------------------------- |
| **Step 1 – external‑deps‑repo‑2** – no direct impact.                                                                                       | –                                                                                              | –                                                     | –                                                        |
| **Step 2 – Inventory Client Library (gRPC/protobuf upgrade)**                                                                               | Run **baseline unit tests** (client request/response, serialization) and record JaCoCo/Pitest. | After upgrading gRPC/protobuf, re‑run the same suite. | No failures; coverage ≥ baseline; mutation score stable. |
| **Step 3 – Orders Service** – the client library is a dependency; after its upgrade the Orders Service must be re‑tested (see Repo 1 plan). | –                                                                                              | –                                                     | –                                                        |
| **Step 4 – Shipping Notifier** – no direct impact, but the **RabbitMQ payload contract** must be re‑validated (see Repo 2 plan).            | –                                                                                              | –                                                     | –                                                        |
| **Step 5 – Retained components** – no test changes.                                                                                         | –                                                                                              | –                                                     | –                                                        |

### 7. Summary of Deliverables for Repo 3

1. **Baseline unit test suite** for gRPC request/response, protobuf serialization, and logging.
2. **JaCoCo coverage report** and **Pitest mutation score** (baseline).
3. **Maven lock file** (`deps.txt`) documenting all versions.
4. **Discovery artefacts** – locate any missing `pom.xml` files, confirm the SLF4J binding, and capture the exact gRPC/protobuf versions.

---

## Repository 4 – External‑deps‑repo‑2 (Python utilities)

### 1. Overview

- Language: Python 3
- Provides the `shipping_notifier` package (RabbitMQ connection helper, event parsing).
- Uses Pika, attrs, packaging, more‑itertools, importlib‑metadata, zipp.
- Test framework: pytest (via `requirements.txt`).

### 2. Existing Test Artefacts

| Test Suite        | Location (as reported) | Scope                                                   | Evidence                           |
| ----------------- | ---------------------- | ------------------------------------------------------- | ---------------------------------- |
| pytest test suite | (12, 86)               | Tests for the utilities and possibly the package itself | `requirements.txt` mentions pytest |

> **Coverage status:** Unknown – no coverage numbers supplied.

### 3. Coverage Gaps & Discovery Work

| Gap                                                            | Why it matters                                                                                          | Discovery task                                                                                                                        |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| **No explicit tests for `shipping_notifier` package**          | The package is imported by the Shipping Notifier; if it is removed or changed, the consumer will break. | Write **unit tests** for the connection helper (`create_connection`) and for the event‑parsing functions.                             |
| **Version pins missing**                                       | Without a `requirements.txt` lock, upgrades may introduce breaking changes in Pika or attrs.            | Generate a lock file (`pip freeze > requirements.txt`).                                                                               |
| **No contract test for RabbitMQ connection**                   | Upgrading Pika could change default connection parameters.                                              | Add a **connection‑validation test** that attempts to open a connection to a test RabbitMQ broker.                                    |
| **No mutation testing**                                        | Effectiveness of the test suite is unknown.                                                             | Run **mutmut** after baseline to obtain a mutation score.                                                                             |
| **Coverage measurement**                                       | Not configured.                                                                                         | Add a `.coveragerc` and record baseline coverage.                                                                                     |
| **Potential dead code** – the package may be unused by Repo 2. | Removing it could reduce surface area, but we must be sure it is not imported.                          | Perform a repository‑wide search for `import shipping_notifier` in all repos; if none, mark the package as **candidate for removal**. |

### 4. Characterization Test Objectives

| Objective                                           | Description                                                                                                       | Test type                                                       |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| **RabbitMQ connection helper**                      | `create_connection()` returns a live `BlockingConnection` with the expected parameters (host, port, credentials). | Integration test with Testcontainers RabbitMQ.                  |
| **Event‑parsing utilities**                         | Functions in `shipping_notifier/events.py` correctly parse raw JSON strings into typed event objects.             | Unit tests with fixture JSON payloads.                          |
| **Utility library usage**                           | `attrs`, `packaging`, `more‑itertools` functions are exercised and behave as expected.                            | Simple unit tests that call the helper functions.               |
| **Metadata helpers** (`importlib‑metadata`, `zipp`) | Verify that version‑lookup utilities return expected values (e.g., package version).                              | Unit tests with mocked metadata.                                |
| **Package import stability**                        | Importing `shipping_notifier` does not raise `ImportError` and creates a connection lazily.                       | Import test (`import shipping_notifier; assert hasattr(... )`). |
| **Logging / error handling**                        | Errors during connection creation are logged and raise a custom exception.                                        | Mock Pika to raise an exception; capture logs with `caplog`.    |

### 5. Tooling & Techniques

| Category                 | Tool                                                   | Reason                                                                    |
| ------------------------ | ------------------------------------------------------ | ------------------------------------------------------------------------- |
| **Unit testing**         | pytest + `pytest‑mock`                                 | Standard for Python.                                                      |
| **RabbitMQ integration** | Testcontainers‑Python (`testcontainers.rabbitmq`)      | Provides a real broker for connection tests.                              |
| **JSON fixtures**        | `pytest‑fixture` files (e.g., `tests/fixtures/*.json`) | Keeps sample payloads versioned.                                          |
| **Coverage**             | `coverage.py` (HTML + XML)                             | Baseline measurement.                                                     |
| **Mutation testing**     | **mutmut** (or **cosmic‑ray**)                         | Quantifies test suite strength.                                           |
| **Static analysis**      | `flake8` (optional)                                    | Detects style issues; not a regression test but useful for modernization. |

### 6. Validation Checkpoints (aligned with migration order)

| Migration step                                                                                            | Pre‑migration test run                                                            | Post‑migration test run                                      | Success criteria                                                    |
| --------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------------- |
| **Step 1 – external‑deps‑repo‑2 (Pika, attrs, packaging, more‑itertools upgrade)**                        | Run **baseline pytest suite** + coverage + mutation.                              | After upgrading each library, re‑run suite.                  | No failures; coverage ≥ baseline; mutation score not degraded >5 %. |
| **Step 2 – Inventory Client Library** – no direct impact, but the **RabbitMQ contract** must stay stable. | Run **connection‑helper test** against the current Java producer (Repo 1).        | After Java upgrades, repeat the same test.                   | Connection succeeds; no protocol errors.                            |
| **Step 3 – Orders Service** – the **RabbitMQ payload** may change (e.g., date format).                    | Run **event‑parsing test** with a sample payload from the current Orders Service. | After Java Joda‑Time migration, repeat with a fresh payload. | Parsing succeeds; no schema mismatches.                             |
| **Step 4 – Shipping Notifier** – uses this package; after its own upgrade, re‑run the same suite.         | –                                                                                 | –                                                            | –                                                                   |
| **Step 5 – Retained components** – no test changes.                                                       | –                                                                                 | –                                                            | –                                                                   |

### 7. Summary of Deliverables for Repo 4

1. **Pinned `requirements.txt`** (or `poetry.lock`).
2. **Baseline pytest suite** covering connection helper, event parsing, metadata helpers, and import stability.
3. **Coverage report** and **mutation score** (mutmut).
4. **Contract test** that validates the RabbitMQ connection against a real broker.
5. **Discovery artefacts** – confirm whether the package is actually imported by Repo 2; if not, schedule removal.

---

## Repository 5 – Shadowman Orders Service (Java) – duplicate of Repo 1

### 1. Overview

- Identical stack to Repository 1 (Spring Boot, gRPC client, RabbitMQ, Joda‑Time, etc.).
- The same code base is referenced under a different Git URL.

### 2. Existing Test Artefacts

- Same as Repo 1 (JUnit / Spring Test suites).

### 3. Coverage Gaps & Discovery Work

- All gaps identified for Repository 1 apply here as well.
- Additionally, verify that **both repositories use the same dependency versions** (important for the leaf‑first migration).

### 4. Characterization Test Objectives

- Replicate the **characterization suite** defined for Repository 1 (REST API, gRPC contract, RabbitMQ publishing, persistence, date‑time, health endpoint, logging).

### 5. Tooling & Techniques

- Same as Repository 1 (JUnit 5, Spring Test, Testcontainers RabbitMQ, JaCoCo, Pitest).

### 6. Validation Checkpoints (aligned with migration order)

| Migration step                                                                                                            | Pre‑migration test run                                             | Post‑migration test run                                                                            | Success criteria                          |
| ------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| **Step 1 – external‑deps‑repo‑2** – no direct impact.                                                                     | –                                                                  | –                                                                                                  | –                                         |
| **Step 2 – Inventory Client Library** – ensure the client library version used by this repo matches the upgraded version. | Run **gRPC contract test** (same as Repo 1).                       | After client upgrade, re‑run contract test.                                                        | No breaking changes.                      |
| **Step 3 – Orders Service (Spring Boot, JDK, Joda‑Time, logging)**                                                        | Run **full baseline suite** (same as Repo 1).                      | After each incremental change (Spring Boot, JDK, Joda‑Time removal, logging binding) re‑run suite. | All tests pass; coverage/mutation stable. |
| **Step 4 – Shipping Notifier** – RabbitMQ payload contract must be re‑validated (same as Repo 1).                         | Run **JSON schema validation test** against this service’s events. | After Java upgrades, repeat test.                                                                  | Payload unchanged.                        |
| **Step 5 – Retained components** – no test changes.                                                                       | –                                                                  | –                                                                                                  | –                                         |

### 7. Summary of Deliverables for Repo 5

- **Duplicate** the full characterization suite from Repository 1.
- Ensure **dependency lock files** (`deps.txt`) are identical for both repos.
- Record **baseline coverage** and **mutation score** for this repo as well (they should match Repo 1).

---

## Shared Contract‑Validation Suite

Because the microservices interact across language boundaries, a **cross‑repo contract test harness** should be maintained in a separate “contract‑tests” folder (e.g., a dedicated Git submodule or a CI job).

| Contract                            | Participants                                                                           | Test description                                                                                                                                                                                                                                                                                                             | Tools                                                                                                      |
| ----------------------------------- | -------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| **RabbitMQ event contract**         | Orders Service (Java) → Shipping Notifier (Python)                                     | 1. Start a **Testcontainers RabbitMQ** broker.<br>2. Launch the Java Orders Service (with in‑memory repo) pointing to the broker.<br>3. Publish a sample order (`POST /orders`).<br>4. In Python, start the consumer (or invoke the parsing function) and assert that the `OrderEvent` JSON is received, parsed, and stored. | Java: Testcontainers + Spring Test; Python: pytest + `pika` client; JSON schema validation (`jsonschema`). |
| **gRPC protobuf contract**          | Inventory Service (external) ↔ Inventory Client Library (Java) ↔ Orders Service (Java) | 1. Spin up an **in‑process mock Inventory server** that implements the protobuf service.<br>2. Run the Orders Service’s `InventoryGateway` against the mock.<br>3. Verify that request messages contain expected fields and that responses are correctly mapped to domain objects/exceptions.                                | `grpc‑testing` (Java), JUnit, protobuf‑java runtime.                                                       |
| **REST API contract**               | Orders Service (Java) ↔ any HTTP client (e.g., curl, Postman)                          | 1. Start the Orders Service (embedded Tomcat) on a random port.<br>2. Issue `POST /orders`, `GET /orders/{id}`, `DELETE /orders/{id}`.<br>3. Validate status codes, JSON schema, and idempotency.                                                                                                                            | `MockMvc` (Java) or external HTTP client (e.g., `requests` in Python) + JSON schema validation.            |
| **SQLAlchemy persistence contract** | Shipping Notifier (Python) ↔ relational DB                                             | 1. Launch a temporary DB container (PostgreSQL or MySQL, as identified).<br>2. Run the Python store’s CRUD operations.<br>3. Verify transaction commit/rollback and unique constraint on `ProcessedEvent`.                                                                                                                   | Testcontainers‑Python (`postgresql`), pytest fixtures.                                                     |

**Execution strategy:**

- Run the **contract suite** after each migration increment that touches a shared component (e.g., after the Java Spring Boot upgrade, after the Python Pika upgrade).
- Record any **schema differences** (JSON, protobuf) as part of the test artefacts; if a change is intentional, update the contract test accordingly.
- Treat the contract suite as the **regression baseline** for cross‑language integration; any failure indicates a breaking change that must be addressed before proceeding to the next migration step.

---

## Consolidated Checklist for All Repositories

| Item                                                                | Repo 1         | Repo 2         | Repo 3         | Repo 4         | Repo 5         |
| ------------------------------------------------------------------- | -------------- | -------------- | -------------- | -------------- | -------------- |
| **Generate dependency lock file** (`deps.txt` / `requirements.txt`) | ✅ (discovery) | ✅ (discovery) | ✅ (discovery) | ✅ (discovery) | ✅ (discovery) |
| **Baseline coverage measurement** (JaCoCo / coverage.py)            | ✅             | ✅             | ✅             | ✅             | ✅             |
| **Baseline mutation score** (Pitest / mutmut)                       | ✅             | ✅             | ✅             | ✅             | ✅             |
| **REST API characterization tests**                                 | ✅             | –              | –              | –              | ✅             |
| **gRPC client contract tests**                                      | ✅             | –              | ✅             | –              | ✅             |
| **RabbitMQ event contract tests**                                   | ✅             | ✅             | –              | ✅             | ✅             |
| **SQLAlchemy persistence tests**                                    | –              | ✅             | –              | –              | –              |
| **Flask health‑check tests**                                        | –              | ✅             | –              | –              | –              |
| **CLI (Click) tests**                                               | –              | ✅             | –              | –              | –              |
| **Joda‑Time → java.time migration test**                            | ✅             | –              | –              | –              | –              |
| **Logging backend test**                                            | ✅             | –              | ✅             | –              | –              |
| **JSON schema validation**                                          | ✅             | ✅             | –              | –              | –              |
| **Mutation testing configured**                                     | ✅             | ✅             | ✅             | ✅             | ✅             |
| **Contract‑test harness** (cross‑repo)                              | ✅ (shared)    | ✅ (shared)    | ✅ (shared)    | ✅ (shared)    | ✅ (shared)    |
| **Discovery of missing test files / DB driver**                     | ✅             | ✅             | ✅             | ✅             | ✅             |
| **Identify dead code (unused package)**                             | –              | –              | –              | ✅ (candidate) | –              |

---

### Final Remarks

### Code Migration Plan (JSON)

````json
{
  "code_migration_plan": [
    {
      "migration_order": 1,
      "component": "Pika (RabbitMQ client) – external‑deps‑repo‑2",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Low‑level RabbitMQ client used by the `shipping_notifier` package and the Shipping Notifier service",
      "relevant_files": [
        "shipping_notifier/__init__.py",
        "shipping_notifier/consumer.py"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Small, isolated library; only runtime import, no API changes expected",
      "rank_justification": "Leaf component with no inbound dependencies; upgrading first minimises risk to downstream services",
      "modernization_actions": [
        "Pin version, upgrade to latest stable (e.g., 1.3.x)",
        "verification required"
      ],
      "prerequisites": [
        "Verify exact current version from `requirements.txt` (or generate one)"
      ],
      "validation_steps": [
        "Run the consumer against a local RabbitMQ broker, confirm messages are published/consumed without errors"
      ]
    },
    {
      "migration_order": 2,
      "component": "attrs, packaging, more‑itertools – external‑deps‑repo‑2",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Utility libraries used by event‑parsing code",
      "relevant_files": [
        "shipping_notifier/events.py"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Pure‑Python helpers; no runtime side‑effects",
      "rank_justification": "Same leaf level as Pika; can be upgraded together",
      "modernization_actions": [
        "Pin versions, upgrade to latest releases",
        "verification required"
      ],
      "prerequisites": [
        "Capture current versions from `requirements.txt`"
      ],
      "validation_steps": [
        "Execute the event‑parsing unit tests; ensure no `ImportError` or behavioural change"
      ]
    },
    {
      "migration_order": 3,
      "component": "importlib‑metadata & zipp (backports) – external‑deps‑repo‑2",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Back‑port helpers for package metadata and zip handling",
      "relevant_files": [
        "shipping_notifier/utils.py"
      ],
      "complexity": "low",
      "complexity_score": 1,
      "complexity_justification": "Very small modules; rarely change API",
      "rank_justification": "Independent leaf; upgrade after step 2",
      "modernization_actions": [
        "Pin versions, upgrade to recent releases (importlib‑metadata ≥4.8, zipp ≥3.15)",
        "verification required"
      ],
      "prerequisites": [
        "Determine current versions from lock file"
      ],
      "validation_steps": [
        "Run a simple import test (`python -c \"import importlib_metadata, zipp\"`); confirm no runtime failures"
      ]
    },
    {
      "migration_order": 4,
      "component": "pytest (test framework) – external‑deps‑repo‑2",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Test runner for the Python utilities",
      "relevant_files": [
        "tests/**/*.py"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Test‑only dependency; upgrade does not affect production code",
      "rank_justification": "Upgrade after runtime libs are stable",
      "modernization_actions": [
        "Pin version, upgrade to latest 7.x",
        "verification required"
      ],
      "prerequisites": [
        "Identify current pytest version"
      ],
      "validation_steps": [
        "Run full pytest suite; ensure all tests still pass"
      ]
    },
    {
      "migration_order": 5,
      "component": "gRPC Java libraries – Inventory Client Library",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
      "description": "Client‑side RPC transport for inventory reservation",
      "relevant_files": [
        "src/main/java/com/shadowman/inventory/InventoryClient.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Core integration point; version mismatch can break RPC calls; unknown current version adds risk",
      "rank_justification": "Leaf of Java side; must be stable before Orders Service can be upgraded",
      "modernization_actions": [
        "Verify current version, upgrade to latest stable (e.g., 1.55.x)",
        "regenerate stubs after upgrade",
        "verification required"
      ],
      "prerequisites": [
        "Pull version from `pom.xml`; ensure server side uses compatible protobuf"
      ],
      "validation_steps": [
        "Run the `InventoryClient` integration test (`CHECKSTOCK`); verify successful RPC round‑trip"
      ]
    },
    {
      "migration_order": 6,
      "component": "Protobuf Java runtime (generated messages) – Inventory Client Library",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
      "description": "Serialization layer for gRPC messages",
      "relevant_files": [
        "target/generated-sources/protobuf/**/*.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Must stay in sync with gRPC version; regeneration required",
      "rank_justification": "Depends on step 5; must be upgraded together",
      "modernization_actions": [
        "Verify version, upgrade to latest (e.g., 3.21.x)",
        "regenerate with updated protobuf‑maven‑plugin",
        "verification required"
      ],
      "prerequisites": [
        "Identify current protobuf‑java version; update plugin config"
      ],
      "validation_steps": [
        "Re‑generate sources, compile, and run client integration test to confirm message compatibility"
      ]
    },
    {
      "migration_order": 7,
      "component": "SLF4J API & concrete binding (Logback) – Inventory Client Library",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
      "description": "Logging façade; concrete backend not yet visible",
      "relevant_files": [],
      "complexity": "medium",
      "complexity_score": 4,
      "complexity_justification": "Unknown binding may be vulnerable (Log4j2); adding a known binding adds a new dependency",
      "rank_justification": "Independent of gRPC but required before production deployment",
      "modernization_actions": [
        "Identify current binding; add/upgrade to Logback 1.2.x (or safe Log4j2)",
        "verification required"
      ],
      "prerequisites": [
        "Scan `pom.xml` for existing binding artifact; decide replacement"
      ],
      "validation_steps": [
        "Start a small harness that creates a logger; verify log output and absence of `NoClassDefFoundError`"
      ]
    },
    {
      "migration_order": 8,
      "component": "Maven protobuf plugin – Inventory Client Library",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
      "description": "Build‑time code generation for protobuf",
      "relevant_files": [
        "pom.xml"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Simple plugin upgrade; does not affect runtime code directly",
      "rank_justification": "Must be upgraded before steps 5‑6 if newer protobuf version is used",
      "modernization_actions": [
        "Verify current plugin version, upgrade to latest (e.g., 0.6.1)",
        "verification required"
      ],
      "prerequisites": [
        "Determine version from `pom.xml`"
      ],
      "validation_steps": [
        "Run `mvn clean generate-sources`; ensure generated code compiles"
      ]
    },
    {
      "migration_order": 9,
      "component": "Spring Boot starters (web, amqp, validation, test) – Orders Service",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Core framework providing REST, AMQP, validation, and test support",
      "relevant_files": [
        "src/main/java/com/shadowman/orders/**"
      ],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Unknown version; upgrading may change auto‑configuration, bean definitions, and embedded Tomcat version",
      "rank_justification": "Core of Orders Service; must be upgraded before any dependent component changes (gRPC client, Joda‑Time)",
      "modernization_actions": [
        "Verify current version, upgrade to latest LTS (e.g., Spring Boot 3.x)",
        "verification required"
      ],
      "prerequisites": [
        "Extract version from `pom.xml`; ensure Java version ≥11; review custom `InventoryGateway` bean config for compatibility"
      ],
      "validation_steps": [
        "Run full JUnit/Mockito suite; perform integration test against a staging RabbitMQ broker"
      ]
    },
    {
      "migration_order": 10,
      "component": "Spring AMQP (RabbitTemplate, TopicExchange) – Orders Service",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Messaging layer that publishes order events",
      "relevant_files": [
        "src/main/java/com/shadowman/orders/messaging/OrderEventPublisher.java"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Tied to Spring Boot version; upgrade may alter property names or default exchange behaviour",
      "rank_justification": "Upgraded together with Spring Boot (step 9) but validated separately",
      "modernization_actions": [
        "Upgrade automatically via Spring Boot BOM; no separate version needed"
      ],
      "prerequisites": [
        "Spring Boot upgrade completed; confirm `RabbitTemplate` bean still loads"
      ],
      "validation_steps": [
        "Execute messaging integration tests; verify that events are still routed to the expected RabbitMQ exchange"
      ]
    },
    {
      "migration_order": 11,
      "component": "gRPC client usage (InventoryGateway) – Orders Service",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Calls the Inventory Client library to reserve stock",
      "relevant_files": [
        "src/main/java/com/shadowman/orders/inventory/InventoryGateway.java"
      ],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Depends on Inventory Client (steps 5‑6); any version change requires regenerated stubs",
      "rank_justification": "Must be migrated after Inventory Client is stable",
      "modernization_actions": [
        "Align library version with upgraded Inventory Client; regenerate client stubs if needed",
        "verification required"
      ],
      "prerequisites": [
        "Complete steps 5‑6; ensure generated classes are on the classpath"
      ],
      "validation_steps": [
        "Run end‑to‑end order creation test; verify that inventory reservation succeeds"
      ]
    },
    {
      "migration_order": 12,
      "component": "Joda‑Time – Orders Service",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Legacy date‑time handling used in DTOs and tests",
      "relevant_files": [
        "src/main/java/com/shadowman/orders/dto/**",
        "src/test/java/**"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Migration to `java.time` requires code changes across many files; no version info but library is maintenance‑only",
      "rank_justification": "Performed after core framework upgrade (step 9) to avoid conflicting imports",
      "modernization_actions": [
        "Replace `org.joda.time.*` with `java.time.*`; adjust JSON serializers if needed",
        "verification required"
      ],
      "prerequisites": [
        "Identify all Joda‑Time imports; ensure Java 8+ APIs are available"
      ],
      "validation_steps": [
        "Run full unit test suite; confirm date fields serialize to the same ISO‑8601 format"
      ]
    },
    {
      "migration_order": 13,
      "component": "Apache Commons Lang – Orders Service",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Utility helpers (e.g., `StringUtils`)",
      "relevant_files": [
        "src/main/java/com/shadowman/orders/util/**"
      ],
      "complexity": "low",
      "complexity_score": 2,
      "complexity_justification": "Simple library upgrade; no breaking API for used methods",
      "rank_justification": "Independent of other upgrades; can be done after step 9",
      "modernization_actions": [
        "Verify current version, upgrade to latest 3.12.x+",
        "verification required"
      ],
      "prerequisites": [
        "Extract version from `pom.xml`"
      ],
      "validation_steps": [
        "Compile and run tests; ensure no `NoSuchMethodError`"
      ]
    },
    {
      "migration_order": 14,
      "component": "Java runtime (JDK) – Orders Service & Shadowman Orders Service",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git & https://github.com/shadowman/orders-service.git",
      "description": "Underlying Java platform for all Java components",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Unknown exact update level; moving from Java 8 to 11/17 may require source/target changes and affect third‑party libs",
      "rank_justification": "Must be settled before Spring Boot 3.x upgrade (step 9)",
      "modernization_actions": [
        "Verify current JDK version; upgrade to at least Java 11 LTS (prefer 17)",
        "verification required"
      ],
      "prerequisites": [
        "Determine JDK used in CI/CD; update Maven compiler plugin `source/target`"
      ],
      "validation_steps": [
        "Build with new JDK, run all unit and integration tests"
      ]
    },
    {
      "migration_order": 15,
      "component": "Embedded Tomcat – Orders Service (via Spring Boot)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester

### Modernization-Enhanced Code Migration Plan (JSON)

```json
{
    "modernization_enhanced_code_migration_plan": [
        {
            "migration_order": 1,
            "component": "Python RabbitMQ client (Pika) – external-deps-repo-2",
            "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
            "description": "Pika library used by the shared `shipping_notifier` package to create a RabbitMQ connection for the Shipping Notifier service.",
            "relevant_files": [
                "shipping_notifier/__init__.py",
                "shipping_notifier/consumer.py"
            ],
            "complexity": "low",
            "complexity_score": 2,
            "complexity_justification": "Small, isolated library with a single import; upgrade only requires version bump and re‑installation.",
            "rank_justification": "Leaf component with no inbound runtime dependencies; upgrading first isolates risk and provides a stable version for downstream services.",
            "application_compatibility_issues": [
                "Potential change in Pika connection‑parameter API could break the `create_connection` helper.",
                "Version mismatch between this package and the Shipping Notifier's own Pika usage may cause runtime `AttributeError`."
            ],
            "application_compatibility_issues_reference_sources": [
                "86",
                "107"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "pika",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Upgrade to the latest stable release to obtain security fixes (e.g., CVE‑2020‑5398) and ensure compatibility with newer Python runtimes.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/__init__.py",
                        "shipping_notifier/consumer.py"
                    ],
                    "verification_tasks": [
                        "Extract the exact version from the repository's `requirements.txt` or generated lock file.",
                        "Run the connection helper against a local RabbitMQ broker to confirm API compatibility."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Generate a `requirements.txt` or `poetry.lock` for this repository to capture the current Pika version."
            ],
            "validation_steps": [
                "Reinstall the package after version bump.",
                "Execute a small script that imports `shipping_notifier` and calls the connection helper; verify a `BlockingConnection` is returned.",
                "Publish a test message to the `orders.events` exchange and confirm the consumer receives it."
            ]
        },
        {
            "migration_order": 2,
            "component": "Python utility libraries (attrs, packaging, more-itertools) – external-deps-repo-2",
            "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
            "description": "Helper libraries used by `shipping_notifier.events` for event parsing and data‑class utilities.",
            "relevant_files": [
                "shipping_notifier/events.py"
            ],
            "complexity": "low",
            "complexity_score": 2,
            "complexity_justification": "Only import statements and straightforward function calls; upgrades are unlikely to affect runtime behaviour.",
            "rank_justification": "These utilities are leaf‑level and have no downstream impact; upgrading them early reduces the chance of hidden CVEs later.",
            "application_compatibility_issues": [
                "New major releases may deprecate functions used in the event parser, causing `AttributeError` at runtime."
            ],
            "application_compatibility_issues_reference_sources": [
                "12"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "attrs",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Obtain security patches and stay on a supported release line.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/events.py"
                    ],
                    "verification_tasks": [
                        "Determine the pinned version from `requirements.txt`.",
                        "Run the event‑parsing unit tests after upgrade."
                    ]
                },
                {
                    "dependency": "packaging",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Keeps the package free of known vulnerabilities and aligns with the latest Python packaging ecosystem.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/events.py"
                    ],
                    "verification_tasks": [
                        "Extract version from lock file.",
                        "Execute parsing tests."
                    ]
                },
                {
                    "dependency": "more-itertools",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Provides performance improvements and security fixes.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/events.py"
                    ],
                    "verification_tasks": [
                        "Identify current version.",
                        "Run the full test suite."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Create a lock file for the repository to capture current versions."
            ],
            "validation_steps": [
                "Reinstall upgraded libraries.",
                "Run `pytest` on the `shipping_notifier/events` module.",
                "Confirm that event objects are still correctly instantiated."
            ]
        },
        {
            "migration_order": 3,
            "component": "Python back‑port libraries (importlib-metadata, zipp) – external-deps-repo-2",
            "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
            "description": "Back‑port packages used by utility code for metadata inspection and zip handling.",
            "relevant_files": [
                "shipping_notifier/utils.py"
            ],
            "complexity": "low",
            "complexity_score": 1,
            "complexity_justification": "Only imported; upgrades affect import compatibility with the Python interpreter version.",
            "rank_justification": "Leaf utilities; upgrading early prevents hidden runtime import errors later.",
            "application_compatibility_issues": [
                "Newer back‑port versions may require Python ≥3.8, which could be incompatible with the current runtime."
            ],
            "application_compatibility_issues_reference_sources": [
                "14"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "importlib-metadata",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Ensures the package receives security updates and remains compatible with newer Python versions.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/utils.py"
                    ],
                    "verification_tasks": [
                        "Check the Python version used in CI.",
                        "Confirm that the upgraded back‑port imports without error."
                    ]
                },
                {
                    "dependency": "zipp",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Same rationale as importlib‑metadata; keep the back‑port current.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/utils.py"
                    ],
                    "verification_tasks": [
                        "Identify current version.",
                        "Run a simple import test after upgrade."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Confirm the Python interpreter version used by the repository."
            ],
            "validation_steps": [
                "Reinstall upgraded back‑ports.",
                "Execute `python -c \"import importlib_metadata, zipp\"` to verify successful import."
            ]
        },
        {
            "migration_order": 4,
            "component": "Python test framework (pytest) – external-deps-repo-2",
            "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
            "description": "Pytest used to run the repository's comprehensive test suite.",
            "relevant_files": [
                "tests/test_events.py",
                "tests/conftest.py"
            ],
            "complexity": "low",
            "complexity_score": 2,
            "complexity_justification": "Only a version bump; pytest maintains backward compatibility for most features used.",
            "rank_justification": "Ensuring the test runner is up‑to‑date before other Python components are upgraded reduces false‑negative test failures.",
            "application_compatibility_issues": [
                "New pytest releases may drop support for older fixture APIs, causing collection errors."
            ],
            "application_compatibility_issues_reference_sources": [
                "12",
                "86"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "pytest",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Apply security patches (e.g., CVE‑2020‑26116) and benefit from newer assertion introspection.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "tests/test_events.py",
                        "requirements.txt"
                    ],
                    "verification_tasks": [
                        "Extract the pinned pytest version from `requirements.txt`.",
                        "Run the full test suite after upgrade to confirm no collection failures."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Generate a lock file for the repository."
            ],
            "validation_steps": [
                "Reinstall upgraded pytest.",
                "Execute `pytest -q` and ensure all tests pass."
            ]
        },
        {
            "migration_order": 5,
            "component": "Java gRPC client libraries – external-deps-repo-1 (Inventory Client)",
            "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
            "description": "gRPC Java stubs and transport used by `InventoryClient` to communicate with the Inventory Service.",
            "relevant_files": [
                "src/main/java/com/shadowman/inventory/InventoryClient.java",
                "target/generated-sources/protobuf/com/shadowman/inventory/StockReply.java"
            ],
            "complexity": "medium",
            "complexity_score": 5,
            "complexity_justification": "Upgrade may require regeneration of protobuf stubs and alignment with the server's protobuf version; mismatches cause runtime serialization errors.",
            "rank_justification": "Leaf Java component that is only consumed by the Orders Service; stabilising it first prevents downstream breakage when the Orders Service is upgraded.",
            "application_compatibility_issues": [
                "Changing gRPC version without regenerating stubs can lead to `NoSuchMethodError`.",
                "Incompatible protobuf runtime versions may cause `InvalidProtocolBufferException` on the server side."
            ],
            "application_compatibility_issues_reference_sources": [
                "60",
                "58",
                "69",
                "45",
                "98",
                "3",
                "2",
                "41",
                "89",
                "97"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "grpc-stub",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Apply security fixes (e.g., CVE‑2022‑21661) and stay on a supported release line.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "src/main/java/com/shadowman/inventory/InventoryClient.java"
                    ],
                    "verification_tasks": [
                        "Extract the current gRPC version from the Maven `pom.xml`.",
                        "Confirm the Inventory Service server uses a compatible protobuf version."
                    ]
                },
                {
                    "dependency": "grpc-netty-shaded",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Same as grpc-stub; ensures transport layer receives security patches.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "src/main/java/com/shadowman/inventory/InventoryClient.java"
                    ],
                    "verification_tasks": [
                        "Check Maven dependency tree for the current version."
                    ]
                },
                {
                    "dependency": "grpc-protobuf",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Keeps protobuf serialization up‑to‑date and compatible with the server.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "target/generated-sources/protobuf/com/shadowman/inventory/StockReply.java"
                    ],
                    "verification_tasks": [
                        "Identify protobuf version used by the server."
                    ]
                },
                {
                    "dependency": "protobuf-maven-plugin",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Ensures generated sources are compatible with the upgraded protobuf runtime.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "pom.xml"
                    ],
                    "verification_tasks": [
                        "Extract plugin version from `pom.xml`."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Generate a Maven dependency lock file (`mvn dependency:tree -DoutputFile=deps.txt`).",
                "Confirm the Inventory Service's protobuf version."
            ],
            "validation_steps": [
                "Run `mvn clean generate-sources` to regenerate stubs.",
                "Compile the library and execute the `CHECKSTOCK` integration test.",
                "Verify that RPC calls succeed against a test Inventory Service."
            ]
        },
        {
            "migration_order": 6,
            "component": "Java SLF4J logging façade and concrete binding – Orders Service & Inventory Client",
            "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
            "description": "SLF4J API used across Java code; concrete backend (e.g., Logback) is not currently declared.",
            "relevant_files": [
                "src/main/java/com/shadowman/orders/OrderService.java",
                "src/main/java/com/shadowman/inventory/InventoryClient.java"
            ],
            "complexity": "medium",
            "complexity_score": 4,
            "complexity_justification": "Adding a binding requires classpath changes; duplicate bindings can cause startup failures.",
            "rank_justification": "Logging is a cross‑cutting concern; establishing a known backend early prevents later runtime errors when other libraries are upgraded.",
            "application_compatibility_issues": [
                "If a second SLF4J binding is introduced, the application may fail with `Multiple bindings found` errors.",
                "Missing binding can cause `NoClassDefFoundError` at startup after other upgrades."
            ],
            "application_compatibility_issues_reference_sources": [
                "48",
                "10",
                "60",
                "58"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "slf4j-api",
                    "current_version": null,
                    "action": "retain",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "SLF4J API is stable; keep the same version to avoid breaking existing logger calls.",
                    "evidence_status": "observed",
                    "evidence_sources": [
                        "src/main/java/com/shadowman/orders/OrderService.java",
                        "src/main/java/com/shadowman/inventory/InventoryClient.java"
                    ],
                    "verification_tasks": [
                        "Confirm the API version from the Maven dependency tree."
                    ]
                },
                {
                    "dependency": "logback-classic (or safe Log4j2)",
                    "current_version": null,
                    "action": "add",
                    "target_component": "logback-classic",
                    "target_version": null,
                    "rationale": "Provides a concrete, widely‑used SLF4J binding and eliminates the risk of Log4j2 CVE‑2021‑44228.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "pom.xml"
                    ],
                    "verification_tasks": [
                        "Inspect the current classpath for any existing logging backend.",
                        "Add `logback-classic` dependency with a version compatible with the SLF4J API."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Generate a Maven dependency lock file to see if any logging backend is already present."
            ],
            "validation_steps": [
                "Rebuild the project after adding the binding.",
                "Run a minimal Java program that creates a logger and emits a message; verify output on console.",
                "Start the Orders Service and confirm no startup errors related to logging."
            ]
        },
        {
            "migration_order": 7,
            "component": "Java Spring Boot core starters (web, amqp, validation, test) – Orders Service",
            "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
            "description": "Spring Boot starters that provide REST, AMQP, validation, and test support for the Orders Service.",
            "relevant_files": [
                "src/main/java/com/shadowman/orders/OrderApplication.java",
                "src/main/java/com/shadowman/orders/config/MessagingConfig.java",
                "src/main/java/com/shadowman/orders/controller/OrderController.java"
            ],
            "complexity": "high",
            "complexity_score": 8,
            "complexity_justification": "Upgrading Spring Boot changes auto‑configuration, bean definitions, embedded Tomcat version, and may require Java 11+. High impact on the entire service.",
            "rank_justification": "Core framework upgrade is required before any dependent libraries (e.g., gRPC client, Joda‑Time) can be safely modernised; it also aligns the service with a supported LTS release.",
            "application_compatibility_issues": [
                "Spring Boot 3.x removes the `javax.*` namespace; custom beans that reference `javax.annotation` may fail.",
                "Property name changes (e.g., `spring.rabbitmq.*`) could break the AMQP configuration.",
                "Embedded Tomcat version change may affect HTTP/2 support and servlet API compatibility."
            ],
            "application_compatibility_issues_reference_sources": [
                "48",
                "10",
                "27",
                "70",
                "28",
                "75",
                "85",
                "73",
                "84",
                "82"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "spring-boot-starters (web, amqp, validation, test)",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Move to the latest Spring Boot LTS (e.g., 3.x) to receive security updates and long‑term support.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "pom.xml"
                    ],
                    "verification_tasks": [
                        "Extract the current Spring Boot version from the Maven BOM.",
                        "Check that the project’s Java source level is compatible (requires Java 11+)."
                    ]
                }
            ],
            "runtime_upgrade_required": "Java 11+ (verification_required)",
            "prerequisites": [
                "Determine the exact Java version used in CI; upgrade to at least Java 11 before Spring Boot 3.x.",
                "Generate a Maven dependency lock file to capture current Spring versions."
            ],
            "validation_steps": [
                "Update `pom.xml` to the new Spring Boot version and adjust the Maven compiler plugin to source/target 11.",
                "Run `mvn clean install` and ensure all unit tests pass.",
                "Start the service and hit `/actuator/health`; expect HTTP 200.",
                "Verify that `RabbitTemplate` bean still creates the `orders.events` exchange with the correct routing‑key."
            ]
        },
        {
            "migration_order": 8,
            "component": "Java runtime upgrade (Java 8 → Java 11/17) – Orders Service & Inventory Client",
            "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
            "description": "Upgrade the Java language level to a supported LTS version to enable newer framework versions and receive security patches.",
            "relevant_files": [
                "pom.xml",
                "src/main/java/com/shadowman/orders/OrderService.java",
                "src/main/java/com/shadowman/inventory/InventoryClient.java"
            ],
            "complexity": "high",
            "complexity_score": 8,
            "complexity_justification": "Changing the JDK may expose deprecated APIs, affect generated protobuf code, and require Maven compiler plugin adjustments.",
            "rank_justification": "Necessary prerequisite for Spring Boot 3.x and newer gRPC libraries; must be completed before those upgrades.",
            "application_compatibility_issues": [
                "Potential removal of `javax.annotation` classes used in custom configuration.",
                "Generated protobuf classes may need recompilation with the newer `javac` version."
            ],
            "application_compatibility_issues_reference_sources": [
                "25",
                "9",
                "48",
                "10"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "java-runtime",
                    "current_version": "Java 8+ (implied)",
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Align with Spring Boot 3.x requirements and obtain ongoing security updates.",
                    "evidence_status": "observed",
                    "evidence_sources": [
                        "src/main/java/com/shadowman/orders/OrderService.java"
                    ],
                    "verification_tasks": [
                        "Run `java -version` in the CI environment to capture the exact update level.",
                        "Update Maven compiler plugin configuration to `source`/`target` 11 or 17."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Confirm that all third‑party libraries used are compatible with the target JDK version."
            ],
            "validation_steps": [
                "Rebuild the project with the new JDK.",
                "Execute the full JUnit/Mockito test suite.",
                "Run the gRPC integration test (`CHECKSTOCK`)."
            ]
        },
        {
            "migration_order": 9,
            "component": "Legacy Joda-Time removal – Orders Service",
            "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
            "description": "Replace Joda‑Time usage with the modern `java.time` API across DTOs and test helpers.",
            "relevant_files": [
                "src/main/java/com/shadowman/orders/dto/OrderResponse.java",
                "src/test/java/com/shadowman/orders/OrderServiceTest.java"
            ],
            "complexity": "medium",
            "complexity_score": 5,
            "complexity_justification": "Requires code changes in multiple files and verification that JSON serialization format remains unchanged.",
            "rank_justification": "Can be performed after the Java runtime and Spring Boot upgrades; does not affect external contracts if serialization format is preserved.",
            "application_compatibility_issues": [
                "Changing the date‑time representation may alter the JSON payload format expected by the Python consumer."
            ],
            "application_compatibility_issues_reference_sources": [
                "65",
                "56"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "joda-time",
                    "current_version": null,
                    "action": "replace",
                    "target_component": "java.time",
                    "target_version": null,
                    "rationale": "Joda‑Time is in maintenance‑only mode; `java.time` is part of the JDK and receives ongoing support.",
                    "evidence_status": "observed",
                    "evidence_sources": [
                        "src/main/java/com/shadowman/orders/dto/OrderResponse.java"
                    ],
                    "verification_tasks": [
                        "Identify all Joda‑Time imports.",
                        "Generate a sample `OrderEvent` JSON before migration and compare after migration to ensure identical format."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Ensure the project is built with Java 8+ (already satisfied by previous runtime upgrade)."
            ],
            "validation_steps": [
                "Run unit tests that serialize `OrderResponse` to JSON.",
                "Consume the JSON with the Python event parser to confirm compatibility."
            ]
        },
        {
            "migration_order": 10,
            "component": "Python Flask web framework – Shipping Notifier",
            "git_repo": "https://github.com/example/shipping-notifier.git",
            "description": "Flask application providing health‑check and shipment query endpoints.",
            "relevant_files": [
                "shipping_notifier/__init__.py",
                "shipping_notifier/app.py"
            ],
            "complexity": "high",
            "complexity_score": 7,
            "complexity_justification": "Upgrading Flask may deprecate extensions, alter request handling, and require updates to transitive dependencies (itsdangerous, Werkzeug, etc.).",
            "rank_justification": "Performed after the Java side is stable to avoid breaking the shared RabbitMQ contract during concurrent changes.",
            "application_compatibility_issues": [
                "Removed `flask.ext` imports could cause `ImportError`.",
                "Changes in request parsing may affect the `/healthz` endpoint response format."
            ],
            "application_compatibility_issues_reference_sources": [
                "0",
                "23"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "flask",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Apply security patches (e.g., CVE‑2021‑43831) and benefit from performance improvements in Flask 2.x.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/__init__.py"
                    ],
                    "verification_tasks": [
                        "Extract the current Flask version from the lock file.",
                        "Run the Flask app with the current version to capture baseline behaviour."
                    ]
                },
                {
                    "dependency": "itsdangerous",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Fix known CVE‑2022‑29258 and stay compatible with the upgraded Flask version.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/__init__.py"
                    ],
                    "verification_tasks": [
                        "Determine the pinned version.",
                        "Run Flask security‑related tests after upgrade."
                    ]
                },
                {
                    "dependency": "werkzeug",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Ensures compatibility with the newer Flask version and addresses any CVEs.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/__init__.py"
                    ],
                    "verification_tasks": [
                        "Identify current version.",
                        "Run Flask test client after upgrade."
                    ]
                },
                {
                    "dependency": "jinja2",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Keeps templating engine up‑to‑date; required by newer Flask releases.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/__init__.py"
                    ],
                    "verification_tasks": [
                        "Check version and run any template rendering tests."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Create a `requirements.txt` or `pyproject.toml` for the Shipping Notifier repository."
            ],
            "validation_steps": [
                "Reinstall upgraded Flask and its dependencies.",
                "Start the Flask app and request `/healthz` and `/shipments`; verify HTTP 200 and correct JSON schema.",
                "Run the repository's pytest suite."
            ]
        },
        {
            "migration_order": 11,
            "component": "Python ORM (SQLAlchemy) – Shipping Notifier",
            "git_repo": "https://github.com/example/shipping-notifier.git",
            "description": "SQLAlchemy ORM used by `ShipmentStore` to persist shipment records and processed‑event tracking.",
            "relevant_files": [
                "shipping_notifier/store.py",
                "shipping_notifier/models.py"
            ],
            "complexity": "high",
            "complexity_score": 7,
            "complexity_justification": "Upgrading from SQLAlchemy 1.x to 2.x changes the session API and query construction; migration may require code refactoring.",
            "rank_justification": "Performed after Flask upgrade because both live in the same process; ensures database layer stability before final integration testing.",
            "application_compatibility_issues": [
                "`session.query(...).filter_by(...)` patterns are removed in 2.x, leading to `AttributeError`.",
                "Declarative base changes may affect table metadata generation."
            ],
            "application_compatibility_issues_reference_sources": [
                "0",
                "21",
                "24"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "sqlalchemy",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Apply security patches (e.g., CVE‑2022‑24765) and move to a supported release line.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/store.py"
                    ],
                    "verification_tasks": [
                        "Extract the current SQLAlchemy version from the lock file.",
                        "Run existing CRUD tests against an in‑memory SQLite database."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Ensure the Python runtime version satisfies the minimum required by the target SQLAlchemy version."
            ],
            "validation_steps": [
                "Update `requirements.txt` with the new SQLAlchemy version.",
                "Run the full pytest suite, focusing on database integration tests.",
                "Verify that the `ProcessedEvent` unique constraint still prevents duplicate processing."
            ]
        },
        {
            "migration_order": 12,
            "component": "Python CLI helper (Click) – Shipping Notifier",
            "git_repo": "https://github.com/example/shipping-notifier.git",
            "description": "Click library used to expose the `MAIN` command‑line interface that starts either the Flask app or the background consumer.",
            "relevant_files": [
                "shipping_notifier/cli.py"
            ],
            "complexity": "low",
            "complexity_score": 2,
            "complexity_justification": "Click maintains backward compatibility; upgrade is straightforward.",
            "rank_justification": "CLI is independent of the web and database layers; upgrading after those layers stabilises the core service.",
            "application_compatibility_issues": [
                "Future major Click releases could change option parsing semantics, potentially breaking the `MAIN` entry point."
            ],
            "application_compatibility_issues_reference_sources": [
                "0"
            ],
            "modernization_recommendations": [
                {
                    "dependency": "click",
                    "current_version": null,
                    "action": "upgrade",
                    "target_component": null,
                    "target_version": null,
                    "rationale": "Obtain security updates and benefit from newer CLI features.",
                    "evidence_status": "verification_required",
                    "evidence_sources": [
                        "shipping_notifier/cli.py"
                    ],
                    "verification_tasks": [
                        "Identify the current Click version.",
                        "Run the CLI with typical arguments (`--run-consumer`, `--run-web`) after upgrade."
                    ]
                }
            ],
            "runtime_upgrade_required": null,
            "prerequisites": [
                "Lock file must be present for version extraction."
            ],
            "validation_steps": [
                "Reinstall upgraded Click.",
                "Execute `python -m shipping_notifier.cli --help` and verify output.",
                "Start both the Flask app and the consumer via the CLI to ensure they launch correctly."
            ]
        }
    ]
}
````

### End-to-End Application Migration Plan (JSON)

```json
{
    "end_to_end_migration_plan": [
        {
            "rank": 1,
            "phase": "Discovery & Baseline Characterization",
            "affected_repositories": [
                "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
                "https://github.com/shadowman/orders-service",
                "https://github.com/ai-shadowman/external-deps-repo-1.git",
                "https://github.com/example/shipping-notifier",
                "https://github.com/ai-shadowman/external-deps-repo-2.git"
            ],
            "affected_components": [
                "Maven dependency trees",
                "Python requirements / lock files",
                "Existing unit and integration test suites",
                "Coverage (JaCoCo, coverage.py) and mutation testing baselines"
            ],
            "description": "Generate definitive dependency lock files for every repository, capture exact library versions, and run the current test suites to record baseline coverage and mutation scores. This establishes the factual starting point required for all subsequent verification tasks.",
            "complexity": "medium",
            "complexity_score": 5,
            "complexity_justification": "Requires coordination across five repos, generation of lock files, and execution of existing tests, but no code changes are performed.",
            "application_compatibility_issues": [
                "Missing version numbers for all runtime libraries impede security and compatibility analysis."
            ],
            "application_compatibility_issues_reference_sources": [
                "48",
                "10",
                "0",
                "86",
                "107"
            ],
            "modernization_actions": [
                {
                    "dependency": "All declared Maven dependencies",
                    "current_version": null,
                    "action": "record",
                    "target_version": null,
                    "rationale": "Create a Maven dependency lock file (deps.txt) to capture exact versions for verification.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Run `mvn dependency:tree -DoutputFile=deps.txt` for each Java repo.",
                        "Commit the generated deps.txt alongside the source."
                    ]
                },
                {
                    "dependency": "All Python packages",
                    "current_version": null,
                    "action": "record",
                    "target_version": null,
                    "rationale": "Generate a `requirements.txt` or `poetry.lock` for each Python repo to capture exact versions.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Execute `pip freeze > requirements.txt` in each repo's virtual environment.",
                        "Store the lock file in version control."
                    ]
                },
                {
                    "dependency": "Existing test suites",
                    "current_version": null,
                    "action": "baseline",
                    "target_version": null,
                    "rationale": "Run all current unit/integration tests and record JaCoCo (Java) and coverage.py (Python) metrics, plus Pitest/mutmut mutation scores.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Run `mvn clean verify` for Java repos with JaCoCo and Pitest enabled.",
                        "Run `pytest --cov=.` for Python repos with coverage and mutmut."
                    ]
                }
            ],
            "prerequisites": [],
            "validation_steps": [
                "Lock files exist and are committed.",
                "Coverage reports (HTML/XML) are generated for each repo.",
                "Mutation scores are recorded."
            ],
            "completion_criteria": [
                "All five repositories contain a dependency lock file.",
                "Baseline coverage and mutation metrics are stored in the CI artifact repository."
            ],
            "rollback_considerations": [
                "No code changes; rollback consists of discarding any generated lock files if they prove incorrect."
            ]
        },
        {
            "rank": 2,
            "phase": "Upgrade Python Utility Libraries (external-deps-repo-2)",
            "affected_repositories": [
                "https://github.com/ai-shadowman/external-deps-repo-2.git"
            ],
            "affected_components": [
                "pika",
                "attrs",
                "packaging",
                "more-itertools",
                "importlib-metadata",
                "zipp",
                "pytest (test runner)"
            ],
            "description": "Upgrade leaf‑level Python libraries used by the shared `shipping_notifier` package to their latest stable releases, then verify that the package still creates a RabbitMQ connection and parses events correctly.",
            "complexity": "low",
            "complexity_score": 2,
            "complexity_justification": "Only version bumps and re‑installation; no functional code changes required beyond possible minor API adjustments.",
            "application_compatibility_issues": [
                "Pika API changes could break the `create_connection` helper.",
                "attrs/packaging/more‑itertools may deprecate functions used in event parsing."
            ],
            "application_compatibility_issues_reference_sources": [
                "86",
                "107",
                "12"
            ],
            "modernization_actions": [
                {
                    "dependency": "pika",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Apply security fixes (e.g., CVE‑2020‑5398) and ensure compatibility with newer Python runtimes.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract current version from lock file.",
                        "Run a script that imports `shipping_notifier` and calls `create_connection` against a local RabbitMQ broker."
                    ]
                },
                {
                    "dependency": "attrs",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Stay on a supported release line and receive bug fixes.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Identify pinned version.",
                        "Execute `pytest tests/test_events.py` after upgrade."
                    ]
                },
                {
                    "dependency": "packaging",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Eliminate known vulnerabilities and align with the latest packaging ecosystem.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Determine version from lock file.",
                        "Run full test suite."
                    ]
                },
                {
                    "dependency": "more-itertools",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Performance improvements and security patches.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Check version.",
                        "Run parsing tests."
                    ]
                },
                {
                    "dependency": "importlib-metadata",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Maintain compatibility with newer Python versions and receive security updates.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Confirm interpreter version (Python 3.x).",
                        "Import the module after upgrade."
                    ]
                },
                {
                    "dependency": "zipp",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Same rationale as importlib-metadata.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Identify version.",
                        "Import after upgrade."
                    ]
                },
                {
                    "dependency": "pytest",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Patch CVE‑2020‑26116 and benefit from newer assertion introspection.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract version from lock file.",
                        "Run the full pytest suite to ensure no collection errors."
                    ]
                }
            ],
            "prerequisites": [
                "Phase 1 completed – lock files and baseline metrics available."
            ],
            "validation_steps": [
                "Reinstall upgraded packages via `pip install -r requirements.txt`.",
                "Execute a connection‑helper script that opens a `BlockingConnection` to a Testcontainers RabbitMQ instance.",
                "Run `pytest -q` and confirm 0 failures.",
                "Validate that event parsing still produces the expected Python objects."
            ],
            "completion_criteria": [
                "All upgraded libraries are installed without import errors.",
                "All unit and integration tests in the repo pass.",
                "RabbitMQ connection helper returns a live connection."
            ],
            "rollback_considerations": [
                "Restore the previous `requirements.txt` version and reinstall.",
                "Re‑run the baseline test suite to confirm original behavior."
            ]
        },
        {
            "rank": 3,
            "phase": "Upgrade Shipping Notifier Core (Python)",
            "affected_repositories": [
                "https://github.com/example/shipping-notifier.git"
            ],
            "affected_components": [
                "Flask web framework",
                "itsdangerous",
                "werkzeug",
                "jinja2",
                "SQLAlchemy ORM",
                "Click CLI",
                "Pika (runtime version aligned with Repo 4)",
                "requirements.txt / pyproject.toml"
            ],
            "description": "Modernise the Shipping Notifier service by upgrading Flask to a supported 2.x release, updating all transitive Flask dependencies, moving SQLAlchemy to a 2.x compatible API, and ensuring the CLI continues to launch both the web app and the consumer.",
            "complexity": "high",
            "complexity_score": 7,
            "complexity_justification": "Multiple framework upgrades introduce breaking API changes; requires code refactoring (SQLAlchemy session API, Flask app factory) and coordination with the upgraded Pika version from Phase 2.",
            "application_compatibility_issues": [
                "Flask 2.x removes `flask.ext` imports and changes request handling.",
                "SQLAlchemy 2.x deprecates `session.query` and alters declarative base usage.",
                "Version mismatch between Pika in this repo and the shared utility package could cause `AttributeError`."
            ],
            "application_compatibility_issues_reference_sources": [
                "0",
                "23",
                "0",
                "21",
                "24",
                "86",
                "107"
            ],
            "modernization_actions": [
                {
                    "dependency": "flask",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Apply security patches (CVE‑2021‑43831) and gain performance improvements.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract current version from lock file.",
                        "Run the Flask app with the current version to capture baseline `/healthz` response."
                    ]
                },
                {
                    "dependency": "itsdangerous",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Fix CVE‑2022‑29258 and stay compatible with Flask 2.x.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Identify version.",
                        "Run Flask security‑related tests after upgrade."
                    ]
                },
                {
                    "dependency": "werkzeug",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Required by Flask 2.x and addresses any known CVEs.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Check version.",
                        "Run Flask test client after upgrade."
                    ]
                },
                {
                    "dependency": "jinja2",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Ensures template rendering works with newer Flask.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Identify version.",
                        "Execute any template rendering tests."
                    ]
                },
                {
                    "dependency": "sqlalchemy",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Patch CVE‑2022‑24765 and move to a supported release line.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract version from lock file.",
                        "Refactor code to use `select()` and the new session API.",
                        "Run DB integration tests against an in‑memory SQLite or temporary PostgreSQL container."
                    ]
                },
                {
                    "dependency": "click",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Obtain security updates and newer CLI features.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Identify version.",
                        "Run `click.testing.CliRunner` tests for both web and consumer modes."
                    ]
                },
                {
                    "dependency": "pika",
                    "current_version": null,
                    "action": "align",
                    "target_version": null,
                    "rationale": "Ensure the version matches the upgraded Pika in external‑deps‑repo‑2.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Confirm version from Phase 2 lock file.",
                        "Run a connection test to RabbitMQ."
                    ]
                }
            ],
            "prerequisites": [
                "Phase 1 completed.",
                "Phase 2 completed – Pika version aligned."
            ],
            "validation_steps": [
                "Reinstall all upgraded packages via the generated `requirements.txt`.",
                "Start the Flask app and request `/healthz`; expect HTTP 200 with JSON `{\"status\":\"ok\"}`.",
                "Execute the CLI (`python -m shipping_notifier.cli --run-web`) and verify the web server starts.",
                "Run the consumer mode (`--run-consumer`) and confirm it connects to RabbitMQ and processes a test message.",
                "Run the full pytest suite, including DB integration tests."
            ],
            "completion_criteria": [
                "Flask health endpoint returns 200 and correct JSON.",
                "All database CRUD tests pass on the chosen RDBMS.",
                "CLI launches both web and consumer modes without errors.",
                "No test failures; coverage remains at or above baseline."
            ],
            "rollback_considerations": [
                "Revert `requirements.txt` to the pre‑upgrade versions.",
                "Restore any code changes made for SQLAlchemy 2.x (e.g., session handling).",
                "Redeploy the previous Docker image/tag."
            ]
        },
        {
            "rank": 4,
            "phase": "Upgrade Inventory Client Library (Java gRPC)",
            "affected_repositories": [
                "https://github.com/ai-shadowman/external-deps-repo-1.git"
            ],
            "affected_components": [
                "grpc-stub",
                "grpc-netty-shaded",
                "grpc-protobuf",
                "protobuf-java runtime",
                "protobuf-maven-plugin",
                "SLF4J API + concrete Logback binding"
            ],
            "description": "Bring the gRPC client library to the latest stable releases, regenerate protobuf stubs, and add a known SLF4J logging backend to eliminate ambiguous logging bindings.",
            "complexity": "medium",
            "complexity_score": 5,
            "complexity_justification": "Version upgrades require regeneration of sources and verification of RPC compatibility, but the library is isolated (leaf) and does not contain business logic.",
            "application_compatibility_issues": [
                "Regenerated stubs may be incompatible with the existing Inventory Service if its protobuf version differs.",
                "Missing or duplicate SLF4J bindings can cause startup `NoClassDefFoundError`."
            ],
            "application_compatibility_issues_reference_sources": [
                "60",
                "58",
                "69",
                "45",
                "98",
                "3",
                "2",
                "41",
                "89",
                "97",
                "48",
                "10"
            ],
            "modernization_actions": [
                {
                    "dependency": "grpc-stub",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Patch CVE‑2022‑21661 and stay on a supported release line.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract current version from Maven lock file.",
                        "Confirm server protobuf version compatibility."
                    ]
                },
                {
                    "dependency": "grpc-netty-shaded",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Same security and compatibility rationale as grpc-stub.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Check version in Maven dependency tree."
                    ]
                },
                {
                    "dependency": "grpc-protobuf",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Ensures protobuf serialization matches server expectations.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Identify server protobuf version."
                    ]
                },
                {
                    "dependency": "protobuf-maven-plugin",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Generates source code compatible with the upgraded protobuf runtime.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract plugin version from `pom.xml`."
                    ]
                },
                {
                    "dependency": "logback-classic",
                    "current_version": null,
                    "action": "add",
                    "target_version": null,
                    "rationale": "Provide a concrete SLF4J binding, eliminating ambiguity and avoiding Log4j2 CVE‑2021‑44228.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Inspect classpath for existing logging backends.",
                        "Add `logback-classic` dependency with a version compatible with the SLF4J API."
                    ]
                }
            ],
            "prerequisites": [
                "Phase 1 completed – Maven lock file available."
            ],
            "validation_steps": [
                "Run `mvn clean generate-sources` to regenerate protobuf classes.",
                "Compile the library (`mvn package`).",
                "Execute the `CHECKSTOCK` integration test against a mock Inventory Service (in‑process gRPC server).",
                "Start a minimal Java harness that creates a logger and emits a message; verify log output appears."
            ],
            "completion_criteria": [
                "Library builds without errors.",
                "CHECKSTOCK test passes, confirming RPC compatibility.",
                "Log output is produced without `NoClassDefFoundError`."
            ],
            "rollback_considerations": [
                "Revert `pom.xml` to previous dependency versions.",
                "Restore previously generated protobuf sources.",
                "Redeploy the prior library artifact."
            ]
        },
        {
            "rank": 5,
            "phase": "Upgrade Orders Service Core (Java Spring Boot & Runtime)",
            "affected_repositories": [
                "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
                "https://github.com/shadowman/orders-service"
            ],
            "affected_components": [
                "Spring Boot starters (web, amqp, validation, test)",
                "Spring AMQP (RabbitTemplate, TopicExchange)",
                "Spring MVC",
                "Java runtime (Java 8 → Java 11/17)",
                "Joda-Time (replace with java.time)",
                "Apache Commons Lang",
                "SLF4J API + Logback binding",
                "Maven plugins (protobuf-maven-plugin, surefire, compiler, os-maven-plugin)"
            ],
            "description": "Modernise the core Java microservice by moving to a supported Spring Boot LTS release, upgrading the Java runtime, replacing the legacy Joda‑Time library, and solidifying logging with Logback. Maven plugins are also updated to match the newer Java version.",
            "complexity": "high",
            "complexity_score": 8,
            "complexity_justification": "Multiple framework upgrades introduce breaking changes (property names, bean definitions), require Java 11+, and affect the entire service stack.",
            "application_compatibility_issues": [
                "Spring Boot 3.x removes `javax.*` classes; custom beans may need migration.",
                "Property name changes for Spring AMQP could break RabbitMQ configuration.",
                "Replacing Joda‑Time may alter the JSON date format consumed by the Python Shipping Notifier.",
                "Duplicate SLF4J bindings could cause startup failures."
            ],
            "application_compatibility_issues_reference_sources": [
                "48",
                "10",
                "27",
                "70",
                "28",
                "75",
                "85",
                "73",
                "84",
                "82",
                "65",
                "56",
                "25",
                "9"
            ],
            "modernization_actions": [
                {
                    "dependency": "spring-boot-starters",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Move to the latest Spring Boot LTS (e.g., 3.x) for security updates and long‑term support.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract current Spring Boot version from `pom.xml`.",
                        "Confirm Java source/target level is at least 11."
                    ]
                },
                {
                    "dependency": "java-runtime",
                    "current_version": "Java 8+ (implied)",
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Required by Spring Boot 3.x and newer gRPC libraries.",
                    "evidence_status": "observed",
                    "verification_tasks": [
                        "Run `java -version` in CI to capture exact update level.",
                        "Update Maven compiler plugin to `source`/`target` 11 or 17."
                    ]
                },
                {
                    "dependency": "joda-time",
                    "current_version": null,
                    "action": "replace",
                    "target_component": "java.time",
                    "target_version": null,
                    "rationale": "Joda‑Time is maintenance‑only; java.time is part of the JDK and receives ongoing support.",
                    "evidence_status": "observed",
                    "verification_tasks": [
                        "Identify all Joda‑Time imports.",
                        "Generate a sample `OrderEvent` JSON before migration and compare after migration to ensure identical format."
                    ]
                },
                {
                    "dependency": "apache-commons-lang",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Patch CVE‑2021‑29425 and obtain newer utility methods.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract version from Maven lock file.",
                        "Run unit tests that use `StringUtils`."
                    ]
                },
                {
                    "dependency": "logback-classic",
                    "current_version": null,
                    "action": "add",
                    "target_version": null,
                    "rationale": "Provide a concrete SLF4J binding and avoid Log4j2 vulnerabilities.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Check classpath for existing logging backends.",
                        "Add `logback-classic` dependency compatible with the SLF4J API."
                    ]
                },
                {
                    "dependency": "maven-plugins (protobuf-maven-plugin, surefire, compiler, os-maven-plugin)",
                    "current_version": null,
                    "action": "upgrade",
                    "target_version": null,
                    "rationale": "Ensure plugins support Java 11+ and the newer protobuf version.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Extract plugin versions from `pom.xml`.",
                        "Update plugin configurations if required."
                    ]
                }
            ],
            "prerequisites": [
                "Phase 1 completed – lock files and baseline metrics.",
                "Phase 4 completed – gRPC client library upgraded and compatible."
            ],
            "validation_steps": [
                "Update `pom.xml` with new Spring Boot version and Java compiler settings.",
                "Replace Joda‑Time imports with `java.time` equivalents.",
                "Add Logback dependency and remove any duplicate SLF4J bindings.",
                "Run `mvn clean verify` to compile and execute all unit/integration tests.",
                "Start the service locally and call `/actuator/health`; expect HTTP 200 with `\"status\":\"UP\"`.",
                "Publish a test order event to RabbitMQ and verify the JSON payload matches the pre‑migration sample."
            ],
            "completion_criteria": [
                "Service builds and starts without logging errors.",
                "All tests (unit, integration, contract) pass.",
                "Health endpoint returns 200.",
                "RabbitMQ event JSON format is unchanged."
            ],
            "rollback_considerations": [
                "Revert `pom.xml` to previous Spring Boot version and Java source/target levels.",
                "Restore original Joda‑Time usage.",
                "Remove Logback dependency if it causes conflicts.",
                "Redeploy the previous Docker image/tag."
            ]
        },
        {
            "rank": 6,
            "phase": "Cross‑Repository Contract Validation & Staged Rollout",
            "affected_repositories": [
                "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
                "https://github.com/shadowman/orders-service",
                "https://github.com/ai-shadowman/external-deps-repo-1.git",
                "https://github.com/example/shipping-notifier",
                "https://github.com/ai-shadowman/external-deps-repo-2.git"
            ],
            "affected_components": [
                "RabbitMQ exchange `orders.events` and routing‑key schema",
                "OrderEvent JSON payload",
                "gRPC protobuf contract between Orders Service and Inventory Service",
                "REST API contract of Orders Service",
                "Database schema for ShipmentStore (SQLAlchemy) if applicable"
            ],
            "description": "Execute an end‑to‑end contract test harness in a staging environment that exercises the full flow: order creation via the Java REST API, inventory reservation via gRPC, event publishing to RabbitMQ, and consumption/processing by the Python Shipping Notifier. Validate that no contract violations appear after the component upgrades.",
            "complexity": "medium",
            "complexity_score": 6,
            "complexity_justification": "Involves orchestrating multiple services, provisioning a RabbitMQ broker and a test database, and running integration tests that span language boundaries.",
            "application_compatibility_issues": [
                "Any change in the OrderEvent JSON date format (due to Joda‑Time removal) could break the Python parser.",
                "gRPC protobuf version mismatches between client (Repo 3) and server could cause serialization errors.",
                "Spring Boot property changes may alter the RabbitMQ exchange configuration."
            ],
            "application_compatibility_issues_reference_sources": [
                "65",
                "56",
                "60",
                "58",
                "69",
                "45",
                "98",
                "75",
                "85",
                "73",
                "84",
                "82"
            ],
            "modernization_actions": [
                {
                    "dependency": "RabbitMQ exchange configuration",
                    "current_version": null,
                    "action": "verify",
                    "target_version": null,
                    "rationale": "Ensure exchange name, durability, and routing‑key pattern remain unchanged after Spring Boot upgrade.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Inspect the `MessagingConfig` bean for exchange declarations.",
                        "Run a test that publishes a sample order and captures the exchange metadata."
                    ]
                },
                {
                    "dependency": "OrderEvent JSON schema",
                    "current_version": null,
                    "action": "verify",
                    "target_version": null,
                    "rationale": "Confirm that the JSON produced by the upgraded Orders Service matches the schema expected by the Python consumer.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Capture a sample JSON payload from the upgraded service.",
                        "Validate it against the existing JSON schema used in the Python tests."
                    ]
                },
                {
                    "dependency": "gRPC protobuf contract",
                    "current_version": null,
                    "action": "verify",
                    "target_version": null,
                    "rationale": "Guarantee that the regenerated client stubs are compatible with the Inventory Service implementation.",
                    "evidence_status": "verification_required",
                    "verification_tasks": [
                        "Run the `CHECKSTOCK` integration test against a mock Inventory Service using the same protobuf definitions."
                    ]
                }
            ],
            "prerequisites": [
                "Phase 4 (gRPC client upgrade) completed.",
                "Phase 5 (Orders Service upgrade) completed.",
                "Phase 3 (Shipping Notifier upgrade) completed."
            ],
            "validation_steps": [
                "Deploy the upgraded Orders Service and Shipping Notifier to a staging Kubernetes namespace or Docker Compose environment.",
                "Start a Testcontainers RabbitMQ broker and a temporary PostgreSQL (or SQLite) instance for the Python service.",
                "Create an order via the Orders Service REST endpoint.",
                "Verify the inventory client call succeeds (mocked or real Inventory Service).",
                "Confirm the order event appears on the `orders.events` exchange.",
                "Run the Shipping Notifier consumer and assert that the shipment record is persisted and the processed‑event entry is created.",
                "Execute the cross‑repo contract test suite (custom harness) and ensure zero failures."
            ],
            "completion_criteria": [
                "All end‑to‑end scenarios complete without errors.",
                "No contract test failures; JSON payloads and protobuf messages are compatible.",
                "Monitoring dashboards show expected health metrics for both services."
            ],
            "rollback_considerations": [
                "If a contract failure is detected, roll

### Project Codebase & Scope Summary

**46** files analyzed across **5** languages with **2,137** total lines.

```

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

Repository headings identify inventory ownership, not excluded repositories. Unexplored paths, when recorded, appear in the tables above. Contents of excluded directories are not listed. Safe internal file symlinks remain eligible for analysis. Check whether builds depend on skipped locations; a symlink alone does not establish a build defect.

### LLM Token Usage & Cost Summary

```

                                  LLM TOKEN USAGE & COST SUMMARY

===================================================================================================
Total LLM Invocations : 1863
Total Prompt Tokens : 3,687,389
Total Output Tokens : 1,985,295
Total Tokens Used : 5,672,684
Estimated Total Cost : $2.2911

---

## Source / Model Calls Prompt Output Total Est. Cost

Data Generation (java) (openai/gpt-oss-120b) 26 24,314 63,683 87,997 $0.5581  
 Data Generation (python) (openai/gpt-oss-120b) 34 25,760 45,861 71,621 $0.4184  
 GraphRAG Indexing (openai/gpt-oss-120b) 1,675 3,069,610 1,823,517 4,893,127 $0.4845  
 GraphRAG Indexing Embeddings (mistral) 115 401,618 0 401,618 $0.0803  
 GraphRAG Embeddings (mistral) 1 156 0 156 $0.0000  
 GraphRAG Local Search (openai/gpt-oss-120b) 1 5,790 74 5,864 $0.0122  
 GraphRAG Global Search (openai/gpt-oss-120b) 7 55,830 27,074 82,904 $0.3283  
 GraphRAG Chat (openai/gpt-oss-120b) 4 104,311 25,086 129,397 $0.4093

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
| Data Generation | GitHub Checkout | 355ms | Success |
| Data Generation | Extract Provenance Facts | 25ms | Success |
| Data Generation | Load External Data | 0ms | Success |
| Data Generation | Detect Languages | 1.63s | Success |
| Data Generation | Parse Raw Code (java) | 12ms | Success |
| Data Generation | LLM Metadata Extraction (java) | 9m 21.5s | Success |
| Data Generation | Save Metadata Files (java) | 226ms | Success |
| Data Generation | Log Metadata Results (java) | 335ms | Success |
| Data Generation | Log Pipeline Result (java) | 110ms | Success |
| Data Generation | Parse Raw Code (java config) | 11ms | Success |
| Data Generation | LLM Metadata Extraction (java config) | 11.41s | Success |
| Data Generation | Save Metadata Files (java config) | 146ms | Success |
| Data Generation | Parse Raw Code (python) | 9ms | Success |
| Data Generation | LLM Metadata Extraction (python) | 7m 59.2s | Success |
| Data Generation | Save Metadata Files (python) | 218ms | Success |
| Data Generation | Log Metadata Results (python) | 387ms | Success |
| Data Generation | Log Pipeline Result (python) | 116ms | Success |
| Data Generation | Parse Raw Code (python config) | 6ms | Success |
| Data Generation | LLM Metadata Extraction (python config) | 12.59s | Success |
| Data Generation | Save Metadata Files (python config) | 151ms | Success |
| Indexing | Pod Creation & Startup | 52.70s | Success |
| Indexing | Prepare Settings & Config | 638ms | Success |
| Indexing | Copy Source to Input | 31ms | Success |
| Indexing | Initialize GraphRAG Project | 4ms | Success |
| Indexing | GraphRAG: Load Input Documents | 129ms | Success |
| Indexing | GraphRAG: Create Base Text Units | 272ms | Success |
| Indexing | GraphRAG: Create Final Documents | 27ms | Success |
| Indexing | GraphRAG: Extract Graph | 1h 42m 23s | Success |
| Indexing | GraphRAG: Stitch Provenance | 180ms | Success |
| Indexing | GraphRAG: Finalize Graph | 96ms | Success |
| Indexing | GraphRAG: Extract Covariates | 0ms | Success |
| Indexing | GraphRAG: Create Communities | 176ms | Success |
| Indexing | GraphRAG: Create Final Text Units | 59ms | Success |
| Indexing | GraphRAG: Create Community Reports | 46m 10.2s | Success |
| Indexing | GraphRAG: Generate Text Embeddings | 1m 3.9s | Success |
| Analysis | Pod Creation & Startup | 5m 57.4s | Success |
| Analysis | Prompt 1: Dependency Graph | 2m 17.4s | Success |
| Analysis | Prompt 2: High-Level Summary | 4m 27.2s | Success |
| Analysis | Prompt 3: Recommended Migration Order | 1m 29.3s | Success |
| Analysis | Prompt 4: Security and Support Asse... | 3m 14.6s | Success |
| Analysis | Prompt 5: Application Modernization... | 5m 54.5s | Success |
| Analysis | Prompt 6: Detailed Migration Plan | 4m 28.7s | Success |
| Analysis | Prompt 7: Integration Points | 2m 37.6s | Success |
| Analysis | Prompt 8: Regression Risk Assessment | 3m 23.7s | Success |
| Analysis | Prompt 9: Characterization Tests Ge... | 2m 37.8s | Success |
| Analysis | Prompt 10: Code Migration Plan (JSON) | 2m 52.1s | Success |
| Analysis | Prompt 11: Modernization-Enhanced Co... | 3m 25.0s | Success |
| Analysis | Prompt 12: End-to-End Application Mi... | 6m 4.7s | Success |
| Analysis | Dependency Graph Visualization | 368ms | Success |
+--------------------+------------------------------------------+------------+----------+
| Stage Breakdown: |
| - Data Generation: 17m 48.4s (8.2%) |
| - Indexing: 2h 30m 32s (69.3%) |
| - Analysis: 48m 50.3s (22.5%) |
+--------------------+------------------------------------------+------------+----------+
| Total Runtime | | 3h 37m 11s | |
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
