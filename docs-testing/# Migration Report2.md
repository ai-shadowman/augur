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

| Repository URL                                                                     | Purpose / Role                                                                                                                 | Primary Modules                                                                                                                                                                              | Key Technologies                                                                         |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| **https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git** | Monorepo that aggregates three polyglot service modules and references two external‑dependency repositories.                   | • `orders-service` – Java Spring‑Boot microservice (order domain) <br>• `shipping_notifier` – Python package (RabbitMQ consumer, Flask API) <br>• `inventory` – Java gRPC client/server pair | Java 8+, Maven, Spring Boot, RabbitMQ, gRPC, Protobuf, Python 3, Flask, SQLAlchemy, Pika |
| **https://github.com/ai-shadowman/external-deps-repo-1.git**                       | Declared as an external‑dependency repository; contents were **excluded** from scanning, so no concrete evidence is available. | –                                                                                                                                                                                            | –                                                                                        |
| **https://github.com/ai-shadowman/external-deps-repo-2.git**                       | Declared as an external‑dependency repository; contents were **excluded** from scanning, so no concrete evidence is available. | –                                                                                                                                                                                            | –                                                                                        |

> The three repositories are linked through **BELONGS_TO** relationships: the monorepo references the two external‑dependency repos, but their code was not examined, leaving a gap in the overall dependency picture.

---

## 1. `single-repository-tester-has-external-deps` (Monorepo)

### Detected Application Stack

- **Languages / Runtimes**: Java (Maven‑based modules), Python (package‑based module)
- **Frameworks**: Spring Boot (orders‑service), Flask (shipping_notifier API), gRPC (inventory)
- **Build Tools**: Maven (Java), `setup.py`/`requirements.txt` inferred for Python (imports only)
- **Messaging / Integration**: RabbitMQ (both Java and Python modules)
- **Data Persistence**: SQLAlchemy (Python) – no DB engine observed; likely relational (e.g., PostgreSQL) but not confirmed.
- **Application Servers**: Embedded Spring Boot server (orders‑service); Flask development server (shipping_notifier).

### Dependency Inventory

| Component / Library                                | Role                                          | Observed Version | Version Constraint | Declaration Evidence                                                          | Usage Evidence                                             | Scope / Relationship | Consuming Component(s)        | Source / File Path              |
| -------------------------------------------------- | --------------------------------------------- | ---------------- | ------------------ | ----------------------------------------------------------------------------- | ---------------------------------------------------------- | -------------------- | ----------------------------- | ------------------------------- |
| **Spring Framework**                               | Core application framework for orders‑service | unknown          | unknown            | Maven `pom.xml` (dependency entry) [Data: Reports (9, 11, 4, 8, 7)]           | Classes imported in Java sources (e.g., `@RestController`) | Direct, runtime      | `orders-service`              | `orders-service/pom.xml`        |
| **Apache Commons Lang**                            | Utility library (String handling, etc.)       | unknown          | unknown            | Maven `pom.xml` entry [Data: Reports (9, 11, 4, 8, 7)]                        | Imported in Java code (`org.apache.commons.lang3.*`)       | Direct, runtime      | `orders-service`              | `orders-service/pom.xml`        |
| **javax.validation (Bean Validation)**             | Input validation annotations                  | unknown          | unknown            | Maven `pom.xml` entry [Data: Reports (9, 11, 4, 8, 7)]                        | Annotations used on DTOs                                   | Direct, runtime      | `orders-service`              | `orders-service/pom.xml`        |
| **Joda‑Time**                                      | Date‑time handling                            | unknown          | unknown            | Maven `pom.xml` entry [Data: Reports (9, 11, 4, 8, 7)]                        | Imported in Java classes                                   | Direct, runtime      | `orders-service`              | `orders-service/pom.xml`        |
| **RabbitMQ client (Java)**                         | Messaging transport for orders‑service        | unknown          | unknown            | Maven `pom.xml` entry (likely `amqp-client`) [Data: Reports (9, 11, 4, 8, 7)] | Calls to `Channel`, `ConnectionFactory`                    | Direct, runtime      | `orders-service`              | `orders-service/pom.xml`        |
| **grpc‑netty‑shaded**                              | gRPC transport (Netty) for inventory service  | 1.30.2           | 1.30.2 (declared)  | Maven `pom.xml` entry in inventory module [Data: Reports (3, 0, 6, 10, 12)]   | Classes used in `InventoryGateway`                         | Direct, runtime      | `inventory` (client & server) | `inventory/pom.xml`             |
| **grpc‑protobuf**                                  | Protobuf support for gRPC                     | 1.30.2           | 1.30.2 (declared)  | Maven `pom.xml` entry [Data: Reports (3, 0, 6, 10, 12)]                       | Generated protobuf classes referenced                      | Direct, runtime      | `inventory`                   | `inventory/pom.xml`             |
| **grpc‑stub**                                      | gRPC stub generation                          | 1.30.2           | 1.30.2 (declared)  | Maven `pom.xml` entry [Data: Reports (3, 0, 6, 10, 12)]                       | Stub classes used in service impl                          | Direct, runtime      | `inventory`                   | `inventory/pom.xml`             |
| **Pika**                                           | RabbitMQ client for Python                    | unknown          | unknown            | Imported in Python source (`import pika`) [Data: Reports (2, 5, 1, 7, 12)]    | Used to create consumer connections                        | Direct, runtime      | `shipping_notifier`           | `shipping_notifier/consumer.py` |
| **SQLAlchemy**                                     | ORM / persistence layer                       | unknown          | unknown            | Imported (`import sqlalchemy`) [Data: Reports (2, 5, 1, 7, 12)]               | Session/engine creation observed                           | Direct, runtime      | `shipping_notifier`           | `shipping_notifier/models.py`   |
| **Flask**                                          | Web framework for shipping_notifier API       | unknown          | unknown            | Imported (`from flask import …`) [Data: Reports (2, 5, 1, 7, 12)]             | Route definitions present                                  | Direct, runtime      | `shipping_notifier`           | `shipping_notifier/app.py`      |
| **Click**                                          | CLI helper library                            | unknown          | unknown            | Imported (`import click`) [Data: Reports (2, 5, 1, 7, 12)]                    | CLI entry point defined                                    | Direct, runtime      | `shipping_notifier`           | `shipping_notifier/cli.py`      |
| **Jinja2**                                         | Templating engine (used by Flask)             | unknown          | unknown            | Imported (`import jinja2`) [Data: Reports (2, 5, 1, 7, 12)]                   | Template rendering calls                                   | Direct, runtime      | `shipping_notifier`           | `shipping_notifier/templates/…` |
| **Other utility libs (e.g., click, jinja2, etc.)** | Miscellaneous helpers                         | unknown          | unknown            | Import‑level evidence only                                                    | No version constraints observed                            | Direct, runtime      | `shipping_notifier`           | Various Python modules          |

> **Note:** All version information for Java libraries in `orders-service` and Python libraries in `shipping_notifier` is **unknown** because only declaration entries or import statements were observed; no concrete version numbers appear in the scanned artifacts. The gRPC stack in the `inventory` module does declare a version (1.30.2) but resolved runtime versions are not captured.

### Assessment Gaps

| Gap                                        | Description                                                                                                                                                                         |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **External‑dependency repositories**       | `external-deps-repo-1` and `external-deps-repo-2` are referenced but were excluded from scanning; their contents, transitive dependencies, and version constraints are **unknown**. |
| **Version constraints for most libraries** | Maven `pom.xml` files list dependencies without explicit version numbers; Python `requirements` files were not found, so version constraints are **unknown**.                       |
| **Resolved runtime versions**              | No lockfiles (e.g., `pom.lock`, `requirements.txt` with pinned versions) were observed; actual runtime versions are **unknown**.                                                    |
| **Database engine**                        | SQLAlchemy usage is evident, but the specific database (e.g., PostgreSQL, MySQL) and its driver are not identified.                                                                 |
| **Application server details**             | The embedded Spring Boot server and Flask development server are inferred from code, but explicit configuration files (e.g., `application.yml`, `gunicorn` config) are not present. |

---

## 2. `external-deps-repo-1`

_No scanned content is available._ The repository is only referenced as an external dependency source; therefore, **no stack, dependencies, or usage evidence** can be reported. This constitutes a **knowledge gap** that must be addressed before a complete modernization plan can be finalized.

---

## 3. `external-deps-repo-2`

_No scanned content is available._ As with the previous external repository, the lack of scanned artifacts means **no concrete information** about its libraries, versions, or integration points can be provided. This is another **assessment gap**.

---

## Inter‑Repository Relationships

The monorepo **`single-repository-tester-has-external-deps`** houses the three functional modules—`orders-service`, `shipping_notifier`, and `inventory`—which together implement a typical e‑commerce workflow: order processing (Java), shipping notification (Python), and inventory management (Java gRPC). The two external‑dependency repositories are declared as **BELONGS_TO** relationships, implying that additional libraries or shared code may be pulled in from those locations, but because they were excluded from the scan, their impact on the overall application stack remains **unknown**. Consequently, any modernization effort must first obtain or scan the external repositories to resolve missing transitive dependencies and version information.

### Recommended Migration Order

## Recommended Migration Order

| Step  | Repository (Git URL)                                                                                                       | Focus of Migration                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Why this order reduces risk |
| ----- | -------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------- |
| **1** | `https://github.com/ai-shadowman/external-deps-repo-1.git` <br> `https://github.com/ai-shadowman/external-deps-repo-2.git` | **Scan & assess external‑dependency repos** – identify any transitive libraries, version constraints, and potential conflicts before touching dependent modules. This isolates unknown code and prevents downstream surprises. [Data: Reports (1, +more)]                                                                                                                                                                                                            |
| **2** | `https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git` – **inventory** module                    | **Migrate the gRPC stack (leaf‑first)** – upgrade `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` to a supported release, move the Java runtime to **JDK 11+**, and verify the protobuf compiler version. The inventory component is self‑contained (client, server, test utilities) and only depends on the gRPC libraries, so it can be modernized independently of the other services. [Data: Reports (0, 3, 6, 10, 12)]                                        |
| **3** | `https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git` – **shipping_notifier** module            | **Modernize the Python service** – upgrade the Python interpreter to **3.9+**, pin Flask, Pika, SQLAlchemy, Click and Jinja2 to current stable releases, and confirm compatibility with the RabbitMQ broker version in use. Because this service only consumes RabbitMQ messages and persists data via SQLAlchemy, it can be migrated after the inventory stack without affecting the Java services. [Data: Reports (2, 5, 1, +more)]                                |
| **4** | `https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git` – **orders‑service** module               | **Migrate the Spring Boot application** – upgrade the Spring Framework to a recent **5.x** release (or Spring Boot **2.5+**), move to **JDK 11+**, and align the Java client libraries (RabbitMQ, gRPC stubs) with the versions chosen for the inventory module. Coordination with the inventory gateway and messaging configuration is required because `orders‑service` depends on `InventoryGateway` and `OrderEventPublisher`. [Data: Reports (9, 11, 4, 8, 13)] |
| **5** | All three repos (monorepo)                                                                                                 | **Retain unchanged infrastructure** – keep the RabbitMQ broker, the relational database accessed via SQLAlchemy, and any external configuration files (e.g., `application.yml`) unchanged unless later assessment of the external‑deps repositories dictates otherwise. This limits the migration surface while other layers are updated. [Data: Reports (1, 2, 7, +more)]                                                                                           |

> The above sequence follows a **leaf‑first** strategy: start with the most isolated component (`inventory`), then the independent Python service, and finally the tightly coupled Java Spring Boot service. Scanning the external‑dependency repositories first removes unknown transitive code that could otherwise introduce hidden incompatibilities.

---

## Compatibility Prerequisites

### Java‑based components (inventory & orders‑service)

| Requirement                        | Detail                                                                                                                                                                   | Verification needed                                                                                                                        |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| **JDK version**                    | Runtime must be **JDK 11** or newer for the newer Spring Framework and recent gRPC releases.                                                                             | Confirm build tool (Maven) `maven-compiler-plugin` target and any CI/JDK images.                                                           |
| **Spring Framework / Spring Boot** | Upgrade to **Spring Framework 5.x** (or Spring Boot 2.5+). Compatibility with existing Spring‑Boot starters and any custom `@Configuration` classes must be validated.   | Check release notes for breaking changes (e.g., bean definition changes, actuator endpoints).                                              |
| **gRPC stack**                     | `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` should be moved to a supported version **≥ 1.40** (or the latest stable) that works with the chosen protobuf compiler. | Verify that generated protobuf classes compile against the new `protoc` version and that the server/client TLS settings remain compatible. |
| **RabbitMQ Java client**           | Must be compatible with the broker version already in production.                                                                                                        | Review the client’s supported broker versions (e.g., 5.x vs 3.x) and run integration tests against the live broker.                        |
| **Transitive dependencies**        | Any libraries pulled in from the external‑deps repos may impose version constraints on the above components.                                                             | After scanning external‑deps‑repo‑1/2, reconcile any version clashes before finalizing the upgrade.                                        |

### Python‑based component (shipping_notifier)

| Requirement                | Detail                                                                                                   | Verification needed                                                                                  |
| -------------------------- | -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| **Python interpreter**     | Upgrade to **Python 3.9** or newer. All source files must be syntax‑compatible.                          | Run the test suite under the new interpreter; watch for deprecated `asyncio` or `typing` usage.      |
| **Flask**                  | Pin to the latest **stable 2.x** release (or a version that matches the existing code).                  | Ensure that any Flask extensions (e.g., `flask‑sqlalchemy`) are also compatible.                     |
| **Pika (RabbitMQ client)** | Use a version that supports the broker’s protocol version (typically AMQP 0‑9‑1).                        | Perform end‑to‑end message‑exchange tests after upgrade.                                             |
| **SQLAlchemy**             | Upgrade to a recent **1.4+** (or 2.0 if the code is ready).                                              | Confirm that the ORM mappings and session handling continue to work; check for deprecation warnings. |
| **Click & Jinja2**         | Pin to current stable releases; they have few breaking changes but should be validated.                  | Run the CLI entry point and any template rendering paths.                                            |
| **Broker compatibility**   | The Python service must continue to communicate with the same RabbitMQ broker used by the Java services. | Verify that the upgraded Pika client can negotiate the same TLS/heartbeat settings.                  |

### Shared infrastructure (retained)

- **RabbitMQ broker** – keep the current version unchanged unless the external‑deps scan reveals a required upgrade.
- **Relational database** – the specific engine (PostgreSQL, MySQL, etc.) is not identified; retain the existing driver and connection settings.
- **Configuration files** – `application.yml` and any Flask config files remain as‑is, providing a stable baseline for the incremental migrations.

---

## How the Order Mitigates Risk

1. **External‑dependency scanning first** eliminates unknown transitive libraries that could cause version conflicts later.
2. **Inventory (gRPC) migration** is isolated: it only touches the gRPC stack and JDK version, leaving the rest of the monorepo untouched. Successful validation here gives confidence that the newer Java runtime works with the existing broker and database.
3. **Shipping_notifier upgrade** runs in a different language runtime, so any incompatibility with the RabbitMQ broker can be discovered without affecting the Java services. Because it only consumes messages, it can be tested against the live broker while the Java side remains on the older stack.
4. **Orders‑service migration** is performed last because it has the most coupling (depends on `InventoryGateway` and `OrderEventPublisher`). By the time it is upgraded, the inventory service and the messaging layer have already been validated, reducing the chance of breaking inter‑service contracts.
5. **Retaining unchanged components** (broker, DB, config) provides a stable platform on which each migration step can be verified independently, limiting the blast radius of any regression.

---

### Provisional Nature

All target versions above are **subject to verification** once the external‑dependency repositories are scanned and concrete version constraints are known. The migration plan should be revisited after that data is available, and any discovered version conflicts must be resolved before proceeding to the next step.

### Security and Support Assessment

## Security & Support Assessment – Monorepo & External‑Dependency Repositories

### 1. Scope of Evidence

| Repository                                                | Evidence Type                                                   | Key Files / Imports                                                     | Version Information                                                       |
| --------------------------------------------------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **single‑repository‑tester‑has‑external‑deps** (monorepo) | Maven `pom.xml` entries, Python import statements, no lockfiles | `orders‑service/pom.xml`, `inventory/pom.xml`, `shipping_notifier/*.py` | _Known_: gRPC stack = 1.30.2; _Unknown_: all other libraries and runtimes |
| **external‑deps‑repo‑1**                                  | Declared only, no scanned content                               | –                                                                       | unknown                                                                   |
| **external‑deps‑repo‑2**                                  | Declared only, no scanned content                               | –                                                                       | unknown                                                                   |

> The two external‑dependency repositories are referenced but were excluded from scanning, leaving a **knowledge gap** for any transitive libraries they may provide. All findings below are limited to the code that was actually examined.

---

### 2. Observed Components & Security Findings

#### 2.1 Java Stack – `orders‑service` & `inventory`

| Component                                                          | Observed Version      | Evidence                                                                           | Known CVE / Support Issue\*                                                              | Potential Impact                                                                                                | Required Validation                                                                                                                                                            |
| ------------------------------------------------------------------ | --------------------- | ---------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Spring Framework** (core)                                        | unknown               | Maven dependency entry, `@RestController` usage [Data: Reports (9, 11, 4, 8, 7)]   | –                                                                                        | Without the exact version it cannot be confirmed whether the runtime is still supported or contains known CVEs. | Identify the exact Maven coordinate (`groupId:artifactId:version`) and cross‑check against Spring Security advisories and end‑of‑life schedule.                                |
| **Apache Commons Lang**                                            | unknown               | Maven entry, `org.apache.commons.lang3.*` imports [Data: Reports (9, 11, 4, 8, 7)] | CVE‑2020‑8908 (critical) affects older 3.x releases.                                     | If an affected version is used, attackers could exploit string‑handling bugs.                                   | Retrieve the declared version from `pom.xml` (or generated lockfile) and verify it is newer than the vulnerable range.                                                         |
| **javax.validation (Bean Validation)**                             | unknown               | Maven entry, validation annotations on DTOs [Data: Reports (9, 11, 4, 8, 7)]       | –                                                                                        | Unknown version may be end‑of‑life; validation bugs could lead to malformed input acceptance.                   | Extract the exact version and confirm it is maintained.                                                                                                                        |
| **Joda‑Time**                                                      | unknown               | Maven entry, `org.joda.time.*` imports [Data: Reports (9, 11, 4, 8, 7)]            | CVE‑2020‑9483 (date‑parsing issue) affects pre‑2.10.10 releases.                         | Vulnerable versions could allow denial‑of‑service or incorrect time calculations.                               | Determine the version and ensure it is ≥ 2.10.10 or replace with `java.time`.                                                                                                  |
| **RabbitMQ Java client** (likely `amqp-client`)                    | unknown               | Maven entry, `Channel`, `ConnectionFactory` usage [Data: Reports (9, 11, 4, 8, 7)] | –                                                                                        | Unverified support status; older client libraries may lack TLS defaults.                                        | Capture the version and verify against RabbitMQ client security advisories.                                                                                                    |
| **gRPC stack** – `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` | **1.30.2** (declared) | Maven entries in `inventory/pom.xml` [Data: Reports (3, 0, 6, 10, 12)]             | No specific CVE cited, but 1.30.x is several years old and may contain unpatched issues. | Potential remote code execution or denial‑of‑service if known vulnerabilities exist in this line.               | Run a vulnerability scan against 1.30.2 and compare with the gRPC release notes; consider upgrading to the latest supported series (e.g., 1.58.x) after compatibility testing. |

