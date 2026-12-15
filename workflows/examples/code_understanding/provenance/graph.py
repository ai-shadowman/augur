"""Fold the graph's invented structure back onto the files that were indexed.

The extraction prompt asks the model to name each module by the path in the
document header. AUGUR wrote that header, so the answer is known before the
call. Asking for it back is the transcription problem again, and on celery it
cost roughly three quarters of the module layer: 22 files indexed, 100
module-shaped entities returned, 26 of them naming a file that exists. The rest
were spellings of real files under a different separator convention
(``CELERY.WORKER.STATE`` beside ``CELERY/WORKER/STATE.PY``) or paths assembled
from two directories the model had seen in different chunks
(``celery/worker/app.py``, which is ``celery/app/base.py`` and
``celery/worker/__init__.py`` run together).

So this module stops asking. :mod:`provenance.corpus` reads the headers back,
and these functions reconcile the graph against them: duplicate spellings merge
into the header path, the repository entity takes the slug the header declared,
and ``BELONGS_TO`` is emitted from the join rather than requested in the prompt.

Everything here runs **before** ``finalize_graph``, which is what keeps it
simple. ``finalize_entities`` regenerates ``id`` and ``human_readable_id``,
computes ``degree`` and the layout, and drops duplicate titles;
``finalize_relationships`` dedupes ``(source, target)`` and recomputes
``combined_degree``. None of that has to be maintained here, and the corrected
graph is what community detection and the embeddings are built from.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from . import declarations
from .corpus import Corpus, canonical_key, dotted_key, prefixes_of
from .grounding_report import GroundingReport
from .tables import (
    _union_ids,
    collapse,
    collapse_edges,
    document_for,
    document_text_units,
    rewrite_edges,
    text_unit_documents,
    types_of,
)

logger = logging.getLogger(__name__)

#: Entity types that name the repository itself, compared case-insensitively.
REPOSITORY_TYPES = frozenset({"repository"})

#: Types the model is asked to spell as a path from the document header. These
#: are the ones a corpus file can claim.
MODULE_TYPES = frozenset({"module", "package", ""})

#: Types that get a ``BELONGS_TO`` edge to the repository. Classes and
#: functions are excluded because they are reachable through their parent
#: module, and dependencies because an external library belongs to nobody here.
#: This mirrors the exceptions the prompt used to state in prose.
BELONGS_TO_TYPES = frozenset({"module", "package", "config_file", "service", "variable"})

#: Weight for a generated ``BELONGS_TO``. Matches the value the prompt's own
#: example used, so generated edges are not ranked differently from the model's.
BELONGS_TO_WEIGHT = 10.0


def known_paths(corpus: Corpus, facts=None) -> set[str]:
    """Every module key something proves exists, for judging a fallback guess.

    The corpus on its own is not enough, and the celery run shows why.
    ``..ABSTRACT`` has two candidate resolutions, ``celery.abstract`` and
    ``celery.app.abstract``, and only the second was indexed, so a
    corpus-only answer looks unique and is wrong: every file that writes
    ``from ..abstract import`` lives in ``celery/worker/`` and means the
    first. With the checkout inventory both candidates are real, the name is
    correctly ambiguous, and nothing is renamed.

    ``facts`` is therefore the difference between a guess that can be checked
    and one that cannot. Without it the corpus is all there is, which is
    better than refusing every fallback but is not the same evidence.
    """
    keys = set(corpus.by_key()) | corpus.package_prefixes()
    if facts is not None and facts.source_files:
        on_disk = {canonical_key(p) for p in facts.source_files}
        keys |= on_disk | prefixes_of(on_disk)
    return keys


def resolve_relative_titles(
    corpus: Corpus, frame, rows, report: GroundingReport, text_units=None, facts=None,
    scoped: bool = False,
) -> dict[str, str]:
    """Rewrite leading-dot titles to the absolute name the dots mean.

    The extraction prompt tells the model to keep the dots on a relative
    import, because resolving them needs the path of the document doing the
    importing and the model only ever sees a chunk. Two attempts at having it
    resolve them anyway produced ``celery.app.base.datastructures`` and
    ``src/celery/app/base.py``. So the dots arrive intact and the arithmetic
    happens here, which is the half of that promise nothing implemented.

    Resolution is a spelling correction, not a claim that the file exists.
    Where the producing document is known the answer is exact and is taken as
    it comes; the rest of this module then decides whether the resolved name
    names anything indexed.
    """
    by_document = corpus.by_document_id()
    text_unit_to_document = text_unit_documents(text_units) if len(by_document) else {}
    # A fallback resolution is only credible if it lands on something known to
    # exist, since without the producing document the depth is a guess and a
    # wrong guess invents a path.
    real = known_paths(corpus, facts)

    renames: dict[str, str] = {}
    has_units = "text_unit_ids" in frame
    for i in rows:
        title = str(frame.at[i, "title"])
        slug, separator, relative = title.partition("::") if scoped else ("", "", title)
        if not separator:
            slug, relative = "", title
        if not declarations.is_relative(relative):
            continue

        resolved = None
        document = (
            document_for(frame.at[i, "text_unit_ids"], text_unit_to_document)
            if has_units else None
        )
        owner = by_document.get(document) if document else None
        if owner:
            resolved = declarations.resolve_relative(relative, owner.path)
            slug = owner.git_slug
        if resolved is None:
            candidates = [f.path for f in corpus.files if not slug or f.git_slug.lower() == slug.lower()]
            resolved = declarations.resolve_unique(relative, candidates, real)

        if scoped and resolved is not None and not slug:
            key = canonical_key(resolved)
            owners = {f.git_slug for f in corpus.files if f.key == key or f.key.startswith(key + ".")}
            if len(owners) == 1:
                slug = next(iter(owners))
            else:
                resolved = None

        if resolved is None:
            report.relative_unresolved.append(title)
            continue
        spelling = (f"{slug}::{resolved}" if scoped else resolved).upper()
        if spelling != title:
            frame.at[i, "title"] = spelling
            renames[title] = spelling
        report.relative_resolved.append((title, spelling))
    return renames


def ground_modules(
    corpus: Corpus,
    entities,
    relationships,
    report: GroundingReport,
    text_units=None,
    facts=None,
    per_repository: bool = False,
):
    """Reconcile module-shaped entities against the files actually indexed."""
    import pandas as pd

    scoped = per_repository or corpus.multi_repo
    by_key = corpus.by_key(scoped=scoped)
    if not by_key:
        return entities, relationships
    expected = {key: (f"{f.git_slug}::{f.title}".upper() if scoped else f.title)
                for key, f in by_key.items()}
    packages = corpus.package_prefixes(scoped=scoped)

    frame = entities.reset_index(drop=True)
    types = types_of(frame)
    module_like = types.isin(MODULE_TYPES)

    # Before anything is matched, so a resolved name meets the corpus on the
    # same terms as a name the model spelled absolutely in the first place.
    renames: dict[str, str] = resolve_relative_titles(
        corpus, frame, list(frame.index[module_like]), report, text_units, facts,
        scoped=scoped,
    )
    keys = frame["title"].astype(str).map(canonical_key)

    drop: list[int] = []

    for key, title in expected.items():
        rows = list(frame.index[module_like & (keys == key)])
        if not rows:
            continue
        # Prefer a row already carrying the header spelling, so the surviving
        # row is the one the model got right where there was one.
        rows.sort(key=lambda i: str(frame.at[i, "title"]) != title)
        originals = [str(frame.at[i, "title"]) for i in rows]
        keep = collapse(frame, rows, title, "MODULE")
        for old in originals:
            if old != title:
                renames[old] = title
        drop.extend(i for i in rows if i != keep)
        absorbed = sorted(t for t in originals[1:])
        if absorbed:
            report.merged.append((title, absorbed))

    # A name that is a prefix of an indexed path is a real package directory:
    # celery/app/base.py being in the corpus proves celery/app exists. Those
    # are genuine, so they keep their place and are only retyped and given one
    # spelling. Dotted is canonical here, since a package is imported rather
    # than opened.
    for key in sorted(packages - set(by_key)):
        rows = list(frame.index[module_like & (keys == key) & ~frame.index.isin(drop)])
        if not rows:
            continue
        originals = [str(frame.at[i, "title"]) for i in rows]
        canonical = key.upper()
        rows.sort(key=lambda i: str(frame.at[i, "title"]) != canonical)
        keep = collapse(frame, rows, canonical, "PACKAGE")
        for old in originals:
            if old != canonical:
                renames[old] = canonical
        drop.extend(i for i in rows if i != keep)
        absorbed = sorted(t for t in originals if t != canonical)
        if absorbed:
            report.merged.append((canonical, absorbed))

    # Module-shaped names the corpus cannot confirm. Left in place on purpose:
    # they carry relationships, and the corpus is a subset of the repository,
    # so "not indexed" is not the same as "does not exist". ``verify`` splits
    # these against the checkout into leakage and invention.
    confirmed = set(by_key) | packages
    report.ungrounded_modules = sorted(
        str(frame.at[i, "title"])
        for i in frame.index[module_like]
        if keys[i] not in confirmed and i not in set(drop)
    )

    if drop:
        frame = frame.drop(index=drop).reset_index(drop=True)

    # A file with no entity at all is a recall failure, and the one thing a
    # join can repair outright: the path is known and the type is not in doubt.
    present = set(frame["title"].astype(str))
    missing = [(title, by_key[key]) for key, title in expected.items() if title not in present]
    if missing:
        doc_units = document_text_units(text_units)
        fallback_units = (
            _union_ids(frame["text_unit_ids"]) if "text_unit_ids" in frame else []
        )
        if not fallback_units and text_units is not None and "id" in text_units:
            fallback_units = _union_ids([text_units["id"].astype(str)])
        new_rows = pd.DataFrame([
            {
                "title": title,
                "type": "MODULE",
                "description": f"Defined in the repository at {f.git_repo}. "
                               f"Source file {f.path}.",
                "text_unit_ids": list(
                    doc_units.get(f.document_id or "") or fallback_units
                ),
                "frequency": 1,
            }
            for title, f in missing
        ])
        frame = pd.concat([frame, new_rows], ignore_index=True)
        report.created.extend(title for title, _ in missing)

    relationships = rewrite_edges(relationships, renames, report)
    return frame, relationships


def ground_repository(corpus: Corpus, entities, relationships, report: GroundingReport,
                      per_repository: bool = False):
    """Make the repository entity the one the headers declared, and only one.

    The model is asked to emit exactly one repository entity named with the
    slug. On celery it emitted three: the correct ``CELERY-V2-5-5`` plus
    ``UNKNOWN`` and ``UNKNOWN_REPO`` from chunks where it lost the header.
    The slug is in the header, so the right count and the right name are both
    known without asking.

    With ``per_repository`` (single-repo-with-context indexing only), an index
    whose headers name several slugs gets one repository entity per slug, and
    each entity belongs to the repository that owns it. Without it, every other
    run keeps the single-repository grounding above.
    """
    import pandas as pd

    slug = corpus.git_slug
    if not slug:
        logger.warning("no slug in any document header; repository entity left alone")
        return entities, relationships

    slugs = sorted(corpus.slugs())
    repositories = (
        {s: Corpus(files=[f for f in corpus.files if f.git_slug == s]) for s in slugs}
        if per_repository and len(slugs) > 1 else {slug: corpus}
    )
    frame = entities.reset_index(drop=True)
    types = types_of(frame)
    claimed: dict[str, list] = {s: [] for s in repositories}
    for i in frame.index[types.isin(REPOSITORY_TYPES)]:
        claimed[_repository_slug(frame.at[i, "title"], frame.at[i, "description"],
                                 repositories, slug)].append(i)

    repo_units = (
        _union_ids(frame["text_unit_ids"]) if "text_unit_ids" in frame else []
    )
    if not repo_units and relationships is not None and "text_unit_ids" in relationships:
        repo_units = _union_ids(relationships["text_unit_ids"])

    renames: dict[str, str] = {}
    drop: list = []
    created: list[dict] = []
    for s, owned in repositories.items():
        title = s.upper()
        sentences = [f"Repository hosted at {owned.git_repo}."]
        if owned.runtime:
            sentences.append(f"Runtime stack: {owned.runtime}.")
        rows = claimed[s]
        if rows:
            rows.sort(key=lambda i: str(frame.at[i, "title"]) != title)
            renames.update({
                str(frame.at[i, "title"]): title
                for i in rows
                if str(frame.at[i, "title"]) != title
            })
            keep = collapse(frame, rows, title, "REPOSITORY")
            if "text_unit_ids" in frame and not _union_ids([frame.at[keep, "text_unit_ids"]]) and repo_units:
                frame.at[keep, "text_unit_ids"] = list(repo_units)
            body = str(frame.at[keep, "description"] or "")
            for sentence in sentences:
                body = body.replace(sentence, "").strip()
            frame.at[keep, "description"] = " ".join([*sentences, body]).strip()
            drop.extend(i for i in rows if i != keep)
        else:
            created.append({
                "title": title,
                "type": "REPOSITORY",
                "description": " ".join(sentences),
                "text_unit_ids": list(repo_units),
                "frequency": 1,
            })
            report.created.append(title)

    report.repository_absorbed = sorted(renames)
    frame = frame.drop(index=drop).reset_index(drop=True)
    if created:
        frame = pd.concat([frame, pd.DataFrame(created)], ignore_index=True)
    owner = _entity_repository(corpus, repositories)
    if len(repositories) > 1 and relationships is not None and len(relationships):
        # Remove false ownership before alias rewriting can merge it into a dependency.
        known = {s.upper() for s in repositories}
        drop = []
        for i, edge in relationships.iterrows():
            if "BELONGS_TO" not in str(edge.get("description", "")).upper():
                continue
            source = renames.get(str(edge["source"]), str(edge["source"]))
            target = renames.get(str(edge["target"]), str(edge["target"]))
            repository = source if source in known else target if target in known else None
            other = target if source == repository else source
            if repository and (known_owner := owner(other)) and known_owner != repository:
                drop.append(i)
        relationships = relationships.drop(index=drop).reset_index(drop=True)
    relationships = rewrite_edges(relationships, renames, report)

    report.repository = slug.upper()
    if len(repositories) == 1:
        return frame, _belongs_to(frame, relationships, slug.upper(), report, corpus.multi_repo)
    for s in repositories:
        relationships = _belongs_to(frame, relationships, s.upper(), report, owner=owner)
    return frame, relationships


def _repository_slug(title, description, repositories: dict, default: str) -> str:
    """The slug a repository entity names, by title and then by URL; ``default`` for the rest."""
    name, text = str(title).lower(), str(description or "").lower()
    urls = sorted(
        ((s, (owned.git_repo or "").lower().rstrip("/").removesuffix(".git"))
         for s, owned in repositories.items()),
        key=lambda item: len(item[1]), reverse=True,
    )
    return (
        next((s for s in repositories if s.lower() == name), None)
        or next((s for s, url in urls if url and re.search(
            rf"{re.escape(url)}(?:\.git)?(?=$|[^\w.-]|\.(?:\s|$))", text)), None)
        or default
    )


def _entity_repository(corpus: Corpus, repositories: dict):
    """Title -> owning repository title: the ``<slug>::`` prefix, else the one repository with that file."""
    known = {s.upper() for s in repositories}
    homes: dict[str, set[str]] = {}
    for f in corpus.files:
        homes.setdefault(f.title, set()).add(f.git_slug.upper())

    def owner(title: str) -> str | None:
        prefix = title.split("::", 1)[0].upper()
        if "::" in title and prefix in known:
            return prefix
        found = homes.get(title, set())
        return next(iter(found)) if len(found) == 1 else None

    return owner


def _corrected_owner(key: str, corpus_symbols, corpus_index, checkout) -> str | None:
    """The one indexed module that declares what ``key`` names, or ``None``.

    Four reasons to decline, and each is a case where a rename would make the
    graph worse rather than better:

    * the name has no owner in it at all, so there is nothing to correct;
    * the module the name already points at declares it, so it is right;
    * the checkout says the stated owner declares it, so the module is simply
      one this run did not index. Renaming it onto a namesake elsewhere in the
      corpus would turn recalled-but-true into filed-under-the-wrong-module;
    * more than one indexed module declares the name, so the right answer is
      not determined and the caller records it instead.

    The third check is the ``..ABSTRACT`` lesson applied one layer down: the
    corpus is a subset, so a unique match inside it is only unique evidence
    once the full checkout has failed to contradict it.
    """
    if "." not in key or declarations.declared_in(key, corpus_symbols):
        return None
    if declarations.declared_in(key, checkout):
        return None
    found = declarations.attribution_of(key, corpus_index)
    if found is None:
        return None
    symbol, owners = found
    if len(owners) != 1:
        return ""
    return f"{next(iter(owners))}.{symbol}".upper()


def ground_symbols(entities, relationships, report: GroundingReport, documents, facts=None):
    """Re-file class and function entities onto the module that declares them.

    The same defect as the module layer, one level down: the symbol is real
    and the owner is wrong. On the restored celery run 102 of 421 symbol
    entities were attributed to a module that does not declare them, and for
    most of those the indexed corpus names exactly one module that does. That
    is a join, not a judgement, so it happens here rather than being reported
    and left.

    What it will not do is invent an owner. A symbol declared nowhere in the
    corpus is left exactly as the model wrote it, because ``verify`` still has
    to tell leakage from invention and a rename would destroy the evidence it
    reads.
    """
    corpus_symbols = declarations.scan_corpus(documents)
    if not corpus_symbols:
        return entities, relationships

    corpus_index = declarations.owners_of(corpus_symbols)
    checkout = (facts.declared_symbols if facts else None) or {}

    frame = entities.reset_index(drop=True)
    types = types_of(frame)
    symbol_like = types.isin(declarations.SYMBOL_TYPES)
    titles = frame["title"].astype(str)

    targets: dict[str, list[int]] = {}
    for i in frame.index[symbol_like]:
        corrected = _corrected_owner(
            dotted_key(titles[i]), corpus_symbols, corpus_index, checkout,
        )
        if corrected == "":
            report.symbols_ambiguous.append(titles[i])
        elif corrected and corrected != titles[i]:
            targets.setdefault(corrected, []).append(i)

    if not targets:
        return frame, relationships

    renames: dict[str, str] = {}
    drop: list[int] = []
    for corrected, moved in sorted(targets.items()):
        # A correction can land on a title the model also emitted correctly,
        # so the already-right row joins the group and wins the tie-break.
        group = [j for j in frame.index[symbol_like] if titles[j] == corrected] + moved
        group.sort(key=lambda j: titles[j] != corrected)
        keep = collapse(frame, group, corrected, None)
        drop.extend(j for j in group if j != keep)
        for j in moved:
            renames[titles[j]] = corrected
            report.symbols_refiled.append((titles[j], corrected))

    frame = frame.drop(index=drop).reset_index(drop=True)
    return frame, rewrite_edges(relationships, renames, report)


def _belongs_to(
    entities, relationships, repository: str, report: GroundingReport, multi_repo: bool = True,
    owner=None,
):
    """Emit the ``BELONGS_TO`` edges the prompt used to ask for.

    This is a join, not a judgement: the membership of an entity in the only
    repository being indexed is not something a model needs to decide. With
    ``owner`` (title -> repository title or ``None``), only the entities that
    ``owner`` assigns to ``repository`` are linked to it.
    """
    import pandas as pd

    types = types_of(entities)
    wanted = {
        str(t) for t, k in zip(entities["title"].astype(str), types, strict=False)
        if k in BELONGS_TO_TYPES and str(t) != repository
        and (owner(str(t)) == repository if owner else (
            # In a single-repo index "<slug>::<name>" is another repository's module.
            # Slugs always contain "-"; language namespaces (MYAPP::UTILS) never do.
            multi_repo or not (
                "::" in str(t)
                and "-" in (prefix := str(t).split("::", 1)[0])
                and prefix.lower() != repository.lower()
            )
        ))
    }
    if not wanted:
        return relationships

    # Either direction counts as already linked. The model emits the edge both
    # ways round and a duplicate pair would only be dropped later anyway.
    existing: set[str] = set()
    if relationships is not None and len(relationships):
        for source, target in zip(
            relationships["source"].astype(str),
            relationships["target"].astype(str),
            strict=False,
        ):
            if target == repository:
                existing.add(source)
            elif source == repository:
                existing.add(target)

    new = sorted(wanted - existing)
    if not new:
        return relationships

    entity_units: dict[str, list] = {}
    if "text_unit_ids" in entities:
        for t, units in zip(
            entities["title"].astype(str), entities["text_unit_ids"], strict=False
        ):
            merged = _union_ids([units])
            if merged:
                entity_units[t] = merged
    fallback_units = (
        _union_ids(entities["text_unit_ids"]) if "text_unit_ids" in entities else []
    )
    if not fallback_units and relationships is not None and "text_unit_ids" in relationships:
        fallback_units = _union_ids(relationships["text_unit_ids"])

    rows = pd.DataFrame([
        {
            "source": title,
            "target": repository,
            "description": f"{title} BELONGS_TO the {repository} repository",
            "weight": BELONGS_TO_WEIGHT,
            "text_unit_ids": list(entity_units.get(title) or fallback_units),
        }
        for title in new
    ])
    report.belongs_to_added += len(new)
    if relationships is None or not len(relationships):
        return rows
    return pd.concat([relationships, rows], ignore_index=True)


def ground(
    corpus: Corpus,
    entities,
    relationships,
    text_units=None,
    facts=None,
    documents=None,
    per_repository: bool = False,
) -> tuple[Any, Any, GroundingReport]:
    """Run every reconciliation and return the corrected tables.

    ``text_units`` and ``facts`` are both optional and both feed the
    relative-import resolution. ``text_units`` ties an entity to the document
    that produced it, which settles the dots exactly; ``facts`` supplies the
    checkout inventory the fallback guess is judged against. A caller with
    neither still gets corpus-only resolution, which is weaker evidence and is
    counted the same way in the report.

    ``documents`` carries the indexed text, which is what the symbol layer is
    checked against. Without it the module layer is still reconciled and the
    symbol layer is skipped, since the declarations have to be read from
    somewhere and no other table holds them.

    ``per_repository`` scopes module identities and repository ownership.
    """
    report = GroundingReport(
        entities_before=len(entities),
        relationships_before=0 if relationships is None else len(relationships),
    )
    if not len(corpus):
        logger.warning("no parseable document headers; graph left as extracted")
        return entities, relationships, report

    entities, relationships = ground_modules(
        corpus, entities, relationships, report, text_units, facts,
        per_repository=per_repository,
    )
    if documents is not None:
        entities, relationships = ground_symbols(
            entities, relationships, report, documents, facts,
        )
    entities, relationships = ground_repository(
        corpus, entities, relationships, report, per_repository=per_repository,
    )

    entities = entities.reset_index(drop=True)
    if relationships is not None and len(relationships):
        relationships = collapse_edges(relationships)

    all_units = (
        _union_ids(entities["text_unit_ids"]) if "text_unit_ids" in entities else []
    )
    if not all_units and relationships is not None and "text_unit_ids" in relationships:
        all_units = _union_ids(relationships["text_unit_ids"])
    if not all_units and text_units is not None and "id" in text_units:
        all_units = _union_ids([text_units["id"].astype(str)])
    if all_units:
        if "text_unit_ids" in entities:
            entities["text_unit_ids"] = [
                _union_ids([u]) or list(all_units) for u in entities["text_unit_ids"]
            ]
        if relationships is not None and len(relationships) and "text_unit_ids" in relationships:
            relationships["text_unit_ids"] = [
                _union_ids([u]) or list(all_units) for u in relationships["text_unit_ids"]
            ]

    report.entities_after = len(entities)
    report.relationships_after = 0 if relationships is None else len(relationships)
    return entities, relationships, report