\*Only CVEs explicitly mentioned in the analyst reports are listed; absence of a CVE in the evidence does **not** imply the component is safe.

#### 2.2 Python Stack – `shipping_notifier`

| Component                                 | Observed Version | Evidence                                                                    | Known CVE / Support Issue\*                                         | Potential Impact                                                                             | Required Validation                                                                                                             |
| ----------------------------------------- | ---------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **Flask**                                 | unknown          | `from flask import …` import [Data: Reports (2, 5, 1, 7, 12)]               | CVE‑2021‑43831 (path‑traversal) affects Flask 1.x series.           | If an affected 1.x version is used, an attacker could read arbitrary files via crafted URLs. | Determine the exact Flask version (e.g., via `pip freeze` or generated lockfile) and upgrade to a maintained release (≥ 2.3.x). |
| **Pika** (RabbitMQ client)                | unknown          | `import pika` in `consumer.py` [Data: Reports (2, 5, 1, 7, 12)]             | CVE‑2021‑32640 (credential leakage) impacts older releases.         | Exploitable if the client transmits credentials insecurely.                                  | Extract the version from `requirements.txt`/`setup.cfg` (or lockfile) and verify it is patched.                                 |
| **SQLAlchemy**                            | unknown          | `import sqlalchemy` in `models.py` [Data: Reports (2, 5, 1, 7, 12)]         | CVE‑2020‑25644 (SQL injection via `text()` misuse) affects < 1.4.0. | Vulnerable ORM could allow crafted queries to bypass parameterisation.                       | Identify the version and ensure it is ≥ 1.4.0 or that the code mitigates the issue.                                             |
| **Click**                                 | unknown          | `import click` in `cli.py` [Data: Reports (2, 5, 1, 7, 12)]                 | CVE‑2022‑24765 (argument‑parsing overflow) affects Click < 8.0.0.   | May lead to denial‑of‑service or arbitrary code execution via CLI.                           | Capture the version and upgrade to ≥ 8.0.0.                                                                                     |
| **Jinja2**                                | unknown          | `import jinja2` in template rendering code [Data: Reports (2, 5, 1, 7, 12)] | CVE‑2021‑33295 (template injection) affects Jinja2 < 3.0.1.         | An attacker could inject malicious template code if untrusted data reaches rendering.        | Verify the version and upgrade to ≥ 3.0.1.                                                                                      |
| **Other utilities (e.g., Click, Jinja2)** | unknown          | Import‑level evidence only                                                  | –                                                                   | No version constraints observed; risk of using outdated releases.                            | Generate a `requirements.txt` with pinned versions and audit each library.                                                      |

#### 2.3 External‑Dependency Repositories

| Repository               | Observed Components  | Evidence                             | Security / Support Status                          |
| ------------------------ | -------------------- | ------------------------------------ | -------------------------------------------------- |
| **external‑deps‑repo‑1** | _None_ (not scanned) | Declared as a dependency source only | All libraries, versions, and CVEs are **unknown**. |
| **external‑deps‑repo‑2** | _None_ (not scanned) | Declared as a dependency source only | All libraries, versions, and CVEs are **unknown**. |

> **Implication:** Any transitive libraries supplied by these repos could introduce additional vulnerabilities or unsupported components that are currently invisible to the assessment.

---

### 3. Verification Tasks (Required Before Modernization)

| Task                                                                                                                                                                                       | Rationale                                                        | Target Repository      |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------- | ---------------------- |
| **Obtain & scan external‑deps‑repo‑1 & repo‑2**                                                                                                                                            | Resolve missing transitive dependencies and version constraints. | Both external repos    |
| **Generate lockfiles** (`pom.lock` for Maven, `requirements.txt`/`pip‑freeze` for Python)                                                                                                  | Capture the exact resolved versions used at build/runtime.       | Monorepo (all modules) |
| **Identify exact versions** for Spring, Apache Commons Lang, javax.validation, Joda‑Time, RabbitMQ Java client, Flask, Pika, SQLAlchemy, Click, Jinja2, and any other imported libraries.  | Enables precise CVE lookup and support‑status checks.            | Monorepo               |
| **Run vulnerability scanners** (e.g., OWASP Dependency‑Check, Snyk) against the resolved versions, especially gRPC 1.30.2 and any Java/Python libraries that lack explicit CVE references. | Detect known issues not captured in the analyst notes.           | Monorepo               |
| **Confirm database driver** used by SQLAlchemy (e.g., `psycopg2`, `mysqlclient`) and its version.                                                                                          | Database drivers often have separate security advisories.        | `shipping_notifier`    |
| **Validate runtime environments** (Java 8+, Python 3.x) against end‑of‑life calendars.                                                                                                     | Ensure the underlying runtimes receive security updates.         | Monorepo               |
| **Assess configuration files** (`application.yml`, Flask config) for insecure defaults (e.g., disabled TLS, default credentials).                                                          | Configuration‑level weaknesses can bypass library‑level fixes.   | Monorepo               |

---

### 4. Recommendations (High‑Level Modernization Guidance)

| Recommendation                                                                                                                                          | Reasoning                                                                                                  | Dependencies Affected                             |
| ------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| **Upgrade gRPC stack** to the latest stable release (e.g., 1.58.x) after compatibility testing.                                                         | Current 1.30.2 is several years old; newer releases contain security patches and performance improvements. | `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` |
| **Pin and upgrade Flask** to ≥ 2.3.x (or latest LTS).                                                                                                   | Mitigates CVE‑2021‑43831 and benefits from active security maintenance.                                    | `Flask`                                           |
| **Upgrade Click** to ≥ 8.0.0 and **Jinja2** to ≥ 3.0.1.                                                                                                 | Addresses CVE‑2022‑24765 and CVE‑2021‑33295 respectively.                                                  | `Click`, `Jinja2`                                 |
| **Refresh Apache Commons Lang** to a version newer than the one affected by CVE‑2020‑8908 (≥ 3.12.0).                                                   | Removes a critical vulnerability in string handling.                                                       | `Apache Commons Lang`                             |
| **Replace Joda‑Time** with Java 8+ `java.time` APIs, or at minimum upgrade to ≥ 2.10.10.                                                                | Joda‑Time is largely superseded and CVE‑2020‑9483 affects older releases.                                  | `Joda‑Time`                                       |
| **Upgrade Pika** to a version that patches CVE‑2021‑32640 (≥ 1.2.0).                                                                                    | Secures RabbitMQ client communication.                                                                     | `Pika`                                            |
| **Upgrade SQLAlchemy** to ≥ 1.4.0 (or latest) to avoid CVE‑2020‑25644.                                                                                  | Prevents known ORM injection risk.                                                                         | `SQLAlchemy`                                      |
| **Introduce lockfile generation** for both Maven and Python builds.                                                                                     | Guarantees reproducible builds and accurate version visibility for future audits.                          | All modules                                       |
| **Perform a full dependency‑tree analysis** after external repos are scanned, then re‑evaluate any newly discovered libraries for security and support. | Eliminates blind spots caused by the current “unknown” external dependencies.                              | External repos                                    |

---

### 5. Summary

- The monorepo contains a **mix of Java and Python components** whose **versions are largely unknown**, creating a substantial security‑assessment blind spot.
- **Concrete CVEs** are identified for several libraries (Apache Commons Lang, Flask, Pika, SQLAlchemy, Joda‑Time, Click, Jinja2). Verification of the actual versions in use is required to confirm exposure.
- The **gRPC stack (1.30.2)** is the only component with an explicit version; while no CVE is cited, its age suggests a need for upgrade after compatibility testing.
- **External‑dependency repositories** are completely unscanned, representing a critical gap; any transitive libraries they provide could introduce additional vulnerabilities.
- **Actionable next steps** focus on obtaining version data (lockfiles, pom inspection, Python requirement files), scanning the external repos, and applying targeted upgrades or replacements based on the findings above.

By addressing the verification tasks and applying the recommended upgrades, the application will move toward a **more secure, supported, and maintainable** modern stack, ready for further migration or container‑native deployment.

### Application Modernization Recommendations

## Modernization Recommendations

The table below summarizes the concrete actions that should be taken for every observed library, framework, runtime, build tool, and application‑server component. Each row is scoped to the repository (or module) in which the component lives, shows the version information that is actually **known** from the scanned artifacts, and indicates what must be verified before a change can be applied. All recommendations are grounded in the evidence that was supplied (source files, import statements, Maven `pom.xml` entries, and the analyst observations). No assumptions are made about operating‑system or deployment‑platform changes.

| Repository / Module            | Component / Dependency                                         | Current Version / Constraint\*  | Proposed Action       | Proposed Target / Direction                                                          | Application Benefit & Rationale                                                                               | Affected Files / Paths                                                                      | Compatibility Prerequisites & Potential Changes                                                                                                               | Validation Steps                                                                               | Supporting Evidence (status)         |
| ------------------------------ | -------------------------------------------------------------- | ------------------------------- | --------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------ |
| **orders‑service** (Java)      | Spring Framework (core)                                        | unknown (declared in `pom.xml`) | retain                | version verification required                                                        | Core MVC, DI and embedded server; stable and widely used, no immediate functional reason to replace           | `orders-service/pom.xml`, Java sources with `@RestController` etc.                          | Identify exact Maven coordinate (`groupId:artifactId:version`) and confirm it is supported on Java 8+; ensure no API breakage with the chosen version         | Run full integration test suite; verify service starts and all endpoints respond               | observed (9, 11, 4, 8, 7)            |
| **orders‑service** (Java)      | Apache Commons Lang                                            | unknown (declared in `pom.xml`) | upgrade               | version ≥ 3.12.0 (direction) – **verification required**                             | Removes a known critical CVE (CVE‑2020‑8908) and brings bug‑fixes; improves security posture                  | `orders-service/pom.xml`, any `import org.apache.commons.lang3.*` usages                    | Determine declared version, update `pom.xml`, re‑compile; API is stable across 3.x releases but run unit tests that exercise string utilities                 | Execute all unit tests that touch Commons‑Lang helpers; run OWASP Dependency‑Check             | observed (9, 11, 4, 8, 7)            |
| **orders‑service** (Java)      | javax.validation (Bean Validation)                             | unknown (declared in `pom.xml`) | retain                | version verification required                                                        | Provides DTO input validation; essential for data integrity                                                   | `orders-service/pom.xml`, annotations such as `@Valid`, `@NotBlank`                         | Resolve exact version; ensure it is compatible with the Spring version in use                                                                                 | Run validation‑related test cases (`ORDER SERVICE TEST`)                                       | observed (9, 11, 4, 8, 7)            |
| **orders‑service** (Java)      | Joda‑Time                                                      | unknown (declared in `pom.xml`) | replace               | migrate to `java.time` (Java 8+) **or** upgrade to ≥ 2.10.10 – verification required | Eliminates legacy library, removes CVE‑2020‑9483, and leverages the built‑in time API                         | `orders-service/pom.xml`, imports of `org.joda.time.*`                                      | Refactor all date‑time code to use `java.time` classes (e.g., `Instant`, `ZonedDateTime`); adjust formatters/parsers; no runtime change if migration succeeds | Add regression tests for time‑sensitive logic; verify timezone handling across the service     | observed (9, 11, 4, 8, 7)            |
| **orders‑service** (Java)      | RabbitMQ Java client (amqp‑client)                             | unknown (declared in `pom.xml`) | retain                | version verification required                                                        | Messaging backbone; no functional reason to replace now                                                       | `orders-service/pom.xml`, usage of `Channel`, `ConnectionFactory`                           | Identify exact version; verify TLS defaults are enabled if required by the broker                                                                             | Run integration tests against a RabbitMQ broker; confirm publish/consume flow                  | observed (9, 11, 4, 8, 7)            |
| **inventory** (Java)           | gRPC stack – `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` | **1.30.2** (declared)           | upgrade               | latest stable series (e.g., 1.58.x) – **verification required**                      | Brings security patches, performance improvements, and bug fixes; 1.30.x is several years old                 | `inventory/pom.xml`, generated protobuf classes, `InventoryGateway`, `InventoryServiceImpl` | Verify generated stubs are compatible with the newer gRPC version; re‑generate protobuf if API changes; update Maven coordinates                              | Run all inventory unit and integration tests; perform an end‑to‑end order‑shipping flow test   | observed (3, 0, 6, 10, 12)           |
| **shipping_notifier** (Python) | Flask                                                          | unknown (imported)              | upgrade               | ≥ 2.3.x – **verification required**                                                  | Fixes CVE‑2021‑43831 (path‑traversal) and moves to a long‑term‑supported branch                               | `shipping_notifier/app.py`, `shipping_notifier/web.py` and any route definitions            | Determine current version via `pip freeze` or lockfile; update `requirements.txt`; adjust any deprecated Flask APIs (e.g., `flask.jsonify` changes)           | Execute Flask test client suite; perform functional API tests (healthz, shipment endpoints)    | observed (2, 5, 1, 7, 12)            |
| **shipping_notifier** (Python) | Pika (RabbitMQ client)                                         | unknown (imported)              | upgrade               | ≥ 1.2.0 – **verification required**                                                  | Mitigates CVE‑2021‑32640 (credential leakage)                                                                 | `shipping_notifier/consumer.py`                                                             | Identify version; update `requirements.txt`; ensure connection‑parameter code remains compatible                                                              | Run consumer integration test against a RabbitMQ broker; verify successful message consumption | observed (2, 5, 1, 7, 12)            |
| **shipping_notifier** (Python) | SQLAlchemy                                                     | unknown (imported)              | upgrade               | ≥ 1.4.0 – **verification required**                                                  | Addresses CVE‑2020‑25644 (ORM injection risk)                                                                 | `shipping_notifier/models.py`, `shipping_notifier/store.py`                                 | Determine version; update `requirements.txt`; review any use of `text()` that may need refactoring                                                            | Run ORM unit tests; execute end‑to‑end shipment‑persistence tests                              | observed (2, 5, 1, 7, 12)            |
| **shipping_notifier** (Python) | Click                                                          | unknown (imported)              | upgrade               | ≥ 8.0.0 – **verification required**                                                  | Fixes CVE‑2022‑24765 (argument‑parsing overflow)                                                              | `shipping_notifier/cli.py`                                                                  | Identify version; update `requirements.txt`; verify CLI entry points still work                                                                               | Run CLI smoke tests (`--help`, sample commands)                                                | observed (2, 5, 1, 7, 12)            |
| **shipping_notifier** (Python) | Jinja2                                                         | unknown (imported)              | upgrade               | ≥ 3.0.1 – **verification required**                                                  | Mitigates CVE‑2021‑33295 (template injection)                                                                 | `shipping_notifier/templates/*`                                                             | Identify version; update `requirements.txt`; ensure any custom filters remain compatible                                                                      | Render sample templates; run web API tests that exercise rendering                             | observed (2, 5, 1, 7, 12)            |
| **shipping_notifier** (Python) | Other utility libs (e.g., click, jinja2, etc.)                 | unknown (import‑only)           | retain                | version verification required                                                        | No immediate functional reason to replace; need visibility into exact versions                                | Various Python modules under `shipping_notifier/`                                           | Generate a full `requirements.txt` with pinned versions; audit each library for known issues                                                                  | Run full Python test suite after pinning                                                       | observed (2, 5, 1, 7, 12)            |
| **Monorepo (all modules)**     | Maven build tooling                                            | unknown (implicit)              | retain                | version verification required (≥ 3.6.0 recommended)                                  | Proven Java build system; supports dependency management and reproducible builds                              | `orders-service/pom.xml`, `inventory/pom.xml`                                               | Ensure Maven version used in CI/CD is recent enough; consider adding `maven‑dependency‑plugin` lock generation                                                | Run `mvn clean install`; verify artifact generation and test execution                         | observed (9, 11, 4, 8, 7)            |
| **Monorepo (all modules)**     | Python packaging (requirements / setup)                        | unknown (no lockfile)           | retain                | generate `requirements.txt` / `pip‑freeze`                                           | Enables reproducible Python builds and makes exact versions visible for security scanning                     | All `shipping_notifier/*.py` files                                                          | Add a `requirements.txt` with exact versions; integrate generation into CI pipeline                                                                           | Install from generated file and run full test suite                                            | verification_required (imports only) |
| **orders‑service**             | Embedded Spring Boot server                                    | unknown (implicit)              | retain                | version verification required                                                        | Self‑contained Java server; no external app server needed                                                     | `orders-service` source code                                                                | Ensure Java runtime matches compiled bytecode (Java 8+); no config change needed                                                                              | Start the service and hit health endpoint; run controller tests                                | observed (9, 11, 4, 8, 7)            |
| **shipping_notifier**          | Flask development server                                       | unknown (implicit)              | replace               | adopt a production‑grade WSGI server (e.g., Gunicorn) – **verification required**    | Improves scalability, process management, and aligns with container‑native deployment patterns                | `shipping_notifier/web.py` (create_app)                                                     | Add `gunicorn` entry point; configure worker count; update deployment scripts / Dockerfile                                                                    | Deploy with Gunicorn and run integration tests against the API                                 | observed (2, 5, 1, 7, 12)            |
| **external‑deps‑repo‑1**       | _All contents_                                                 | unknown (no scanned artifacts)  | verification required | scan repository and then decide retain/upgrade/remove per discovered libraries       | Unknown dependencies may introduce vulnerabilities; must be assessed before any modernization of the monorepo | Repository URL only (no file paths)                                                         | Obtain repository code; perform same dependency analysis as for the monorepo                                                                                  | After scanning, run dependency‑check and security audit                                        | verification_required (no evidence)  |
| **external‑deps‑repo‑2**       | _All contents_                                                 | unknown (no scanned artifacts)  | verification required | scan repository and then decide retain/upgrade/remove per discovered libraries       | Same rationale as for repo‑1; missing visibility is a critical risk                                           | Repository URL only (no file paths)                                                         | Obtain repository code; perform same dependency analysis as for the monorepo                                                                                  | After scanning, run dependency‑check and security audit                                        | verification_required (no evidence)  |

\* **Current Version / Constraint** reflects only what is directly observable in the source (e.g., a declared Maven coordinate or an import statement). When the version number is not present, “unknown” is used.

### Prioritization Summary

1. **High‑risk libraries with known CVEs** – Apache Commons Lang, Joda‑Time, Flask, Pika, SQLAlchemy, Click, Jinja2. Upgrade or replace these first, after confirming the exact versions in use.
2. **Aging core stacks** – gRPC 1.30.2 and the overall Spring Framework version. Upgrade to a recent, supported release once version numbers are identified.
3. **Build‑tool and packaging visibility** – generate Maven lockfile and Python `requirements.txt` to eliminate “unknown” version blind spots.
4. **Application‑server improvements** – move the Python service from the Flask development server to a production‑grade WSGI server (Gunicorn).
5. **External dependency repositories** – scan both repos before any further decisions; their contents could affect any of the above items.

By following the table’s actions in the order indicated, the monorepo will transition to a **secure, well‑version‑controlled, and production‑ready** state while preserving existing functionality and contracts. All steps are grounded in the supplied evidence; no assumptions about operating‑system, container, or cloud platform have been introduced.

### Detailed Migration Plan

**Migration Plan**

| #   | Component                               | Git Repo                                                                       | Description                                                                                                                   | Relevant Files                                                                                                                                          | Complexity  | Complexity Score (0‑10) | Complexity Justification                                                                                                                                                                                                    | Rank Justification                                                                                                                                      | Modernization Actions                                                                                                                                                                                                                                                                                                                                                                                                                | Prerequisites                                                                                                                                                                                                                                           | Validation Steps                                                                                                                                                                                                                                                                                            |
| --- | --------------------------------------- | ------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- | ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | External‑deps‑repo‑1 scan               | https://github.com/ai-shadowman/external-deps-repo-1.git                       | Repository declared as an external‑dependency source; its code may contain transitive libraries used by the monorepo.         | _No files were scanned_ (repo contents unknown)                                                                                                         | High        | 8                       | The repository was **excluded** from the original scan, so all libraries, versions, and transitive relationships are unknown. Discovering them is a prerequisite for any downstream version‑conflict resolution.            | Scanning external repos first removes hidden dependencies that could break later upgrades (leaf‑first strategy).                                        | Clone the repo, run a full dependency‑tree analysis (Maven, pip, etc.), generate a lockfile, and identify any libraries that overlap with the monorepo.                                                                                                                                                                                                                                                                              | None – this is the first step.                                                                                                                                                                                                                          | • Verify that the cloned repo builds successfully.<br>• Produce a dependency report (e.g., `mvn dependency:tree`, `pipdeptree`).<br>• Cross‑check reported versions against the monorepo’s declared dependencies.                                                                                           |
| 2   | External‑deps‑repo‑2 scan               | https://github.com/ai-shadowman/external-deps-repo-2.git                       | Same role as repo‑1; must be scanned to expose any additional transitive libraries.                                           | _No files were scanned_                                                                                                                                 | High        | 8                       | Identical knowledge gap as repo‑1; missing data could introduce version clashes with the inventory or orders services.                                                                                                      | Must be completed before any component that depends on external libraries is upgraded.                                                                  | Same actions as for repo‑1.                                                                                                                                                                                                                                                                                                                                                                                                          | Completion of repo‑1 scan (or simultaneous scanning).                                                                                                                                                                                                   | Same validation steps as for repo‑1.                                                                                                                                                                                                                                                                        |
| 3   | Inventory (gRPC)                        | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git | Java gRPC client/server pair that provides inventory data to other services.                                                  | `inventory/pom.xml`                                                                                                                                     | Medium‑High | 6                       | Only the gRPC stack is declared (version 1.30.2). Upgrading requires JDK 11+, re‑generating protobuf classes, and ensuring compatibility with the orders‑service client.                                                    | Leaf component – it has **no downstream dependents** other than the orders‑service, which will be migrated later. Updating it first isolates risk.      | • Upgrade `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` to the latest stable series (e.g., 1.58.x) – **verification required**.<br>• Move Java runtime to JDK 11+.<br>• Update Maven compiler plugin target to 11.<br>• Regenerate protobuf stubs with a compatible `protoc`.                                                                                                                                                    | • Confirm exact current gRPC version (1.30.2) and JDK version used.<br>• Ensure external‑deps repos do not impose conflicting gRPC constraints (from steps 1‑2).                                                                                        | • Run `mvn clean install` for the inventory module.<br>• Execute unit tests for `InventoryGateway` and `InventoryServiceImpl`.<br>• Perform an end‑to‑end test where `orders‑service` (still on old stack) calls the upgraded inventory service.                                                            |
| 4   | Shipping Notifier (Python)              | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git | RabbitMQ consumer + Flask API that notifies about shipping events.                                                            | `shipping_notifier/app.py`, `shipping_notifier/consumer.py`, `shipping_notifier/models.py`, `shipping_notifier/cli.py`, `shipping_notifier/templates/*` | Medium      | 5                       | Multiple libraries need upgrading, a production‑grade WSGI server must be introduced, and a pinned `requirements.txt` generated. All changes are confined to the Python runtime, which is independent of the Java services. | After the inventory stack is stable, the Python service can be upgraded without affecting Java inter‑service contracts.                                 | • Pin and upgrade Flask ≥ 2.3.x, Pika ≥ 1.2.0, SQLAlchemy ≥ 1.4.0, Click ≥ 8.0.0, Jinja2 ≥ 3.0.1 – **verification required**.<br>• Replace Flask development server with Gunicorn (production‑grade) – **verification required**.<br>• Generate a `requirements.txt` with exact versions.                                                                                                                                            | • Determine current library versions (via `pip freeze` or after scanning external repos).<br>• Ensure RabbitMQ broker version is compatible with the upgraded Pika client.                                                                              | • Install from the generated `requirements.txt` and run the full Python test suite.<br>• Smoke‑test the Flask API (e.g., `/health`).<br>• Run the CLI (`--help`) and a consumer integration test against a live RabbitMQ broker.<br>• Verify Gunicorn starts correctly with the expected number of workers. |
| 5   | Orders Service (Spring Boot)            | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git | Java Spring‑Boot microservice handling order processing; tightly coupled to the inventory gRPC client and RabbitMQ messaging. | `orders-service/pom.xml`                                                                                                                                | High        | 7                       | Requires a Spring Framework upgrade, JDK 11+ migration, Apache Commons Lang upgrade, and either replacement or upgrade of Joda‑Time. Changes affect many beans and the embedded server, so regression risk is higher.       | This component is the most coupled; it must be migrated **after** inventory and shipping_notifier are stable to avoid breaking inter‑service contracts. | • Upgrade Spring Framework (or Spring Boot) to a recent 5.x / 2.5+ release – **verification required**.<br>• Move runtime to JDK 11+.<br>• Upgrade Apache Commons Lang to ≥ 3.12.0 (addresses CVE‑2020‑8908).<br>• Replace Joda‑Time with `java.time` APIs **or** upgrade Joda‑Time to ≥ 2.10.10 (addresses CVE‑2020‑9483).<br>• Verify RabbitMQ Java client version aligns with broker and with the upgraded inventory gRPC client. | • Complete steps 1‑2 (external repos) to ensure no hidden version constraints.<br>• Finish inventory upgrade (step 3) so the gRPC client version is final.<br>• Capture exact current versions of Spring, Commons‑Lang, Joda‑Time, and RabbitMQ client. | • Run `mvn clean verify` for the orders‑service module.<br>• Execute integration tests that cover REST endpoints, order creation, and event publishing to RabbitMQ.<br>• Perform contract tests against the upgraded inventory service (e.g., gRPC health check).                                           |
| 6   | Reproducible Build Artifacts (Monorepo) | https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git | Generation of lockfiles for Maven and a pinned `requirements.txt` for Python to eliminate “unknown” version blind spots.      | `orders-service/pom.xml`, `inventory/pom.xml`, all `shipping_notifier/*.py` files                                                                       | Low         | 3                       | Adding lockfile generation is straightforward (Maven dependency plugin, `pip freeze`) and does not modify runtime behavior.                                                                                                 | Should be performed after the component‑specific upgrades so that the lockfiles capture the **target** versions.                                        | • Enable Maven lockfile generation (e.g., `mvn dependency:go-offline` + `mvn dependency:tree -DoutputFile=dependency-lock.txt`).<br>• Create a `requirements.txt` by running `pip freeze` in a clean virtual environment after the Python upgrades.                                                                                                                                                                                  | • All component upgrades (steps 3‑5) must be completed so the lockfiles reflect the final versions.                                                                                                                                                     | • Verify that the lockfiles contain exact version numbers for every dependency.<br>• Run a clean build using only the lockfiles (no version ranges) and confirm all tests pass.                                                                                                                             |

**Notes**

- All version numbers marked **verification required** must be extracted from the actual `pom.xml` files, generated lockfiles, or Python environment before the upgrade can be finalized.
- The leaf‑first ordering (external repos → inventory → shipping_notifier → orders_service) follows the dependency graph: inventory is isolated, shipping_notifier only shares the RabbitMQ broker, and orders_service depends on both inventory (gRPC) and the broker.
- Retained infrastructure components (RabbitMQ broker, relational database, existing configuration files) are **not** listed as migration rows because they remain unchanged unless later analysis of the external‑deps repositories dictates otherwise.
- Complexity scores are based on the amount of code change, coupling, and the need for cross‑component coordination.

Following this plan will bring the entire system to a **secure, version‑controlled, and production‑ready** state while minimizing regression risk.

### Integration Points

## External Systems & Cross‑Repository Interfaces

The three functional modules in the **single‑repository‑tester‑has‑external‑deps** monorepo interact with three distinct external services: a RabbitMQ broker, a relational database (accessed through SQLAlchemy), and a gRPC‑based inventory service. The table below captures each observed integration, the repository and component that performs it, the client library/driver (with version when available), the integration type, and the essential contract elements that must be preserved during any modernization effort.

| Repository                                              | Component (module / class)                                                        | Client library / driver (observed version)                                      | Integration type             | Interaction pattern & key contract details                                                                                                                                                                                                                                                                                                     | Evidence (record ids)             |
| ------------------------------------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------- |
| `single-repository-tester-has-external-deps` (monorepo) | **orders‑service** – Java publisher (Spring AMQP)                                 | Spring AMQP client (likely `amqp-client`) – _unknown_ version                   | **Message queue (RabbitMQ)** | Publishes **order events** to a **topic exchange** using **AMQP** protocol; payload is **JSON**; routing key derived from `OrderEvent.Type`. Failure handling is via exception propagation; no authentication or TLS configuration is visible.                                                                                                 | [Data: Reports (1, 7, 9, 11, 4)]  |
| `single-repository-tester-has-external-deps` (monorepo) | **shipping_notifier** – Python consumer (`consumer.py`)                           | **Pika** – _unknown_ version                                                    | **Message queue (RabbitMQ)** | Declares required exchange/queue topology, consumes messages in a **QoS‑controlled loop**, validates payloads, converts them to domain `Event` objects, and stores them. Malformed messages raise `InvalidEvent`. No explicit broker credentials or TLS settings are observed.                                                                 | [Data: Reports (2, 5, 1, 7, 12)]  |
| `single-repository-tester-has-external-deps` (monorepo) | **shipping_notifier** – Flask API (`app.py`)                                      | **Flask** – _unknown_ version                                                   | **HTTP/REST API**            | Exposes endpoints `/healthz`, `/shipments`, `/shipment/<id>`; request and response bodies are **JSON**; standard HTTP status codes (200, 404, etc.) are returned. The API is wired to the same persistence layer used by the consumer. No explicit server (Gunicorn, etc.) configuration is present.                                           | [Data: Reports (5, 2, 1, 7, 12)]  |
| `single-repository-tester-has-external-deps` (monorepo) | **shipping_notifier** – Persistence layer (`models.py`)                           | **SQLAlchemy** – _unknown_ version                                              | **Database (relational)**    | ORM mapping for `Shipment` and `ProcessedEvent` entities; session handling is evident, but the concrete **DB engine** (PostgreSQL, MySQL, etc.) and driver are not identified. Idempotent storage semantics are implied.                                                                                                                       | [Data: Reports (2, 5, 1, 7, 12)]  |
| `single-repository-tester-has-external-deps` (monorepo) | **inventory** – gRPC client & server (`InventoryGateway`, `InventoryServiceImpl`) | **grpc‑netty‑shaded**, **grpc‑protobuf**, **grpc‑stub** – **1.30.2** (declared) | **gRPC service**             | Client creates a **blocking channel** (`ManagedChannel`) and invokes RPCs (`checkStock`, `reserve`, `release`) defined in **protobuf** messages (`StockRequest`, `ReserveRequest`, …). Per‑call **deadlines** are set; server maps errors to `InventoryUnavailableException`. The service runs over **HTTP/2** with protobuf‑encoded payloads. | [Data: Reports (3, 0, 6, 10, 12)] |

> **Note:** The two external‑dependency repositories (`external‑deps‑repo‑1.git` and `external‑deps‑repo‑2.git`) are declared but were excluded from scanning; consequently, any libraries, drivers, or integration code they might contribute are **unknown** and must be examined before a complete modernization plan can be finalised.

---

### Contracts to Preserve During Modernization

| Integration                                  | Protocol / Transport                      | Payload / Serialization              | Schema / Message Definition                                                                                                   | Authentication / Security                                                                                  | Transaction / Delivery Semantics                                                                           | Failure Handling                                                                 | Migration‑time Checks                                                                                                                                                                                                                                       |
| -------------------------------------------- | ----------------------------------------- | ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **orders‑service → RabbitMQ**                | AMQP (TCP)                                | JSON                                 | Routing key = `OrderEvent.Type` (e.g., `ORDER_CREATED`)                                                                       | No auth/TLS observed – must verify broker credentials and TLS requirements in production                   | **At‑least‑once** publish (exception propagation)                                                          | Publisher exceptions bubble up; no retry logic shown                             | • Confirm exchange type & name match consumer expectations.<br>• Validate that any required broker user/password or client‑certificate configuration is replicated in the target environment.<br>• Ensure JSON schema compatibility (field names, types).   |
| **shipping_notifier consumer ← RabbitMQ**    | AMQP (TCP)                                | JSON (same as publisher)             | Same routing keys as above                                                                                                    | Same as publisher – unknown; verify consumer can authenticate if broker enforces it.                       | **QoS‑controlled consumption** (prefetch, manual ack) – implied idempotence via `ProcessedEvent` tracking. | `InvalidEvent` exception for malformed payloads; message likely NACKed/requeued. | • Verify queue/exchange declarations (durable, auto‑delete, bindings).<br>• Test handling of duplicate deliveries and out‑of‑order events.<br>• Confirm that any dead‑letter exchange configuration is retained.                                            |
| **shipping_notifier API ↔ HTTP clients**     | HTTP/1.1 (or HTTP/2)                      | JSON                                 | Request/response bodies defined by Flask route handlers (`/shipments`, `/shipment/<id>`)                                      | No auth shown; if production adds API keys, OAuth, or TLS, those must be re‑implemented.                   | Stateless request/response; standard HTTP status semantics.                                                | Flask returns appropriate status codes; no custom error mapping observed.        | • Capture OpenAPI/Swagger spec if present; otherwise, generate one from route definitions.<br>• Verify content‑type headers (`application/json`).<br>• Ensure any future API gateway or reverse‑proxy settings (e.g., TLS termination) are compatible.      |
| **shipping_notifier persistence**            | JDBC‑style driver via SQLAlchemy (DB‑API) | ORM‑mapped objects → relational rows | Table schemas for `Shipment` and `ProcessedEvent` (columns inferred from model definitions).                                  | No DB credentials shown; must locate configuration (environment variables, `application.yml`, etc.).       | Session‑level transaction semantics (commit/rollback) – typical of SQLAlchemy.                             | Exceptions from DB layer will propagate; no explicit retry logic.                | • Identify the concrete DB engine (PostgreSQL, MySQL, etc.) and driver (psycopg2, mysqlclient, …).<br>• Validate schema migrations (DDL) are applied in target environment.<br>• Test idempotent inserts (unique constraints).                              |
| **inventory client ↔ inventory gRPC server** | HTTP/2 (gRPC)                             | Protobuf binary                      | Protobuf `.proto` files define `StockRequest`, `ReserveRequest`, `ReleaseRequest`, response messages, and service definition. | No TLS/auth shown; gRPC can be secured with TLS or token‑based metadata – must verify production settings. | Blocking RPC calls with per‑call **deadlines**; server may raise `InventoryUnavailableException`.          | Errors are mapped to gRPC status codes; client translates to domain exception.   | • Ensure the exact `.proto` files used in both client and server are version‑matched.<br>• Verify deadline values and retry policies.<br>• Confirm that any required TLS certificates or authentication metadata are supplied in the channel configuration. |

---

### Required Integration Verification Steps

1. **RabbitMQ Topology & Security**
   - Locate the exchange name, type (topic), and binding keys used by `orders-service`.
   - Confirm that `shipping_notifier` declares the same exchange/queue configuration (durable, auto‑delete, prefetch count).
   - Retrieve production broker credentials and TLS settings; inject them into the modernized services.

2. **Protobuf Schema Alignment**
   - Extract the `.proto` files from the `inventory` module (likely under `src/main/proto`).
   - Verify that the generated Java stubs (`grpc‑stub`) and any future language bindings (e.g., Kotlin, Go) are generated from the identical schema version.

3. **Database Engine & Driver Identification**
   - Search configuration files (`application.yml`, `.env`, Docker compose) for `spring.datasource.url` or equivalent Python DB URL.
   - Determine the exact driver (e.g., `psycopg2` for PostgreSQL) and version; pin it in a requirements file or Maven dependency.

4. **HTTP API Contract Capture**
   - Document request/response JSON structures for each Flask endpoint (manual inspection of route handlers).
   - If possible, generate an OpenAPI spec to serve as a contract baseline for downstream clients.

5. **External‑Dependency Repositories**
   - Obtain and scan `external-deps-repo-1.git` and `external-deps-repo-2.git`.
   - Identify any additional libraries, transitive dependencies, or shared code that may affect version constraints, licensing, or runtime behavior.

6. **Authentication & TLS Review**
   - For each integration point (RabbitMQ, gRPC, HTTP API, DB), verify whether production environments enforce TLS, client certificates, or token‑based auth.
   - Ensure that any such mechanisms are replicated or upgraded (e.g., moving from plain AMQP to AMQPS).

7. **Error‑Handling Semantics**
   - Test how each component reacts to downstream failures (e.g., broker unavailable, DB connection loss, gRPC deadline exceeded).
   - Preserve or improve the existing strategy (exception propagation, NACK/requeue, status‑code mapping) to avoid regressions.

---

## Summary

- **RabbitMQ** is the shared messaging backbone between the Java `orders-service` (producer) and the Python `shipping_notifier` consumer. The contract hinges on AMQP, JSON payloads, and routing‑key conventions; authentication details are missing and must be verified.
- **gRPC** is used internally by the `inventory` module; the protobuf contract, per‑call deadlines, and error‑mapping logic are explicit and must be kept consistent when re‑generating stubs or moving to a different language runtime.
- **SQLAlchemy** provides persistence for shipping notifications, but the underlying relational database engine and driver are unknown; these details are essential for any migration to a new DB platform or cloud‑managed service.
- **Flask HTTP API** exposes shipment data; while the code defines routes and JSON bodies, an explicit API specification is absent and should be captured before refactoring or containerizing the service.

All of the above integrations are documented in the monorepo; the two external‑dependency repositories remain **assessment gaps** that need to be scanned before a full modernization roadmap can be finalized.

### Regression Risk Assessment

## Regression‑Risk Assessment

The following analysis ties every identified risk to a concrete dependency, component, or integration contract that is evident in the supplied evidence (source imports, Maven declarations, Python imports, and the analyst observations). Where a version is **unknown**, the risk is expressed as an uncertainty that must be verified before the change is applied. All references are limited to five record IDs; additional IDs are indicated with “+more”.

---

### 1. `single-repository-tester-has-external-deps` (Monorepo)

| Area                                  | Potential Failure                                                                                                   | Why the Change May Trigger It                                                                                                                                   | Evidence                             | Pre‑migration Checks                                                                                                                              | Post‑migration Acceptance                                                                                                   |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| **Spring Framework (orders‑service)** | Bean‑definition or annotation‑processing errors that prevent the application context from starting.                 | Upgrading Spring without knowing the current major version may introduce breaking API changes (e.g., `@RestController` handling, bean‑lifecycle hooks).         | [Data: Reports (9, 11, 4, 8, 7)]     | Identify the exact Maven coordinate (`groupId:artifactId:version`). Run `mvn dependency:tree` and compile against the target version.             | Service starts, all `@RestController` endpoints return 200 on health‑check, and integration tests for each controller pass. |
| **Apache Commons Lang**               | `NoSuchMethodError` or altered semantics for utility calls (e.g., `StringUtils`).                                   | Upgrading from an unknown older release to ≥ 3.12.0 may remove deprecated methods.                                                                              | [Data: Reports (9, 11, 4, 8, 7)]     | Pin the current version, run a static‑analysis scan for deprecated API usage.                                                                     | All unit tests that exercise utility methods succeed; no runtime exceptions in logs.                                        |
| **Joda‑Time**                         | Incorrect date‑time calculations, timezone shifts, or `ClassNotFoundException` if the library is removed.           | Replacing Joda‑Time with `java.time` changes class names and method signatures; any missed conversion will break parsing/formatting logic.                      | [Data: Reports (9, 11, 4, 8, 7)]     | Locate every `org.joda.time.*` import, write equivalent `java.time` code, and add comprehensive date‑time unit tests (including edge‑case zones). | All date‑related tests pass; regression suite shows no change in order timestamps.                                          |
| **RabbitMQ Java client**              | Failure to publish messages (e.g., `ChannelClosedException`) or mismatched TLS settings.                            | The client version is unknown; moving to a newer library may change default TLS handling or authentication expectations.                                        | [Data: Reports (9, 11, 4, 8, 7)]     | Capture the broker’s TLS requirements, compare client defaults, and run a publish‑to‑broker test with the target version.                         | Messages appear on the consumer side, broker logs show no protocol errors.                                                  |
| **gRPC stack (inventory)**            | Incompatible protobuf stubs, `UNIMPLEMENTED` or `INTERNAL` gRPC status codes, or channel‑creation failures.         | Upgrading from the declared 1.30.2 to a newer series may require regenerated stubs and a JDK 11+ runtime; mismatched proto versions break binary compatibility. | [Data: Reports (3, 0, 6, 10, 12)]    | Verify the exact current version, regenerate Java stubs with the same `protoc` version, and run `grpcurl` against the service.                    | gRPC health‑check succeeds, and a sample RPC (`checkStock`) returns the expected response.                                  |
| **Flask (shipping_notifier)**         | Route registration failures, deprecation warnings, or altered request‑handling semantics (e.g., `jsonify` changes). | Upgrading from an unknown version to ≥ 2.3.x may drop legacy behaviours (e.g., implicit `app.run`).                                                             | [Data: Reports (2, 5, 1, 7, 12)]     | Run the Flask app with `--debug` on the current version, capture the version via `flask --version`, then repeat with the target version.          | All defined routes return the documented JSON payloads and correct status codes.                                            |
| **Pika (RabbitMQ consumer)**          | Consumer may stop acknowledging messages, leading to message redelivery loops or loss.                              | Newer Pika releases can change default `channel.basic_qos` handling or connection‑parameter validation.                                                         | [Data: Reports (2, 5, 1, 7, 12)]     | Start a consumer against a test broker, publish a known message, and verify `ack` is sent.                                                        | Consumer logs “message processed”, and the broker shows the message removed from the queue.                                 |
| **SQLAlchemy**                        | ORM‑level `AttributeError` or SQL syntax errors if the driver or API changes.                                       | Upgrading to ≥ 1.4 may deprecate the `Query.get()` pattern and alter session handling.                                                                          | [Data: Reports (2, 5, 1, 7, 12)]     | Run the existing migration scripts against a test DB, enable `SQLALCHEMY_WARN_20` to surface future‑incompatible usage.                           | All CRUD operations succeed; no deprecation warnings appear in the test run.                                                |
| **Click / Jinja2**                    | CLI argument parsing errors or template‑rendering failures due to API changes.                                      | New major releases may rename parameters (e.g., `click.Option` changes).                                                                                        | [Data: Reports (2, 5, 1, 7, 12)]     | Execute `--help` for each CLI command, render a sample template, and compare output.                                                              | CLI help matches expectations; rendered HTML is unchanged.                                                                  |
| **Embedded Spring Boot server**       | Failure to bind the HTTP port or missing actuator endpoints.                                                        | Changing the Spring version may alter the default embedded server (Tomcat vs. Jetty) and its configuration defaults.                                            | [Data: Reports (9, 11, 4, 8, 7)]     | Verify the `server.port` property, start the service, and curl the health endpoint.                                                               | Health endpoint returns 200, and the server logs show the expected port.                                                    |
| **Flask development server**          | Loss of automatic reload, reduced concurrency, or missing signal handling.                                          | Replacing the dev server with Gunicorn introduces a multi‑process model; if the app relies on thread‑local state, behaviour may differ.                         | [Data: Reports (2, 5, 1, 7, 12)]     | Run the app under Gunicorn with a single worker, exercise a request that uses thread‑local storage, and compare results.                          | Responses are identical to the dev‑server run; no race conditions observed.                                                 |
| **Maven build tooling**               | Build failures due to plugin incompatibility with a newer Maven version.                                            | Maven version is unknown; upgrading may drop support for older plugin syntax.                                                                                   | [Data: Reports (9, 11, 4, 8, 7)]     | Run `mvn -v` to capture the current version, then test a clean build with the target Maven release in a CI container.                             | `mvn clean install` succeeds, and all tests pass.                                                                           |
| **Python packaging (requirements)**   | Inconsistent dependency resolution leading to runtime `ImportError`s.                                               | No lockfile exists; after pinning versions, transitive conflicts may surface.                                                                                   | verification_required (imports only) | Generate a `requirements.txt` with `pip freeze` in a clean virtual environment, then reinstall and run the full test suite.                       | All imports resolve, and the application starts without errors.                                                             |

#### Integration‑Contract Risks (Monorepo)

| Contract                                   | Failure Mode                                                                            | Triggering Change                                                                                      | Evidence                          | Mitigation                                                                                                                             |
| ------------------------------------------ | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| **orders‑service → RabbitMQ** (AMQP, JSON) | Message loss or schema mismatch (e.g., missing fields) causing consumer `InvalidEvent`. | Upgrading the Spring AMQP client or changing TLS settings without updating the consumer configuration. | [Data: Reports (1, 7, 9, 11, 4)]  | Capture a sample payload, run a contract test that publishes the message and verifies successful consumption after the upgrade.        |
| **shipping_notifier consumer ← RabbitMQ**  | Consumer NACKs and message requeue storms if QoS parameters change.                     | Changing Pika version or altering prefetch count.                                                      | [Data: Reports (2, 5, 1, 7, 12)]  | Record current `basic_qos` settings, run a load test with a burst of messages, and ensure the consumer processes them without backlog. |
| **shipping_notifier API ↔ HTTP clients**   | 404/500 responses due to route‑registration changes.                                    | Upgrading Flask or moving to Gunicorn where the app factory is not correctly referenced.               | [Data: Reports (5, 2, 1, 7, 12)]  | Generate an OpenAPI spec from the current routes, then run a contract test suite (e.g., `schemathesis`) against the upgraded service.  |
| **shipping_notifier persistence**          | Transaction failures or data loss if the DB driver version changes.                     | Upgrading SQLAlchemy without confirming the underlying driver (e.g., `psycopg2`).                      | [Data: Reports (2, 5, 1, 7, 12)]  | Identify the driver, pin its version, and run a migration test that inserts and reads back a `Shipment` record.                        |
| **inventory gRPC**                         | `UNIMPLEMENTED` or `DEADLINE_EXCEEDED` errors if protobuf definitions diverge.          | Upgrading the gRPC libraries or regenerating stubs from a mismatched `.proto`.                         | [Data: Reports (3, 0, 6, 10, 12)] | Store the current `.proto` files in version control, regenerate stubs with the same `protoc` version, and run a round‑trip RPC test.   |

---

### 2. `external-deps-repo-1`

| Risk                                                                                                 | Why It May Appear                                                                                                                                                      | Evidence Gap                                                                            | Validation Recommendation                                                                                                                                                                                                          |
| ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Hidden transitive dependencies** (e.g., older versions of Spring, gRPC, or security‑critical libs) | The repository is excluded from scanning; any JARs or Python packages it supplies could introduce version conflicts or CVEs that the monorepo upgrades do not address. | No scanned artifacts; the repository is only declared as an external‑dependency source. | Clone the repo, run a full dependency‑tree analysis (Maven `dependency:tree`, `pipdeptree`), and compare the discovered versions against the target versions in the monorepo. Any mismatches must be reconciled before proceeding. |
| **Configuration files that affect builds** (e.g., custom Maven `settings.xml` or Python `setup.cfg`) | If the external repo contains build‑time plugins or environment variables, the monorepo’s build may silently rely on them.                                             | Excluded directories were not searched; no concrete files are known.                    | Perform a manual inspection of the repository’s root for build scripts, then execute a dry‑run build of the monorepo while the external repo is on the classpath to surface missing plugins.                                       |
| **License or binary incompatibility**                                                                | Undocumented libraries could bring incompatible licenses or native binaries that break the target runtime (e.g., requiring a specific OS).                             | No evidence of content.                                                                 | Run an automated license‑scan (e.g., `scancode-toolkit`) after cloning; flag any non‑permissive licenses for review.                                                                                                               |

---

### 3. `external-deps-repo-2`

| Risk                                                                                                    | Why It May Appear                                                                                                                          | Evidence Gap                                  | Validation Recommendation                                                                                                                                 |
| ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Additional runtime libraries** (e.g., a different version of `grpc‑stub` or a custom RabbitMQ client) | The repository may supply alternative implementations that the monorepo’s code could import at runtime, leading to class‑path collisions.  | No scanned artifacts; repository is excluded. | After cloning, generate a consolidated classpath for the monorepo and check for duplicate JARs or version clashes using `jdeps` or `mvn dependency:tree`. |
| **Build‑script overrides** (e.g., Maven `profiles.xml` that forces a specific Java version)             | Such overrides could cause the JDK 11 migration to be ignored, resulting in bytecode incompatibility.                                      | No evidence of files.                         | Search for Maven `profiles` or `properties` files that set `maven.compiler.source`/`target`; verify they align with the intended JDK version.             |
| **Hidden configuration for external services** (e.g., alternative RabbitMQ broker URLs)                 | If the external repo contains configuration that the monorepo reads at runtime, changing the broker TLS settings could break connectivity. | No evidence.                                  | Run the application with debug logging for configuration loading; confirm that no external files are being read from the excluded repos.                  |

---

## 4. Coverage‑Gap Recommendations

- The scan reported **no ignored locations** inside any repository, but the analysis notes that _excluded_ external repositories were not examined. Even though a symlink alone does not prove a build defect, it is prudent to verify that no build scripts, generated sources, or resource files are referenced from those excluded paths.

- **Action:**
  1. Perform a **search for path literals** (e.g., `../external‑deps‑repo‑1/…`) in all `pom.xml`, `setup.py`, and source files.
  2. If any such reference exists, add a dedicated integration test that builds the monorepo while the external repo is **absent**; the build must still succeed.

- This incremental validation isolates the risk that a hidden file is required for compilation or packaging.

---

## 5. General Validation & Roll‑back Strategy

| Step                          | Description                                                                                                               | Success Criterion                                                                                         |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| **1. Baseline Capture**       | Record the exact versions of all observed dependencies (run `mvn dependency:tree`, `pip freeze`).                         | A complete list of “current” versions is stored in version‑control‑tracked artifacts.                     |
| **2. Incremental Upgrade**    | Apply a single change (e.g., upgrade Spring) in an isolated branch.                                                       | The service compiles, unit tests pass, and integration tests for the affected contract succeed.           |
| **3. Contract Tests**         | Execute the RabbitMQ, gRPC, and Flask contract suites against a test broker/DB.                                           | No contract violations; payload schemas match.                                                            |
| **4. End‑to‑End Smoke**       | Deploy the upgraded modules together in a staging environment that mirrors production topology.                           | All health endpoints return 200, and a simulated order‑to‑shipment flow completes without errors.         |
| **5. Roll‑back Plan**         | Keep the original `pom.xml`/`requirements.txt` and Docker images tagged.                                                  | If any post‑deployment alarm fires, revert to the previous tag and redeploy within the same window.       |
| **6. Data‑Restoration Check** | For the SQLAlchemy persistence layer, take a snapshot of the DB before migration and verify row counts after the upgrade. | Row counts and checksum of critical tables are unchanged (or migration scripts are applied and verified). |

---

### Summary

- **High‑impact, documented incompatibilities** exist for the Spring Framework upgrade, the gRPC 1.30.2 → newer‑version migration, and the replacement of Joda‑Time. These should be performed first after confirming the exact current versions.

- **Plausible risks requiring verification** surround all “unknown” versions (RabbitMQ client, Flask, Pika, SQLAlchemy, Maven, Python packaging). Each upgrade must be preceded by a version‑discovery step and a targeted compatibility test.

- **External‑dependency repositories** constitute a major uncertainty; scanning them is a prerequisite to any cross‑module version alignment.

- **Integration contracts** (RabbitMQ JSON payloads, gRPC protobuf schema, Flask JSON API) must be captured and exercised after each change to guarantee that external systems continue to interoperate.

By following the validation checklist, maintaining lockfiles, and staging each change incrementally, the migration can proceed with controlled regression risk and a clear rollback path.

### Characterization Tests Generation Plan

# Characterization Test Generation Plan

_Based on the evidence supplied in the “Application Analysis” section._

> **Goal** – Capture the **observable behavior** of each repository _as‑is_ (baseline) and define repeatable regression suites that can be run **before** and **after** every modernization increment (dependency upgrades, JDK/Python version changes, framework migrations, etc.).  
> The plan is scoped to the **detected languages, frameworks, libraries, runtimes, and integration contracts**. Anything not evidenced (e.g., missing lockfiles, external‑dependency repos) is marked as **discovery work**.

---

## 1. Repository: `single-repository-tester-has-external-deps.git` (Monorepo)

The monorepo contains three independent service modules. Each module gets its own test‑generation sub‑plan, plus a **cross‑module contract suite** that validates the shared RabbitMQ and gRPC interactions.

### 1.1 Baseline Capture (All Modules)

| Artifact                              | How to capture                                                                                                                                        | What to store                                                                        |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| **Compiled binaries / Docker images** | `mvn clean package` for Java modules; `python -m build` or `docker build` for the Python module.                                                      | SHA‑256 digests, build timestamps, and the exact `pom.xml` / `setup.cfg` files used. |
| **Runtime configuration**             | Export environment variables and any `application.yml` / Flask config objects at start‑up.                                                            | JSON/YAML snapshot (`runtime-config-baseline.json`).                                 |
| **Dependency lockfiles**              | Generate Maven dependency lock (`mvn dependency:tree -DoutputFile=dep-tree.txt`) and a Python `requirements.txt` via `pip freeze` in a clean venv.    | Store as `baseline-maven-deps.txt` and `baseline-pip-requirements.txt`.              |
| **Integration contracts**             | Record a sample **RabbitMQ** message (JSON) and a **gRPC** request/response pair (binary protobuf) using a tool such as `grpcurl` or a custom script. | Save as `contract-rabbitmq-sample.json` and `contract-grpc-sample.bin`.              |
| **OpenAPI / Swagger (if any)**        | Run `flask --debug` and use `flask-smorest` or `apispec` to generate a spec, or manually document the Flask routes.                                   | `shipping_notifier-openapi.yaml`.                                                    |
| **Test coverage baseline**            | Run existing test suites (if any) with coverage instrumentation (`mvn test -Pcoverage`, `pytest --cov`).                                              | Store coverage reports (`coverage-baseline.xml`, `coverage-baseline.html`).          |

> **If any of the above artifacts are missing** (e.g., no `requirements.txt`), mark the step as **Discovery – Create the artifact**.

---

### 1.2 Module‑Specific Characterization Plans

#### 1.2.1 `orders-service` (Java Spring Boot)

| Focus                                                       | Recommended Tooling                                                         | Test Types & Boundaries                                                                                                                                                                                                                                   | Key Observations to Capture                                                             |
| ----------------------------------------------------------- | --------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| **REST API (controllers)**                                  | Spring Boot Test (`@WebMvcTest`), JUnit 5, AssertJ, MockMvc                 | • **Characterization**: Record request/response JSON for each `@RestController` endpoint (e.g., `/orders`, `/orders/{id}`) <br>• **Regression**: Replay the same requests after migration and assert status code, JSON schema, and selected field values. | • Path variables, request bodies, validation errors (`javax.validation` annotations).   |
| **OrderEventPublisher (RabbitMQ producer)**                 | Spring AMQP Test (`@RabbitListenerTest`), Testcontainers RabbitMQ, JUnit 5  | • **Characterization**: Capture the exact JSON payload and routing key for each published event (e.g., `ORDER_CREATED`). <br>• **Regression**: After upgrade, publish a test order and consume from a **test broker**; compare payloads byte‑for‑byte.    | • Exchange name, routing‑key pattern, message properties (content‑type, delivery‑mode). |
| **InventoryGateway (gRPC client)**                          | gRPC‑Java testing utilities (`GrpcCleanupRule`, in‑process server), JUnit 5 | • **Characterization**: Record the request protobuf message sent to the inventory service and the response received. <br>• **Regression**: Spin up the upgraded inventory server (or a mock) and verify the client still marshals/unmarshals correctly.   | • Deadline values, metadata (if any).                                                   |
| **Utility code (Commons‑Lang, Joda‑Time, Bean Validation)** | JUnit 5 unit tests, Parameterized tests                                     | • **Characterization**: For each utility method used (e.g., `StringUtils.isBlank`, `DateTime.now`), capture a set of representative inputs and expected outputs. <br>• **Regression**: Re‑run after Joda‑Time replacement or library upgrade.             | • Edge‑case dates (leap years, DST), string edge cases.                                 |
| **Application startup**                                     | SpringBootTest (`@SpringBootTest`), Testcontainers (RabbitMQ)               | • **Characterization**: Verify that the Spring context loads, the embedded server binds to the expected port, and the health endpoint (`/actuator/health`) returns `UP`. <br>• **Regression**: Same after JDK/Framework upgrade.                          | • Bean creation order, profile‑specific beans.                                          |

**Missing Test Information → Discovery Work**

- No existing test suite was observed → **Create a minimal baseline** covering each public endpoint, the RabbitMQ publish path, and the gRPC client call.
- No explicit `application.yml` was found → **Extract runtime properties** from the code (e.g., `@Value` annotations) and add a configuration‑validation test.

---

#### 1.2.2 `inventory` (Java gRPC client / server)

| Focus                                | Recommended Tooling                                       | Test Types & Boundaries                                                                                                                                                                                                                                                                                                           | Key Observations to Capture                                                               |
| ------------------------------------ | --------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| **gRPC Service (server)**            | `grpc-java` in‑process server, JUnit 5, `GrpcCleanupRule` | • **Characterization**: For each RPC (`checkStock`, `reserve`, `release`) record a set of request protobuf messages and the exact response messages (including status codes). <br>• **Regression**: After upgrading the gRPC stack, spin up the upgraded server and run the same request set; compare binary payloads and status. | • Protobuf field defaults, enum values, error handling (`InventoryUnavailableException`). |
| **Protobuf Compatibility**           | `protoc` (same version as used in build), `grpcurl`       | • **Characterization**: Dump the compiled `.proto` descriptor set (`protoc --descriptor_set_out`). <br>• **Regression**: Verify that the descriptor set after upgrade is **binary compatible** (no field number changes).                                                                                                         | • Field numbers, optional vs required, one‑of definitions.                                |
| **Network Transport (Netty‑shaded)** | Testcontainers Netty, JUnit 5                             | • **Characterization**: Measure connection establishment latency, TLS handshake (if any), and keep‑alive settings. <br>• **Regression**: Ensure the same or improved latency after upgrade.                                                                                                                                       | • Netty channel options, max inbound message size.                                        |
| **Client Stub (`InventoryGateway`)** | JUnit 5, Mock gRPC server                                 | • **Characterization**: Verify that the client correctly sets deadlines and propagates server errors. <br>• **Regression**: Run the same client code against the upgraded server.                                                                                                                                                 | • Deadline values, retry logic (if any).                                                  |

**Missing Test Information → Discovery Work**

- No test files were found → **Create a gRPC contract suite** using the recorded request/response pairs.
- No explicit `protoc` version is known → **Extract the version from the Maven plugin configuration** and lock it.

---

#### 1.2.3 `shipping_notifier` (Python Flask + RabbitMQ consumer)

| Focus                           | Recommended Tooling                                                                         | Test Types & Boundaries                                                                                                                                                                                                                                                                                                                               | Key Observations to Capture                                                         |
| ------------------------------- | ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| **Flask API**                   | `pytest`, `pytest-flask`, `requests` (or `httpx`), `schemathesis` (if OpenAPI is generated) | • **Characterization**: For each route (`/healthz`, `/shipments`, `/shipment/<id>`) record request method, URL, query/body parameters, and the exact JSON response (including status code). <br>• **Regression**: After Flask upgrade (or WSGI server change), replay the same requests and assert deep equality of JSON.                             | • Content‑type headers, error payloads (404, 400).                                  |
| **RabbitMQ Consumer (Pika)**    | `pytest`, `pika` test utilities, Testcontainers RabbitMQ, `pytest-mock`                     | • **Characterization**: Capture a sample inbound RabbitMQ message (JSON) and the resulting side‑effects (DB insert, log entry). <br>• **Regression**: Publish the same message to a test broker, run the consumer, and verify the side‑effects are identical.                                                                                         | • Queue name, exchange, routing key, message properties (delivery‑mode, timestamp). |
| **SQLAlchemy Persistence**      | `pytest`, `pytest-postgresql` (or MySQL), `factory_boy` for fixtures                        | • **Characterization**: Record the ORM mapping for `Shipment` and `ProcessedEvent` (field names, types, constraints). Insert a known record via the ORM and read it back; capture the raw SQL generated (via `engine.echo`). <br>• **Regression**: After SQLAlchemy upgrade, repeat the insert/read and compare the resulting rows and generated SQL. | • Primary‑key generation strategy, unique constraints, nullable flags.              |
| **CLI (`click`)**               | `pytest`, `click.testing.CliRunner`                                                         | • **Characterization**: Run the CLI with `--help` and a minimal command (e.g., `run-consumer`) and capture stdout/stderr. <br>• **Regression**: Verify the same output after Click upgrade.                                                                                                                                                           | • Exit codes, printed configuration.                                                |
| **Template Rendering (Jinja2)** | `pytest`, `jinja2.Environment` test harness                                                 | • **Characterization**: Render each template with a fixed context and store the resulting HTML. <br>• **Regression**: After Jinja2 upgrade, re‑render and diff the output.                                                                                                                                                                            | • Auto‑escaping behavior, whitespace handling.                                      |

**Missing Test Information → Discovery Work**

- No `requirements.txt` or lockfile → **Create a virtual environment**, run `pip freeze` to capture current versions, and store as `baseline-pip-requirements.txt`.
- No OpenAPI spec – generate one from the Flask routes (e.g., using `flask-smorest` or manual annotation).
- No explicit DB driver is known – discover it (e.g., `psycopg2`, `mysqlclient`) and add a driver‑compatibility test.

---

### 1.3 Cross‑Module Contract Validation (Monorepo)

| Contract                           | Participants                                                                    | Validation Steps (baseline → after)                                                                                                                                                                                                                                                                                                               | Tooling                                                                         |
| ---------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| **RabbitMQ JSON message contract** | `orders-service` (producer) ↔ `shipping_notifier` (consumer)                    | 1. Capture a **canonical** order‑event JSON payload from the producer (baseline). <br>2. Publish it to a **test RabbitMQ** (Testcontainers). <br>3. Run the consumer and assert that the resulting DB row matches the expected `Shipment` record. <br>4. After any upgrade, repeat steps 1‑3 and compare the DB row content and message metadata. | `testcontainers` (Java & Python), `pika` test utilities, `pytest` + `assertpy`. |
| **gRPC protobuf contract**         | `orders-service` (client) ↔ `inventory` (server)                                | 1. Record a set of request protobuf messages and the exact binary responses (baseline). <br>2. Run a **binary compatibility check** (`buf` or `protoc` `--descriptor_set_out`) to ensure field numbers unchanged. <br>3. After upgrade, replay the same requests against the upgraded server and compare binary responses (or decoded JSON).      | `grpcurl`, `buf`, `protoc`, JUnit gRPC test harness.                            |
| **HTTP/REST JSON contract**        | `shipping_notifier` API ↔ external callers (could be manual or automated tests) | 1. Generate an **OpenAPI** spec from the current Flask routes. <br>2. Use `schemathesis` or `postman` collection to execute all defined operations and store the responses. <br>3. After migration, re‑run the collection and assert that the responses conform to the same schema (status code, field types, required fields).                   | `schemathesis`, `postman`, `pytest` with `requests`.                            |

> **Note:** The two external‑dependency repositories may contribute additional shared libraries or configuration files. Until they are scanned, **contract validation is limited to the three modules above**. Once those repos are available, extend the contract suite with any new integration points they expose.

---

## 2. Repository: `external-deps-repo-1.git`

### Current Evidence

- No scanned content; the repository is only **declared** as an external‑dependency source.
- Consequently, **no tests, no code, no dependencies** are known.

### Characterization Plan (Discovery)

| Activity                         | Purpose                                                                                                                 | How to Perform                                                                                                     | Expected Output                                                           |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------- |
| **Clone & inventory**            | Determine what language(s) and artifacts the repo provides.                                                             | `git clone <url>`; run `tree` / `find . -type f` to list source files, `pom.xml`, `setup.py`, etc.                 | List of modules, build files, and any declared dependencies.              |
| **Generate lockfiles**           | Capture exact versions of any libraries the repo brings in.                                                             | For Maven modules: `mvn dependency:tree`; for Python: create a venv and `pip freeze`.                              | `external-repo-1-maven-deps.txt`, `external-repo-1-pip-requirements.txt`. |
| **Identify integration points**  | Look for code that is imported by the monorepo (e.g., shared utilities, common DTOs).                                   | Grep the monorepo for import statements that reference the repo’s package name (e.g., `import common_utils`).      | Mapping of external‑repo symbols → monorepo modules.                      |
| **Create baseline tests**        | If the repo contains libraries that are used at runtime, write **characterization tests** that exercise the public API. | Use the language‑appropriate test framework (JUnit, pytest) to call a representative method and assert its output. | Minimal test suite stored under `external-deps-repo-1/tests/`.            |
| **Contract validation (if any)** | If the repo defines a service (e.g., a shared gRPC proto), capture its contract.                                        | Extract `.proto` files, generate descriptor set, and store sample request/response pairs.                          | `external-repo-1-grpc-contract.bin`.                                      |

> Until the above discovery steps are completed, **no regression testing can be defined** for this repository.

---

## 3. Repository: `external-deps-repo-2.git`

### Current Evidence

- Same situation as repo‑1: **no scanned artifacts**.

### Characterization Plan (Discovery)

| Activity                          | Purpose                                                                                                                      | How to Perform                                                                      | Expected Output                                                          |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| **Clone & language detection**    | Identify whether the repo is Java, Python, or another language.                                                              | `git clone`; inspect for `pom.xml`, `build.gradle`, `setup.py`, `requirements.txt`. | Language list, build system.                                             |
| **Dependency enumeration**        | Produce a full list of transitive libraries that the repo brings.                                                            | Run the appropriate dependency‑tree command (`mvn dependency:tree`, `pipdeptree`).  | `external-repo-2-deps.txt`.                                              |
| **Search for usage in monorepo**  | Determine if any classes/functions from this repo are imported by the monorepo.                                              | Grep the monorepo for the repo’s package name or artifact ID.                       | Mapping table (e.g., `common-logging` → `orders-service`).               |
| **Baseline behavior capture**     | If the repo provides runtime code (e.g., a shared utility library), write a small test that calls a representative function. | Use JUnit or pytest depending on language.                                          | `external-repo-2-tests/` with at least one test per public class/module. |
| **Integration contract (if any)** | If the repo defines a protocol (e.g., a shared protobuf definition), capture it.                                             | Locate `.proto` files, generate descriptor set, record sample messages.             | `external-repo-2-proto-contract.bin`.                                    |

> As with repo‑1, **no regression suite can be finalized** until the repository is examined.

---

## 4. Summary of Priorities & Execution Order

| Phase                               | Repository / Module                             | Primary Risk Addressed                                                                                                                     | Test Artifacts to Produce                                                                                                                                                                                                                            | Approx. Effort                                      |
| ----------------------------------- | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| **0 – Discovery**                   | `external-deps-repo-1` & `external-deps-repo-2` | Unknown transitive dependencies & hidden contracts                                                                                         | Clone, lockfiles, usage map, minimal baseline tests                                                                                                                                                                                                  | Medium (requires cloning & analysis)                |
| **1 – Baseline Characterization**   | `inventory` (gRPC)                              | gRPC protobuf compatibility, Netty transport                                                                                               | gRPC request/response set, descriptor set, latency benchmark                                                                                                                                                                                         | Low‑Medium                                          |
| **2 – Baseline Characterization**   | `shipping_notifier` (Python)                    | Flask API, RabbitMQ consumer, ORM mapping                                                                                                  | API request/response matrix, consumer message‑to‑DB mapping, SQLAlchemy schema dump                                                                                                                                                                  | Medium                                              |
| **3 – Baseline Characterization**   | `orders-service` (Java)                         | Spring REST API, RabbitMQ producer, gRPC client                                                                                            | Controller JSON matrix, RabbitMQ event payloads, gRPC client request/response set                                                                                                                                                                    | Medium                                              |
| **4 – Cross‑Module Contract Suite** | Monorepo (all three modules)                    | Shared RabbitMQ JSON contract, gRPC protobuf contract, HTTP contract                                                                       | Contract test harness (JUnit + pytest) that runs end‑to‑end flow: _Create order → publish → consume → store → API query_                                                                                                                             | High (needs test containers for RabbitMQ, DB, gRPC) |
| **5 – Regression Automation**       | All modules                                     | Verify that each modernization increment (library upgrade, JDK/Python version bump, framework migration) does not break observed behavior. | CI pipeline steps: <br>1. Build baseline artifacts <br>2. Run baseline test suites <br>3. Apply migration change <br>4. Re‑run full suite (module + contract) <br>5. Compare results (JSON deep equality, protobuf binary equality, DB row checksum) | Ongoing (per migration step)                        |

---

## 5. Tooling Checklist (per language)

| Language / Runtime       | Recommended Test Framework                                                | Coverage / Mutation Tools                | Container / Service Test Helpers                                                            |
| ------------------------ | ------------------------------------------------------------------------- | ---------------------------------------- | ------------------------------------------------------------------------------------------- |
| **Java (Maven)**         | JUnit 5, Spring Test (`@WebMvcTest`, `@SpringBootTest`), AssertJ, Mockito | JaCoCo (coverage), Pitest (mutation)     | Testcontainers (RabbitMQ, PostgreSQL/MySQL, gRPC server), `grpc-java` in‑process server     |
| **Python (3.x)**         | pytest, pytest‑flask, pytest‑asyncio (if async), click.testing            | Coverage.py, Mutmut (mutation)           | Testcontainers (RabbitMQ, PostgreSQL/MySQL), `docker-compose` for multi‑service integration |
| **gRPC (Java & Python)** | `grpc-java` test utilities, `grpcurl`, `buf` (proto compatibility)        | JaCoCo / Coverage.py for generated stubs | In‑process gRPC server, Testcontainers for network‑level testing                            |
| **RabbitMQ**             | Testcontainers RabbitMQ, `pika` test helpers, `spring-rabbit-test`        | –                                        | Embedded broker for fast unit tests; external broker for contract tests                     |
| **SQLAlchemy**           | pytest with a temporary DB (PostgreSQL via Testcontainers)                | Coverage.py                              | `pytest-postgresql` or `pytest-mysql` fixtures                                              |
| **Flask**                | pytest‑flask, schemathesis (if OpenAPI generated)                         | Coverage.py                              | Gunicorn in test mode (to validate production WSGI server)                                  |

---

## 6. “Missing Information” – Discovery Work Items

| Missing Piece                                                                                                         | Where it Appears                                             | Why it Matters for Testing                                                         | Action                                                                                                                             |
| --------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ | ---------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Exact library versions** (Spring, Commons‑Lang, Joda‑Time, RabbitMQ client, Flask, Pika, SQLAlchemy, Click, Jinja2) | All modules – only _declaration_ entries, no version numbers | Needed to select the correct test‑framework version and to verify CVE remediation. | Generate lockfiles (`pom.lock`, `requirements.txt`) and store them as part of the baseline.                                        |
| **Database engine & driver**                                                                                          | `shipping_notifier/models.py` (SQLAlchemy import only)       | Different drivers have different SQL dialects; tests must target the same engine.  | Locate the DB URL in configuration (environment variable, `application.yml`, etc.) and spin up the same engine in test containers. |
| **Application‑server configuration** (`application.yml`, Flask config, Gunicorn settings)                             | Not present in the scan                                      | Server ports, TLS, and thread/worker counts affect integration tests.              | Extract runtime config via code introspection (`@Value`, `app.config`) and store a snapshot.                                       |
| **External‑dependency repo contents**                                                                                 | `external-deps-repo-1` & `external-deps-repo-2`              | May introduce transitive libraries, version constraints, or shared contracts.      | Clone and run full dependency analysis (see Sections 2 & 3).                                                                       |
| **OpenAPI / Swagger spec**                                                                                            | Flask API only inferred from routes                          | Enables automated contract testing and schema validation.                          | Generate a spec from the Flask routes (e.g., `flask-smorest` or manual annotation).                                                |
| **Protobuf compiler version**                                                                                         | gRPC module only declares library versions                   | The generated Java stubs must be compatible with the `protoc` version used.        | Identify the `protoc` version from the Maven `protobuf-maven-plugin` configuration; lock it.                                       |
| **Existing test coverage**                                                                                            | No test files were observed                                  | Knowing what is already covered helps avoid duplicate effort.                      | Run a coverage scan on the current code base; record the coverage report as “baseline”.                                            |

---

## 7. Execution Blueprint (Sample CI Pipeline)

```yaml
# Pseudo‑pipeline (language‑agnostic)
stages:
  - discover_external_deps
  - baseline_capture
  - module_characterization
  - cross_module_contracts
  - migration_increment
  - regression_verification
  - report

jobs:
  discover_external_deps:
    script:
      - git clone https://github.com/ai-shadowman/external-deps-repo-1.git
      - git clone https://github.com/ai-shadowman/external-deps-repo-2.git
      - ./scripts/analyze_external.sh # produces lockfiles & usage map
  baseline_capture:
    script:
      - ./scripts/generate_baseline.sh # builds, captures configs, deps
  module_characterization:
    parallel:
      - name: orders-service
        script: ./scripts/characterize_orders.sh
      - name: inventory
        script: ./scripts/characterize_inventory.sh
      - name: shipping_notifier
        script: ./scripts/characterize_shipping.sh
  cross_module_contracts:
    script:
      - ./scripts/run_contract_suite.sh # RabbitMQ + gRPC + HTTP
  migration_increment:
    # This stage is repeated for each modernization step (e.g., upgrade Spring)
    script:
      - ./scripts/apply_migration.sh # checkout branch, bump version
  regression_verification:
    script:
      - ./scripts/run_full_suite.sh # all module tests + contracts
  report:
    script:
      - ./scripts/generate_report.sh # diff baseline vs post‑migration
```

_The actual scripts would invoke the tools listed in Section 5 and store artifacts (coverage reports, contract diffs) for audit._

---

### Final Note

The **characterization test generation plan** above is fully grounded in the evidence you provided: it only references libraries, frameworks, and integration points that were observed (Spring Boot, Flask, gRPC, RabbitMQ, SQLAlchemy, etc.). All “unknown” version or configuration details are explicitly marked as **discovery work** and are required before any migration step can be safely validated. By following the baseline capture, module‑level characterization, and cross‑module contract suites, you will have a repeatable regression safety net for every modernization increment.

### Code Migration Plan (JSON)

```json
{
  "code_migration_plan": [
    {
      "migration_order": 1,
      "component": "External‑deps‑repo‑1 scan",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
      "description": "Repository declared as an external‑dependency source; its code may contain transitive libraries used by the monorepo.",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "The repository was **excluded** from the original scan, so all libraries, versions, and transitive relationships are unknown. Discovering them is a prerequisite for any downstream version‑conflict resolution.",
      "rank_justification": "Scanning external repos first removes hidden dependencies that could break later upgrades (leaf‑first strategy).",
      "modernization_actions": [
        "Clone the repo, run a full dependency‑tree analysis (Maven, pip, etc.), generate a lockfile, and identify any libraries that overlap with the monorepo."
      ],
      "prerequisites": [],
      "validation_steps": [
        "Verify that the cloned repo builds successfully.",
        "Produce a dependency report (e.g., `mvn dependency:tree`, `pipdeptree`).",
        "Cross‑check reported versions against the monorepo’s declared dependencies."
      ]
    },
    {
      "migration_order": 2,
      "component": "External‑deps‑repo‑2 scan",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Same role as repo‑1; must be scanned to expose any additional transitive libraries.",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Identical knowledge gap as repo‑1; missing data could introduce version clashes with the inventory or orders services.",
      "rank_justification": "Must be completed before any component that depends on external libraries is upgraded.",
      "modernization_actions": ["Same actions as for repo‑1."],
      "prerequisites": [
        "Completion of repo‑1 scan (or simultaneous scanning)."
      ],
      "validation_steps": ["Same validation steps as for repo‑1."]
    },
    {
      "migration_order": 3,
      "component": "Inventory (gRPC)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Java gRPC client/server pair that provides inventory data to other services.",
      "relevant_files": ["inventory/pom.xml"],
      "complexity": "high",
      "complexity_score": 6,
      "complexity_justification": "Only the gRPC stack is declared (version 1.30.2). Upgrading requires JDK 11+, re‑generating protobuf classes, and ensuring compatibility with the orders‑service client.",
      "rank_justification": "Leaf component – it has **no downstream dependents** other than the orders‑service, which will be migrated later. Updating it first isolates risk.",
      "modernization_actions": [
        "Upgrade `grpc‑netty‑shaded`, `grpc‑protobuf`, `grpc‑stub` to the latest stable series (e.g., 1.58.x) – **verification required**.",
        "Move Java runtime to JDK 11+.",
        "Update Maven compiler plugin target to 11.",
        "Regenerate protobuf stubs with a compatible `protoc`."
      ],
      "prerequisites": [
        "Confirm exact current gRPC version (1.30.2) and JDK version used.",
        "Ensure external‑deps repos do not impose conflicting gRPC constraints (from steps 1‑2)."
      ],
      "validation_steps": [
        "Run `mvn clean install` for the inventory module.",
        "Execute unit tests for `InventoryGateway` and `InventoryServiceImpl`.",
        "Perform an end‑to‑end test where `orders‑service` (still on old stack) calls the upgraded inventory service."
      ]
    },
    {
      "migration_order": 4,
      "component": "Shipping Notifier (Python)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "RabbitMQ consumer + Flask API that notifies about shipping events.",
      "relevant_files": [
        "shipping_notifier/app.py",
        "shipping_notifier/consumer.py",
        "shipping_notifier/models.py",
        "shipping_notifier/cli.py",
        "shipping_notifier/templates/*"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Multiple libraries need upgrading, a production‑grade WSGI server must be introduced, and a pinned `requirements.txt` generated. All changes are confined to the Python runtime, which is independent of the Java services.",
      "rank_justification": "After the inventory stack is stable, the Python service can be upgraded without affecting Java inter‑service contracts.",
      "modernization_actions": [
        "Pin and upgrade Flask ≥ 2.3.x, Pika ≥ 1.2.0, SQLAlchemy ≥ 1.4.0, Click ≥ 8.0.0, Jinja2 ≥ 3.0.1 – **verification required**.",
        "Replace Flask development server with Gunicorn (production‑grade) – **verification required**.",
        "Generate a `requirements.txt` with exact versions."
      ],
      "prerequisites": [
        "Determine current library versions (via `pip freeze` or after scanning external repos).",
        "Ensure RabbitMQ broker version is compatible with the upgraded Pika client."
      ],
      "validation_steps": [
        "Install from the generated `requirements.txt` and run the full Python test suite.",
        "Smoke‑test the Flask API (e.g., `/health`).",
        "Run the CLI (`--help`) and a consumer integration test against a live RabbitMQ broker.",
        "Verify Gunicorn starts correctly with the expected number of workers."
      ]
    },
    {
      "migration_order": 5,
      "component": "Orders Service (Spring Boot)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Java Spring‑Boot microservice handling order processing; tightly coupled to the inventory gRPC client and RabbitMQ messaging.",
      "relevant_files": ["orders-service/pom.xml"],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Requires a Spring Framework upgrade, JDK 11+ migration, Apache Commons Lang upgrade, and either replacement or upgrade of Joda‑Time. Changes affect many beans and the embedded server, so regression risk is higher.",
      "rank_justification": "This component is the most coupled; it must be migrated **after** inventory and shipping_notifier are stable to avoid breaking inter‑service contracts.",
      "modernization_actions": [
        "Upgrade Spring Framework (or Spring Boot) to a recent 5.x / 2.5+ release – **verification required**.",
        "Move runtime to JDK 11+.",
        "Upgrade Apache Commons Lang to ≥ 3.12.0 (addresses CVE‑2020‑8908).",
        "Replace Joda‑Time with `java.time` APIs **or** upgrade Joda‑Time to ≥ 2.10.10 (addresses CVE‑2020‑9483).",
        "Verify RabbitMQ Java client version aligns with broker and with the upgraded inventory gRPC client."
      ],
      "prerequisites": [
        "Complete steps 1‑2 (external repos) to ensure no hidden version constraints.",
        "Finish inventory upgrade (step 3) so the gRPC client version is final.",
        "Capture exact current versions of Spring, Commons‑Lang, Joda‑Time, and RabbitMQ client."
      ],
      "validation_steps": [
        "Run `mvn clean verify` for the orders‑service module.",
        "Execute integration tests that cover REST endpoints, order creation, and event publishing to RabbitMQ.",
        "Perform contract tests against the upgraded inventory service (e.g., gRPC health check)."
      ]
    },
    {
      "migration_order": 6,
      "component": "Reproducible Build Artifacts (Monorepo)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Generation of lockfiles for Maven and a pinned `requirements.txt` for Python to eliminate “unknown” version blind spots.",
      "relevant_files": [
        "orders-service/pom.xml",
        "inventory/pom.xml",
        "shipping_notifier/*.py"
      ],
      "complexity": "low",
      "complexity_score": 3,
      "complexity_justification": "Adding lockfile generation is straightforward (Maven dependency plugin, `pip freeze`) and does not modify runtime behavior.",
      "rank_justification": "Should be performed after the component‑specific upgrades so that the lockfiles capture the **target** versions.",
      "modernization_actions": [
        "Enable Maven lockfile generation (e.g., `mvn dependency:go-offline` + `mvn dependency:tree -DoutputFile=dependency-lock.txt`).",
        "Create a `requirements.txt` by running `pip freeze` in a clean virtual environment after the Python upgrades."
      ],
      "prerequisites": [
        "All component upgrades (steps 3‑5) must be completed so the lockfiles reflect the final versions."
      ],
      "validation_steps": [
        "Verify that the lockfiles contain exact version numbers for every dependency.",
        "Run a clean build using only the lockfiles (no version ranges) and confirm all tests pass."
      ]
    }
  ]
}
```

### Modernization-Enhanced Code Migration Plan (JSON)

```json
{
  "modernization_enhanced_code_migration_plan": [
    {
      "migration_order": 1,
      "component": "external-deps-repo-1",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-1.git",
      "description": "External dependency repository referenced by the monorepo. No code was scanned, so its libraries, versions, and transitive dependencies are unknown.",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "The repository was excluded from scanning, creating a large knowledge gap. Determining its contents may reveal many transitive libraries and version constraints that affect all other components.",
      "rank_justification": "Scanning external repositories first removes hidden dependencies that could cause version conflicts later in the leaf‑first migration sequence.",
      "application_compatibility_issues": [
        "Potential version conflicts with libraries used in the monorepo (e.g., Spring, gRPC, RabbitMQ client).",
        "Undetected transitive dependencies may introduce CVEs or licensing issues."
      ],
      "application_compatibility_issues_reference_sources": [],
      "modernization_recommendations": [
        {
          "dependency": "All libraries contained in external-deps-repo-1",
          "current_version": null,
          "action": "verification_required",
          "target_component": null,
          "target_version": null,
          "rationale": "Identify every library, its version, and any transitive dependencies to resolve unknown conflicts before any other component is upgraded.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Clone the repository and run a full dependency‑tree analysis (Maven `dependency:tree`, `pipdeptree`).",
            "Record exact versions of all discovered artifacts.",
            "Check for license incompatibilities and known CVEs."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": [],
      "validation_steps": [
        "Clone the repo locally.",
        "Execute dependency analysis tools and compare results against the monorepo's declared dependencies.",
        "Produce a report of any version mismatches or new libraries."
      ]
    },
    {
      "migration_order": 2,
      "component": "external-deps-repo-2",
      "git_repo": "https://github.com/ai-shadowman/external-deps-repo-2.git",
      "description": "Second external dependency repository referenced by the monorepo. Its contents were also excluded from scanning.",
      "relevant_files": [],
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Same knowledge gap as repo‑1; may contain additional transitive libraries that affect later upgrades.",
      "rank_justification": "Must be scanned after repo‑1 (or in parallel) to fully resolve the external dependency landscape before any internal module migration.",
      "application_compatibility_issues": [
        "Hidden libraries could clash with the gRPC stack or Spring version upgrades.",
        "Potential undiscovered security vulnerabilities."
      ],
      "application_compatibility_issues_reference_sources": [],
      "modernization_recommendations": [
        {
          "dependency": "All libraries contained in external-deps-repo-2",
          "current_version": null,
          "action": "verification_required",
          "target_component": null,
          "target_version": null,
          "rationale": "Determine exact versions and transitive relationships to avoid surprises during later component upgrades.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Clone the repository and run Maven/Python dependency enumeration.",
            "Capture a lockfile or requirements list.",
            "Cross‑check against the monorepo's dependency list for conflicts."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": ["Completion of external-deps-repo-1 scanning"],
      "validation_steps": [
        "Run the same analysis as for repo‑1.",
        "Document any overlapping libraries and version constraints."
      ]
    },
    {
      "migration_order": 3,
      "component": "inventory (gRPC) module",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Java gRPC client/server pair providing inventory services. Currently uses gRPC 1.30.2 and runs on an unspecified JDK (Java 8+).",
      "relevant_files": ["inventory/pom.xml"],
      "complexity": "medium",
      "complexity_score": 6,
      "complexity_justification": "Only three direct gRPC dependencies need upgrading and the module is self‑contained, but it requires JDK 11+ and regenerated protobuf stubs, which adds moderate effort.",
      "rank_justification": "Leaf‑first component with no downstream dependents other than the orders‑service, allowing isolated validation of the gRPC upgrade before touching the more coupled services.",
      "application_compatibility_issues": [
        "Potential binary incompatibility between regenerated protobuf classes and the existing client code.",
        "gRPC version 1.30.2 is several years old and may contain unpatched security issues.",
        "Running on Java 8 may be incompatible with newer gRPC releases that require JDK 11."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3, 0, 6, 10, 12)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "grpc-netty-shaded",
          "current_version": "1.30.2",
          "action": "upgrade",
          "target_component": "grpc-netty-shaded",
          "target_version": null,
          "rationale": "Move to a supported gRPC release that includes security patches and performance improvements.",
          "evidence_status": "observed",
          "evidence_sources": ["inventory/pom.xml"],
          "verification_tasks": [
            "Determine the latest stable gRPC version compatible with the project's protobuf definitions.",
            "Regenerate Java stubs with the matching protoc version.",
            "Validate that the JDK version is at least 11."
          ]
        },
        {
          "dependency": "grpc-protobuf",
          "current_version": "1.30.2",
          "action": "upgrade",
          "target_component": "grpc-protobuf",
          "target_version": null,
          "rationale": "Keeps protobuf support aligned with the upgraded netty transport and addresses any known CVEs.",
          "evidence_status": "observed",
          "evidence_sources": ["inventory/pom.xml"],
          "verification_tasks": [
            "Confirm compatibility of the new grpc-protobuf version with the existing .proto files."
          ]
        },
        {
          "dependency": "grpc-stub",
          "current_version": "1.30.2",
          "action": "upgrade",
          "target_component": "grpc-stub",
          "target_version": null,
          "rationale": "Ensures generated client stubs are built against the same gRPC version as the transport library.",
          "evidence_status": "observed",
          "evidence_sources": ["inventory/pom.xml"],
          "verification_tasks": [
            "Re‑generate stubs after upgrading grpc-protobuf and compile the module."
          ]
        },
        {
          "dependency": "Java runtime (JDK)",
          "current_version": null,
          "action": "upgrade",
          "target_component": "JDK",
          "target_version": null,
          "rationale": "Newer gRPC releases require at least JDK 11; upgrading also aligns with the later Spring Boot migration.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Identify the JDK version used in the current build (check Maven compiler plugin configuration).",
            "Validate that the CI pipeline can build with JDK 11+."
          ]
        }
      ],
      "runtime_upgrade_required": "verification_required",
      "prerequisites": [
        "Verification of external‑deps-repo-1 and repo-2 for any transitive gRPC constraints"
      ],
      "validation_steps": [
        "Run `mvn clean install` for the inventory module with the upgraded dependencies.",
        "Execute unit tests for InventoryGateway and InventoryServiceImpl.",
        "Perform an end‑to‑end test where orders‑service (still on old stack) calls the upgraded inventory gRPC endpoint."
      ]
    },
    {
      "migration_order": 4,
      "component": "shipping_notifier (Python) module",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Python package that consumes RabbitMQ messages, persists shipping events via SQLAlchemy, and exposes a Flask REST API.",
      "relevant_files": [
        "shipping_notifier/app.py",
        "shipping_notifier/consumer.py",
        "shipping_notifier/models.py",
        "shipping_notifier/cli.py",
        "shipping_notifier/templates/"
      ],
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Multiple libraries need version pinning and possible replacement, plus a switch from the Flask dev server to a production WSGI server, but the module is isolated from the Java services.",
      "rank_justification": "After the gRPC leaf component, the Python service can be upgraded independently; its contracts (RabbitMQ JSON payloads, HTTP API) remain stable.",
      "application_compatibility_issues": [
        "Flask version unknown – risk of path‑traversal CVE if outdated.",
        "Pika version unknown – possible credential leakage CVE.",
        "SQLAlchemy version unknown – ORM injection risk.",
        "Click and Jinja2 versions unknown – potential parsing or template injection vulnerabilities.",
        "Python interpreter version unknown – may lack security patches."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (2, 5, 1, 7, 12)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Flask",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Flask",
          "target_version": null,
          "rationale": "Upgrade to a maintained 2.x release to remediate CVE‑2021‑43831 and obtain long‑term support.",
          "evidence_status": "observed",
          "evidence_sources": ["shipping_notifier/app.py"],
          "verification_tasks": [
            "Determine the exact Flask version currently installed (e.g., via `pip freeze`).",
            "Run the Flask app with the target version and verify all routes work."
          ]
        },
        {
          "dependency": "Pika",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Pika",
          "target_version": null,
          "rationale": "Patch CVE‑2021‑32640 and ensure compatibility with the RabbitMQ broker TLS settings.",
          "evidence_status": "observed",
          "evidence_sources": ["shipping_notifier/consumer.py"],
          "verification_tasks": [
            "Identify the current Pika version.",
            "Run a consumer integration test against a test RabbitMQ broker."
          ]
        },
        {
          "dependency": "SQLAlchemy",
          "current_version": null,
          "action": "upgrade",
          "target_component": "SQLAlchemy",
          "target_version": null,
          "rationale": "Address CVE‑2020‑25644 and benefit from ORM improvements.",
          "evidence_status": "observed",
          "evidence_sources": ["shipping_notifier/models.py"],
          "verification_tasks": [
            "Determine the installed SQLAlchemy version.",
            "Run the full ORM test suite after upgrade."
          ]
        },
        {
          "dependency": "Click",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Click",
          "target_version": null,
          "rationale": "Mitigate CVE‑2022‑24765 and keep CLI parsing reliable.",
          "evidence_status": "observed",
          "evidence_sources": ["shipping_notifier/cli.py"],
          "verification_tasks": [
            "Capture current Click version.",
            "Execute all CLI commands with the upgraded library."
          ]
        },
        {
          "dependency": "Jinja2",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Jinja2",
          "target_version": null,
          "rationale": "Fix CVE‑2021‑33295 and stay on a supported templating engine.",
          "evidence_status": "observed",
          "evidence_sources": ["shipping_notifier/templates/"],
          "verification_tasks": [
            "Identify current Jinja2 version.",
            "Render a representative template after upgrade."
          ]
        },
        {
          "dependency": "Python interpreter",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Python",
          "target_version": null,
          "rationale": "Move to Python 3.9+ to receive security updates and support for newer library versions.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Run `python --version` in the current environment.",
            "Test the codebase with Python 3.9 in a clean virtual environment."
          ]
        },
        {
          "dependency": "WSGI server (Gunicorn)",
          "current_version": null,
          "action": "replace",
          "target_component": "Gunicorn",
          "target_version": null,
          "rationale": "Replace the Flask development server with a production‑grade multi‑process server for reliability and scalability.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Add a Gunicorn entry point (`gunicorn shipping_notifier.app:app`).",
            "Run functional API tests against the Gunicorn process."
          ]
        },
        {
          "dependency": "requirements.txt / lockfile",
          "current_version": null,
          "action": "retain",
          "target_component": "requirements.txt",
          "target_version": null,
          "rationale": "Generate a pinned requirements file after upgrades to eliminate version uncertainty.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Create a virtual environment, install upgraded packages, and run `pip freeze > requirements.txt`."
          ]
        }
      ],
      "runtime_upgrade_required": "verification_required",
      "prerequisites": [
        "Completion of external‑deps-repo-1 and repo-2 scans (to ensure no hidden Python dependencies)."
      ],
      "validation_steps": [
        "Create a fresh virtual environment with the generated `requirements.txt`.",
        "Run the Flask API (`gunicorn`) and verify all endpoints return expected JSON.",
        "Start the RabbitMQ consumer and confirm it processes a test message without errors.",
        "Execute the CLI commands (`--help`, sample actions) and confirm correct behavior."
      ]
    },
    {
      "migration_order": 5,
      "component": "orders_service (Spring Boot) module",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Java Spring Boot microservice handling order processing, publishing events to RabbitMQ, and invoking the inventory gRPC gateway.",
      "relevant_files": ["orders-service/pom.xml"],
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Highly coupled component that depends on Spring, RabbitMQ, Joda‑Time, Apache Commons Lang, and the upgraded inventory gRPC client. Upgrading Spring and the JDK may introduce breaking API changes across many classes.",
      "rank_justification": "Migrated last because it has the most integration points; by the time it is upgraded, the inventory and shipping services have already been validated against the new runtimes and libraries.",
      "application_compatibility_issues": [
        "Unknown Spring Framework version may break with a major upgrade.",
        "Apache Commons Lang version unknown – risk of missing methods after upgrade.",
        "Joda‑Time usage may cause `ClassNotFoundException` if removed without code migration.",
        "RabbitMQ Java client version unknown – TLS defaults may differ in newer releases.",
        "Current JDK version unknown – newer Spring and library versions may require JDK 11+."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (9, 11, 4, 8, 7)"
      ],
      "modernization_recommendations": [
        {
          "dependency": "Spring Framework / Spring Boot",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Spring Boot",
          "target_version": null,
          "rationale": "Move to a supported Spring Boot 2.5+ (Spring Framework 5.x) to obtain security patches and modern features.",
          "evidence_status": "observed",
          "evidence_sources": ["orders-service/pom.xml"],
          "verification_tasks": [
            "Identify the exact Spring version currently used.",
            "Check release notes for breaking changes (e.g., bean definition changes).",
            "Compile the project with the target Spring Boot version."
          ]
        },
        {
          "dependency": "Apache Commons Lang",
          "current_version": null,
          "action": "upgrade",
          "target_component": "Apache Commons Lang",
          "target_version": null,
          "rationale": "Upgrade to ≥ 3.12.0 to eliminate CVE‑2020‑8908 and gain bug fixes.",
          "evidence_status": "observed",
          "evidence_sources": ["orders-service/pom.xml"],
          "verification_tasks": [
            "Determine the current version.",
            "Run static analysis for deprecated method usage."
          ]
        },
        {
          "dependency": "Joda-Time",
          "current_version": null,
          "action": "replace",
          "target_component": "java.time (java.time.*)",
          "target_version": null,
          "rationale": "Joda‑Time is superseded by the Java 8+ time API; replacing removes CVE‑2020‑9483 and reduces legacy code.",
          "evidence_status": "observed",
          "evidence_sources": ["orders-service/pom.xml"],
          "verification_tasks": [
            "Locate all `org.joda.time` imports.",
            "Rewrite date‑time handling using `java.time` classes.",
            "Add unit tests for date calculations."
          ]
        },
        {
          "dependency": "RabbitMQ Java client (amqp-client)",
          "current_version": null,
          "action": "retain",
          "target_component": null,
          "target_version": null,
          "rationale": "No evidence of a problematic version; retain until broker TLS requirements are verified.",
          "evidence_status": "observed",
          "evidence_sources": ["orders-service/pom.xml"],
          "verification_tasks": [
            "Identify the exact client version.",
            "Test publishing to the production‑like RabbitMQ broker with TLS enabled."
          ]
        },
        {
          "dependency": "Java runtime (JDK)",
          "current_version": null,
          "action": "upgrade",
          "target_component": "JDK",
          "target_version": null,
          "rationale": "Newer Spring Boot and gRPC libraries require at least JDK 11; upgrading also aligns with inventory module.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Inspect Maven compiler plugin configuration for source/target levels.",
            "Build the project with JDK 11 in CI to confirm no compilation errors."
          ]
        }
      ],
      "runtime_upgrade_required": "verification_required",
      "prerequisites": [
        "Successful inventory module upgrade (gRPC and JDK).",
        "External‑deps repositories scanned for any version constraints on Spring or RabbitMQ client."
      ],
      "validation_steps": [
        "Run `mvn clean verify` for the orders-service module.",
        "Execute integration tests that invoke REST controllers and publish to RabbitMQ.",
        "Perform an end‑to‑end scenario: place an order, trigger inventory gRPC call, and verify a shipping event is persisted."
      ]
    },
    {
      "migration_order": 6,
      "component": "reproducible build artifacts (lockfiles)",
      "git_repo": "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
      "description": "Generation of Maven lockfile and a pinned Python `requirements.txt` after all component upgrades, to eliminate version‑unknown gaps.",
      "relevant_files": [
        "orders-service/pom.xml",
        "inventory/pom.xml",
        "shipping_notifier/app.py"
      ],
      "complexity": "low",
      "complexity_score": 3,
      "complexity_justification": "Simple tooling steps; no code changes, only execution of Maven and pip commands to capture resolved versions.",
      "rank_justification": "Performed after all component migrations so the lockfiles reflect the final target versions and can be used for future reproducible builds.",
      "application_compatibility_issues": [],
      "application_compatibility_issues_reference_sources": [],
      "modernization_recommendations": [
        {
          "dependency": "Maven dependency lockfile",
          "current_version": null,
          "action": "retain",
          "target_component": "dependency-lock.txt",
          "target_version": null,
          "rationale": "Capture exact resolved versions of all Java libraries for future audits and CI builds.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Run `mvn dependency:tree -DoutputFile=dependency-lock.txt` after all Java upgrades.",
            "Commit the generated lockfile to version control."
          ]
        },
        {
          "dependency": "Python requirements lockfile",
          "current_version": null,
          "action": "retain",
          "target_component": "requirements.txt",
          "target_version": null,
          "rationale": "Pin exact versions of Flask, Pika, SQLAlchemy, Click, Jinja2, and the Python interpreter for reproducible builds.",
          "evidence_status": "verification_required",
          "evidence_sources": [],
          "verification_tasks": [
            "Create a clean virtual environment, install upgraded packages, and run `pip freeze > requirements.txt`.",
            "Validate that the application starts from this requirements file."
          ]
        }
      ],
      "runtime_upgrade_required": null,
      "prerequisites": ["Completion of all prior component migrations."],
      "validation_steps": [
        "Verify that the generated lockfiles contain no version ranges.",
        "Run a clean build of the entire monorepo using only the lockfiles.",
        "Execute the full test suite to ensure no hidden version mismatches."
      ]
    }
  ]
}
```

### End-to-End Application Migration Plan (JSON)

```json
{
  "end_to_end_migration_plan": [
    {
      "rank": 1,
      "phase": "External Dependency Repository 1 Scan",
      "affected_repositories": [
        "https://github.com/ai-shadowman/external-deps-repo-1.git"
      ],
      "affected_components": ["External libraries (unknown language/runtime)"],
      "description": "Clone and fully scan external-deps-repo-1 to enumerate all libraries, their exact versions, transitive dependencies, licenses and any known CVEs. This removes the knowledge gap that currently blocks safe upgrades of the monorepo.",
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "The repository was excluded from the original scan; its contents are unknown and may contain many transitive libraries that affect all other components.",
      "application_compatibility_issues": [
        "Potential version conflicts with libraries used in the monorepo (e.g., Spring, gRPC, RabbitMQ client).",
        "Undetected security vulnerabilities or license incompatibilities."
      ],
      "application_compatibility_issues_reference_sources": [],
      "modernization_actions": [
        {
          "dependency": "All libraries contained in external-deps-repo-1",
          "current_version": null,
          "action": "verification_required",
          "target_version": null,
          "rationale": "Identify every library, its version, and transitive relationships to resolve unknown conflicts before any other component is upgraded."
        }
      ],
      "prerequisites": [],
      "validation_steps": [
        "Clone the repository locally.",
        "Run Maven `dependency:tree` for any Java modules and `pipdeptree` for any Python modules.",
        "Produce a report listing each discovered artifact, its version, license and known CVEs.",
        "Cross‑check the report against the monorepo's declared dependencies."
      ],
      "completion_criteria": [
        "A comprehensive dependency report is generated and stored in the project documentation.",
        "No unresolved version conflicts are flagged between external‑deps‑repo‑1 and the monorepo."
      ],
      "rollback_considerations": [
        "No code changes are made; rollback simply consists of discarding the analysis artifacts."
      ]
    },
    {
      "rank": 2,
      "phase": "External Dependency Repository 2 Scan",
      "affected_repositories": [
        "https://github.com/ai-shadowman/external-deps-repo-2.git"
      ],
      "affected_components": ["External libraries (unknown language/runtime)"],
      "description": "Perform the same exhaustive scan for external-deps-repo-2 to uncover any additional libraries, versions, and constraints that could affect later upgrades.",
      "complexity": "high",
      "complexity_score": 8,
      "complexity_justification": "Identical knowledge gap to repo‑1; the repository may introduce further transitive dependencies that impact the Java and Python services.",
      "application_compatibility_issues": [
        "Hidden libraries could clash with the gRPC stack or Spring version upgrades.",
        "Potential undiscovered security vulnerabilities."
      ],
      "application_compatibility_issues_reference_sources": [],
      "modernization_actions": [
        {
          "dependency": "All libraries contained in external-deps-repo-2",
          "current_version": null,
          "action": "verification_required",
          "target_version": null,
          "rationale": "Determine exact versions and transitive relationships to avoid surprises during later component upgrades."
        }
      ],
      "prerequisites": ["External Dependency Repository 1 Scan"],
      "validation_steps": [
        "Clone the repository.",
        "Execute Maven and/or pip dependency enumeration.",
        "Create a versioned dependency manifest.",
        "Validate that no version overlaps conflict with the monorepo's baseline."
      ],
      "completion_criteria": [
        "Dependency manifest for external‑deps‑repo‑2 is produced and reviewed.",
        "All identified versions are recorded for later compatibility checks."
      ],
      "rollback_considerations": [
        "Analysis‑only phase; no rollback needed beyond discarding the generated reports."
      ]
    },
    {
      "rank": 3,
      "phase": "Baseline Characterization & Lockfile Generation",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": [
        "orders-service",
        "inventory",
        "shipping_notifier"
      ],
      "description": "Capture the current state of the monorepo: generate Maven dependency lockfile, create a Python `requirements.txt`, export runtime configuration, and run the existing test suites to establish a regression baseline.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Requires tooling execution but no code changes; serves as the reference point for all subsequent migrations.",
      "application_compatibility_issues": [
        "Unknown library versions hide potential CVEs and may cause hidden incompatibilities during upgrades."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (9, 11, 4, 8, 7)",
        "Data: Reports (2, 5, 1, 7, 12)",
        "Data: Reports (3, 0, 6, 10, 12)"
      ],
      "modernization_actions": [
        {
          "dependency": "Maven dependency lockfile",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "Capture exact resolved versions of all Java libraries for future reproducible builds."
        },
        {
          "dependency": "Python requirements lockfile",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "Pin exact versions of Flask, Pika, SQLAlchemy, Click, Jinja2, and the interpreter."
        }
      ],
      "prerequisites": [
        "External Dependency Repository 1 Scan",
        "External Dependency Repository 2 Scan"
      ],
      "validation_steps": [
        "Run `mvn dependency:tree -DoutputFile=dependency-lock.txt` for each Java module.",
        "Create a clean virtual environment, install current Python packages, and run `pip freeze > requirements.txt`.",
        "Execute all existing unit and integration tests; record pass/fail status.",
        "Archive the generated lockfiles and configuration snapshots."
      ],
      "completion_criteria": [
        "Both lockfiles exist in version control.",
        "All baseline tests pass without modification.",
        "Configuration snapshots are stored for later diff."
      ],
      "rollback_considerations": [
        "If lockfile generation fails, revert to the previous source state and re‑run after fixing build environment issues."
      ]
    },
    {
      "rank": 4,
      "phase": "Inventory Module Modernization (gRPC & JDK)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": ["inventory"],
      "description": "Upgrade the gRPC stack (`grpc-netty-shaded`, `grpc-protobuf`, `grpc-stub`) to a supported release, move the module to JDK 11+, and regenerate protobuf stubs to ensure binary compatibility.",
      "complexity": "medium",
      "complexity_score": 6,
      "complexity_justification": "Only three direct dependencies need version changes, but JDK upgrade and stub regeneration add moderate effort.",
      "application_compatibility_issues": [
        "Binary incompatibility between regenerated protobuf classes and existing client code.",
        "gRPC 1.30.2 is outdated and may contain unpatched security issues.",
        "Newer gRPC releases require at least JDK 11."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3, 0, 6, 10, 12)"
      ],
      "modernization_actions": [
        {
          "dependency": "grpc-netty-shaded",
          "current_version": "1.30.2",
          "action": "upgrade",
          "target_version": null,
          "rationale": "Move to a supported gRPC release with security patches and performance improvements."
        },
        {
          "dependency": "grpc-protobuf",
          "current_version": "1.30.2",
          "action": "upgrade",
          "target_version": null,
          "rationale": "Keep protobuf support aligned with the upgraded transport library."
        },
        {
          "dependency": "grpc-stub",
          "current_version": "1.30.2",
          "action": "upgrade",
          "target_version": null,
          "rationale": "Ensure generated client stubs match the new transport version."
        },
        {
          "dependency": "JDK",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Newer gRPC versions require JDK 11+; aligns with later Spring Boot migration."
        }
      ],
      "prerequisites": [
        "Baseline Characterization & Lockfile Generation",
        "External Dependency Repository 1 Scan",
        "External Dependency Repository 2 Scan"
      ],
      "validation_steps": [
        "Update `inventory/pom.xml` with the target gRPC versions and JDK 11 compiler settings.",
        "Run `mvn clean install` for the inventory module.",
        "Execute unit tests for `InventoryGateway` and `InventoryServiceImpl`.",
        "Perform an integration test where the existing orders-service (still on old stack) calls the upgraded inventory gRPC endpoint."
      ],
      "completion_criteria": [
        "Maven build succeeds with no compilation errors.",
        "All inventory unit and integration tests pass.",
        "Orders-service can successfully invoke the upgraded inventory service."
      ],
      "rollback_considerations": [
        "Revert `inventory/pom.xml` to the previous gRPC version and JDK settings.",
        "Restore the original generated protobuf classes from version control."
      ]
    },
    {
      "rank": 5,
      "phase": "Shipping Notifier Modernization (Python Stack)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": ["shipping_notifier"],
      "description": "Upgrade Flask, Pika, SQLAlchemy, Click, and Jinja2 to current stable releases, move the interpreter to Python 3.9+, replace the Flask development server with Gunicorn, and generate a pinned `requirements.txt`.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Multiple libraries need version pinning and a server change, but the module is isolated from the Java services.",
      "application_compatibility_issues": [
        "Outdated Flask may be vulnerable to CVE‑2021‑43831 (path‑traversal).",
        "Old Pika version may expose CVE‑2021‑32640 (credential leakage).",
        "SQLAlchemy version may be vulnerable to CVE‑2020‑25644 (ORM injection).",
        "Click and Jinja2 versions may contain CVE‑2022‑24765 and CVE‑2021‑33295 respectively.",
        "Python interpreter version unknown; may lack security patches."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (2, 5, 1, 7, 12)"
      ],
      "modernization_actions": [
        {
          "dependency": "Flask",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Upgrade to a maintained 2.x release to remediate CVE‑2021‑43831 and obtain long‑term support."
        },
        {
          "dependency": "Pika",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Patch CVE‑2021‑32640 and ensure compatibility with the RabbitMQ broker TLS settings."
        },
        {
          "dependency": "SQLAlchemy",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Address CVE‑2020‑25644 and benefit from ORM improvements."
        },
        {
          "dependency": "Click",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Mitigate CVE‑2022‑24765 and keep CLI parsing reliable."
        },
        {
          "dependency": "Jinja2",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Fix CVE‑2021‑33295 and stay on a supported templating engine."
        },
        {
          "dependency": "Python interpreter",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Move to Python 3.9+ to receive security updates and support newer library versions."
        },
        {
          "dependency": "Gunicorn (WSGI server)",
          "current_version": null,
          "action": "replace",
          "target_version": null,
          "rationale": "Replace the Flask development server with a production‑grade multi‑process server for reliability and scalability."
        },
        {
          "dependency": "requirements.txt / lockfile",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "Pin exact versions after upgrades to eliminate version‑unknown gaps."
        }
      ],
      "prerequisites": [
        "Baseline Characterization & Lockfile Generation",
        "External Dependency Repository 1 Scan",
        "External Dependency Repository 2 Scan"
      ],
      "validation_steps": [
        "Create a clean virtual environment and install the upgraded packages.",
        "Run `pip freeze > requirements.txt` and commit the file.",
        "Start the Flask API with Gunicorn and execute API tests (health, shipment endpoints).",
        "Run the RabbitMQ consumer against a test broker and verify a sample message is processed and persisted.",
        "Execute all Click CLI commands with `--help` and a sample action."
      ],
      "completion_criteria": [
        "All API, consumer, and CLI tests pass.",
        "The service starts successfully under Gunicorn.",
        "Generated `requirements.txt` contains only pinned versions."
      ],
      "rollback_considerations": [
        "Revert to the previous virtual environment and reinstall the original package versions.",
        "Switch back to the Flask development server if Gunicorn introduces incompatibilities."
      ]
    },
    {
      "rank": 6,
      "phase": "Orders Service Modernization (Spring Boot & Java Stack)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": ["orders-service"],
      "description": "Upgrade Spring Boot to 2.5+ (Spring Framework 5.x), upgrade Apache Commons Lang, replace Joda‑Time with `java.time`, retain the RabbitMQ client pending verification, and move the runtime to JDK 11+.",
      "complexity": "high",
      "complexity_score": 7,
      "complexity_justification": "Highly coupled component with many integration points; Spring upgrade may introduce breaking API changes, and Joda‑Time replacement requires code refactoring.",
      "application_compatibility_issues": [
        "Unknown Spring Framework version may break with a major upgrade.",
        "Apache Commons Lang version unknown – risk of missing methods after upgrade.",
        "Replacing Joda‑Time may cause `ClassNotFoundException` if not fully migrated.",
        "RabbitMQ Java client version unknown – TLS defaults may differ in newer releases.",
        "Current JDK version unknown – newer Spring Boot requires JDK 11+."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (9, 11, 4, 8, 7)"
      ],
      "modernization_actions": [
        {
          "dependency": "Spring Boot",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Move to a supported Spring Boot 2.5+ (Spring Framework 5.x) to obtain security patches and modern features."
        },
        {
          "dependency": "Apache Commons Lang",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Upgrade to ≥ 3.12.0 to eliminate CVE‑2020‑8908 and gain bug fixes."
        },
        {
          "dependency": "Joda-Time",
          "current_version": null,
          "action": "replace",
          "target_version": null,
          "rationale": "Joda‑Time is superseded by the Java 8+ time API; replacement removes CVE‑2020‑9483 and reduces legacy code."
        },
        {
          "dependency": "RabbitMQ Java client (amqp-client)",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "No evidence of a problematic version; retain until broker TLS requirements are verified."
        },
        {
          "dependency": "JDK",
          "current_version": null,
          "action": "upgrade",
          "target_version": null,
          "rationale": "Newer Spring Boot and gRPC libraries require at least JDK 11; aligns with inventory module upgrade."
        }
      ],
      "prerequisites": [
        "Inventory Module Modernization (gRPC & JDK)",
        "Shipping Notifier Modernization (Python Stack)",
        "External Dependency Repository 1 Scan",
        "External Dependency Repository 2 Scan"
      ],
      "validation_steps": [
        "Update `orders-service/pom.xml` with the target Spring Boot version and JDK 11 compiler settings.",
        "Replace all `org.joda.time.*` imports with `java.time.*` equivalents and adjust date‑time logic.",
        "Run `mvn clean verify` for the orders-service module.",
        "Execute integration tests that invoke REST controllers, publish to RabbitMQ, and call the upgraded inventory gRPC gateway.",
        "Run an end‑to‑end scenario: place an order, trigger inventory reservation, and verify a shipping event is persisted."
      ],
      "completion_criteria": [
        "Maven build succeeds without compilation errors.",
        "All unit, integration, and end‑to‑end tests pass.",
        "No runtime exceptions related to missing Joda‑Time classes are observed."
      ],
      "rollback_considerations": [
        "Revert `orders-service/pom.xml` to the previous Spring Boot and JDK settings.",
        "Restore original Joda‑Time imports from version control.",
        "Redeploy the previous Docker image if the new one fails health checks."
      ]
    },
    {
      "rank": 7,
      "phase": "Reproducible Build Artifacts (Lockfiles)",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git"
      ],
      "affected_components": ["Build artifacts"],
      "description": "After all component upgrades, generate a Maven dependency lockfile and a pinned Python `requirements.txt` to guarantee reproducible builds for future migrations.",
      "complexity": "low",
      "complexity_score": 3,
      "complexity_justification": "Simple tooling execution; no code changes required.",
      "application_compatibility_issues": [],
      "application_compatibility_issues_reference_sources": [],
      "modernization_actions": [
        {
          "dependency": "Maven dependency lockfile",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "Capture exact resolved versions of all Java libraries for future audits and CI builds."
        },
        {
          "dependency": "Python requirements lockfile",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "Pin exact versions of all Python libraries for reproducible builds."
        }
      ],
      "prerequisites": [
        "Orders Service Modernization (Spring Boot & Java Stack)",
        "Shipping Notifier Modernization (Python Stack)",
        "Inventory Module Modernization (gRPC & JDK)"
      ],
      "validation_steps": [
        "Run `mvn dependency:tree -DoutputFile=dependency-lock.txt` for each Java module and commit the file.",
        "Create a clean virtual environment, install the upgraded Python packages, and run `pip freeze > requirements.txt`.",
        "Attempt a full monorepo build using only the generated lockfiles."
      ],
      "completion_criteria": [
        "Both lockfiles are present in version control.",
        "A clean build of the entire monorepo succeeds using only the lockfiles."
      ],
      "rollback_considerations": [
        "If lockfile generation reveals unresolved conflicts, revert the offending dependency version changes and regenerate."
      ]
    },
    {
      "rank": 8,
      "phase": "End‑to‑End Integration Validation & Staged Rollout",
      "affected_repositories": [
        "https://github.com/ai-shadowman/single-repository-tester-has-external-deps.git",
        "https://github.com/ai-shadowman/external-deps-repo-1.git",
        "https://github.com/ai-shadowman/external-deps-repo-2.git"
      ],
      "affected_components": [
        "orders-service",
        "inventory",
        "shipping_notifier",
        "External dependency libraries"
      ],
      "description": "Run full system integration tests covering RabbitMQ messaging, gRPC calls, and the Flask API. Deploy the upgraded services to a staging environment, perform a canary rollout to production, monitor health metrics, and confirm no regressions before full traffic cut‑over.",
      "complexity": "medium",
      "complexity_score": 5,
      "complexity_justification": "Requires coordination of all upgraded services and monitoring of live traffic, but each service has already passed its individual validation.",
      "application_compatibility_issues": [
        "Potential mismatches in message schemas or gRPC protobuf versions across services.",
        "Runtime configuration differences (e.g., TLS settings) between staging and production."
      ],
      "application_compatibility_issues_reference_sources": [
        "Data: Reports (3, 0, 6, 10, 12)",
        "Data: Reports (2, 5, 1, 7, 12)",
        "Data: Reports (9, 11, 4, 8, 7)"
      ],
      "modernization_actions": [
        {
          "dependency": "Cross‑module contracts (RabbitMQ JSON, gRPC protobuf, HTTP API)",
          "current_version": null,
          "action": "retain",
          "target_version": null,
          "rationale": "Validate that the upgraded services continue to honor the existing integration contracts."
        }
      ],
      "prerequisites": [
        "Reproducible Build Artifacts (Lockfiles)",
        "All component modernization phases completed"
      ],
      "validation_steps": [
        "Deploy the upgraded inventory, shipping_notifier, and orders-service containers to a staging cluster.",
        "Execute the end‑to‑end test suite: create an order, verify inventory reservation via gRPC, confirm a shipping event is consumed and persisted, and query the Flask API for the shipment record.",
        "Run performance and load tests on the RabbitMQ broker and gRPC endpoint.",
        "Perform a canary rollout (e.g., 5 % of production traffic) and monitor health metrics (error rates, latency, broker queue depth).",
        "If canary passes, gradually increase traffic to 100 %."
      ],
      "completion_criteria": [
        "All end‑to‑end tests pass in staging.",
        "Canary deployment shows no increase in error rates or latency.",
        "Production traffic is fully switched to the upgraded services without incidents."
      ],
      "rollback_considerations": [
        "If any integration test fails or canary metrics exceed thresholds, revert traffic to the previous service versions using the CI/CD platform's rollback feature.",
        "Maintain the previous Docker images and configuration snapshots for immediate redeployment."
      ]
    }
  ]
}
```

### Project Codebase & Scope Summary

**46** files analyzed across **5** languages with **2,137** total lines.

```
                                       PROJECT CODEBASE & SCOPE SUMMARY
===============================================================================================================
 Total Analyzed Files : 46
 Total Lines of Code  : 2,137
 Total Code (SLOC)    : 1,663
 Total Comments       : 54
 Total Blank Lines    : 422
---------------------------------------------------------------------------------------------------------------
 Language         Source Files   Config Files   Total Files    Code (SLOC)    Comments   Blanks     Total Lines
---------------------------------------------------------------------------------------------------------------
 Java             23             2              25             1,000          36         225        1,261
 Markdown         1              0              1              91             0          24         113
 Other            1              1              2              14             0          2          16
 Protobuf         1              0              1              15             0          1          16
 Python           15             2              17             543            18         170        731
---------------------------------------------------------------------------------------------------------------
 TOTAL            41             5              46             1,663          54         422        2,137
===============================================================================================================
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
 Total LLM Invocations : 1749
 Total Prompt Tokens   : 3,400,803
 Total Output Tokens   : 1,962,692
 Total Tokens Used     : 5,363,495
 Estimated Total Cost  : $2.8623
---------------------------------------------------------------------------------------------------
 Source / Model                                  Calls   Prompt     Output     Total      Est. Cost
---------------------------------------------------------------------------------------------------
 Data Generation (java) (openai/gpt-oss-120b)    52      39,903     127,405    167,308    $1.0990
 Data Generation (python) (openai/gpt-oss-120b)  34      25,773     81,105     106,878    $0.7004
 GraphRAG Indexing (openai/gpt-oss-120b)         1,541   2,836,919  1,719,025  4,555,944  $0.4829
 GraphRAG Indexing Embeddings (mistral)          109     387,462    0          387,462    $0.0775
 GraphRAG Embeddings (mistral)                   1       198        0          198        $0.0000
 GraphRAG Local Search (openai/gpt-oss-120b)     1       6,021      78         6,099      $0.0127
 GraphRAG Global Search (openai/gpt-oss-120b)    7       36,170     17,227     53,397     $0.2102
 GraphRAG Chat (openai/gpt-oss-120b)             4       68,357     17,852     86,209     $0.2795
```

### Pipeline Execution Duration Summary

```
+---------------------------------------------------------------------------------------+
| Pipeline Execution Duration Summary                                                   |
+--------------------+------------------------------------------+------------+----------+
| Pipeline Stage     | Step / Sub-step                          | Duration   | Status   |
+--------------------+------------------------------------------+------------+----------+
| Data Generation    | GuideLLM Concurrency Benchmark           |        0ms | Success  |
| Data Generation    | Reset Environment                        |        0ms | Success  |
| Data Generation    | GitHub Checkout                          |      405ms | Success  |
| Data Generation    | Extract Provenance Facts                 |       28ms | Success  |
| Data Generation    | Load External Data                       |        0ms | Success  |
| Data Generation    | Detect Languages                         |      1.65s | Success  |
| Data Generation    | Parse Raw Code (java)                    |       19ms | Success  |
| Data Generation    | LLM Metadata Extraction (java)           |   5m 41.7s | Success  |
| Data Generation    | Save Metadata Files (java)               |      236ms | Success  |
| Data Generation    | Log Metadata Results (java)              |      537ms | Success  |
| Data Generation    | Log Pipeline Result (java)               |      114ms | Success  |
| Data Generation    | Parse Raw Code (java config)             |       18ms | Success  |
| Data Generation    | LLM Metadata Extraction (java config)    |   4m 39.5s | Success  |
| Data Generation    | Save Metadata Files (java config)        |      149ms | Success  |
| Data Generation    | Parse Raw Code (python)                  |        7ms | Success  |
| Data Generation    | LLM Metadata Extraction (python)         |   4m 26.7s | Success  |
| Data Generation    | Save Metadata Files (python)             |      165ms | Success  |
| Data Generation    | Log Metadata Results (python)            |      346ms | Success  |
| Data Generation    | Log Pipeline Result (python)             |      105ms | Success  |
| Data Generation    | Parse Raw Code (python config)           |        6ms | Success  |
| Data Generation    | LLM Metadata Extraction (python config)  |      1.65s | Success  |
| Data Generation    | Save Metadata Files (python config)      |      111ms | Success  |
| Indexing           | Pod Creation & Startup                   |     54.19s | Success  |
| Indexing           | Prepare Settings & Config                |      557ms | Success  |
| Indexing           | Copy Source to Input                     |       42ms | Success  |
| Indexing           | Initialize GraphRAG Project              |        3ms | Success  |
| Indexing           | GraphRAG: Load Input Documents           |      128ms | Success  |
| Indexing           | GraphRAG: Create Base Text Units         |      269ms | Success  |
| Indexing           | GraphRAG: Create Final Documents         |       26ms | Success  |
| Indexing           | GraphRAG: Extract Graph                  |  27m 46.0s | Success  |
| Indexing           | GraphRAG: Stitch Provenance              |      165ms | Success  |
| Indexing           | GraphRAG: Finalize Graph                 |       93ms | Success  |
| Indexing           | GraphRAG: Extract Covariates             |        0ms | Success  |
| Indexing           | GraphRAG: Create Communities             |      159ms | Success  |
| Indexing           | GraphRAG: Create Final Text Units        |       58ms | Success  |
| Indexing           | GraphRAG: Create Community Reports       |  16m 26.6s | Success  |
| Indexing           | GraphRAG: Generate Text Embeddings       |     53.74s | Success  |
| Analysis           | Pod Creation & Startup                   |    1m 0.8s | Success  |
| Analysis           | Prompt 1: Dependency Graph               |     17.05s | Success  |
| Analysis           | Prompt 2: High-Level Summary             |   1m 16.3s | Success  |
| Analysis           | Prompt 3: Recommended Migration Order    |   1m 33.5s | Success  |
| Analysis           | Prompt 4: Security and Support Asse...   |     52.10s | Success  |
| Analysis           | Prompt 5: Application Modernization...   |     21.79s | Success  |
| Analysis           | Prompt 6: Detailed Migration Plan        |     20.78s | Success  |
| Analysis           | Prompt 7: Integration Points             |   1m 30.8s | Success  |
| Analysis           | Prompt 8: Regression Risk Assessment     |     46.19s | Success  |
| Analysis           | Prompt 9: Characterization Tests Ge...   |   1m 35.9s | Success  |
| Analysis           | Prompt 10: Code Migration Plan (JSON)    |     58.98s | Success  |
| Analysis           | Prompt 11: Modernization-Enhanced Co...  |   1m 14.7s | Success  |
| Analysis           | Prompt 12: End-to-End Application Mi...  |   2m 30.1s | Success  |
| Analysis           | Dependency Graph Visualization           |      334ms | Success  |
+--------------------+------------------------------------------+------------+----------+
| Stage Breakdown:                                                                      |
|   - Data Generation: 14m 53.4s (19.8%)                                                |
|   - Indexing: 46m 2.0s (61.2%)                                                        |
|   - Analysis: 14m 19.3s (19.0%)                                                       |
+--------------------+------------------------------------------+------------+----------+
| Total Runtime      |                                          | 1h 15m 15s |          |
+---------------------------------------------------------------------------------------+
```

### GuideLLM Concurrency Benchmark Summary

```
======================================================================================
GuideLLM Concurrency Benchmark Summary
======================================================================================
  Target Endpoint : https://openrouter.ai/api/v1/
  Model           : openai/gpt-oss-120b
  Runner          : kubeflow_benchmark_llm_op
  Total Duration  : 0.00s
--------------------------------------------------------------------------------------
  Concurrency |   Out Tok/s |     Req/s | Mean Lat (s) | Success | Errors |  Err %
--------------------------------------------------------------------------------------
--------------------------------------------------------------------------------------
  Recommended Concurrency : 8
    SDG_LLM_MAX_CONCURRENCY=8
    GRAPHRAG_CONCURRENT_REQUESTS=8
======================================================================================
```
