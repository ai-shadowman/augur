"""Folding the graph back onto the files that were actually indexed.

Every case here is taken from the celery 2.5.5 run: 22 files indexed, 100
module-shaped entities returned, 26 of them naming a file that exists. The
rest were duplicate spellings of real files or paths assembled from two
directories the model had seen in different chunks. None of that needs a
model to resolve, because AUGUR wrote the paths into the headers itself.
"""

import unittest
from dataclasses import replace

from provenance import graph
from provenance.corpus import Corpus, CorpusFile
from provenance.grounding_report import GroundingReport, render
from provenance.models import RepoFacts

REPO = "https://github.com/celery/celery.git"
SLUG = "celery-v2-5-5"


def corpus(paths, runtime=None, slug=SLUG, multi_repo=False):
    return Corpus(files=[
        CorpusFile(path=p, git_repo=REPO, git_slug=slug, multi_repo=multi_repo, runtime=runtime)
        for p in paths
    ])


def entity_frame(rows):
    """``(title, type, description)`` triples, as GraphRAG stores them."""
    import pandas as pd

    return pd.DataFrame(rows, columns=["title", "type", "description"])


def edge_frame(rows=()):
    import pandas as pd

    return pd.DataFrame(list(rows), columns=["source", "target", "description", "weight"])


class TestGroundModules(unittest.TestCase):
    """The duplicate-spelling problem, which is three quarters of the defect."""

    def setUp(self):
        self.corpus = corpus(["celery/worker/state.py", "celery/app/base.py"])

    def ground(self, rows, edges=()):
        report = GroundingReport()
        entities, relationships = graph.ground_modules(
            self.corpus, entity_frame(rows), edge_frame(edges), report
        )
        return entities, relationships, report

    def test_three_spellings_of_one_file_become_one_entity(self):
        entities, _, report = self.ground([
            ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state tracking."),
            ("CELERY.WORKER.STATE", "MODULE", "State."),
            ("CELERY/WORKER/STATE", "MODULE", "The longest description of the three."),
            ("CELERY/APP/BASE.PY", "MODULE", "Application base."),
        ])
        titles = sorted(entities["title"])
        self.assertEqual(titles, ["CELERY/APP/BASE.PY", "CELERY/WORKER/STATE.PY"])
        self.assertEqual(report.merged,
                         [("CELERY/WORKER/STATE.PY", ["CELERY.WORKER.STATE", "CELERY/WORKER/STATE"])])

    def test_the_surviving_row_takes_the_header_spelling(self):
        entities, _, _ = self.ground([
            ("CELERY.WORKER.STATE", "MODULE", "State."),
            ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state tracking."),
        ])
        self.assertIn("CELERY/WORKER/STATE.PY", set(entities["title"]))

    def test_the_longest_description_survives_the_merge(self):
        # The rule is a judgement either way, so it is at least stated: the
        # duplicate spellings are usually a full description beside a stub.
        entities, _, _ = self.ground([
            ("CELERY/WORKER/STATE.PY", "MODULE", "State."),
            ("CELERY.WORKER.STATE", "MODULE", "Tracks which tasks the worker is running."),
        ])
        description = entities.set_index("title").at["CELERY/WORKER/STATE.PY", "description"]
        self.assertEqual(description, "Tracks which tasks the worker is running.")

    def test_edges_follow_the_titles_that_survived(self):
        _, relationships, report = self.ground(
            [("CELERY.WORKER.STATE", "MODULE", "State."),
             ("CELERY/APP/BASE.PY", "MODULE", "Base.")],
            [("CELERY/APP/BASE.PY", "CELERY.WORKER.STATE", "imports", 8.0)],
        )
        self.assertEqual(list(relationships["target"]), ["CELERY/WORKER/STATE.PY"])
        self.assertEqual(report.edges_rewritten, 1)

    def test_a_merge_that_creates_a_self_loop_drops_it(self):
        # Two spellings of one file with an edge between them is the model
        # relating a file to itself without noticing.
        _, relationships, report = self.ground(
            [("CELERY.WORKER.STATE", "MODULE", "State."),
             ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state.")],
            [("CELERY.WORKER.STATE", "CELERY/WORKER/STATE.PY", "uses", 5.0)],
        )
        self.assertEqual(len(relationships), 0)
        self.assertEqual(report.self_loops_removed, 1)

    def test_a_merge_that_creates_duplicate_edges_collapses_them_and_resets_index(self):
        _, relationships, _ = self.ground(
            [("CELERY.WORKER.STATE", "MODULE", "State."),
             ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state."),
             ("CELERY/APP/BASE.PY", "MODULE", "Base.")],
            [("CELERY/APP/BASE.PY", "CELERY.WORKER.STATE", "imports", 3.0),
             ("CELERY/APP/BASE.PY", "CELERY/WORKER/STATE.PY", "imports worker state module", 5.0)],
        )
        self.assertEqual(len(relationships), 1)
        self.assertEqual(list(relationships.index), [0])
        self.assertEqual(relationships.at[0, "source"], "CELERY/APP/BASE.PY")
        self.assertEqual(relationships.at[0, "target"], "CELERY/WORKER/STATE.PY")
        self.assertEqual(relationships.at[0, "description"], "imports worker state module")
        self.assertEqual(relationships.at[0, "weight"], 8.0)

    def test_an_indexed_file_with_no_entity_is_created(self):
        # A recall failure is the one thing a join can repair outright: the
        # path is known and the type is not in doubt.
        entities, _, report = self.ground([
            ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state."),
        ])
        self.assertEqual(report.created, ["CELERY/APP/BASE.PY"])
        created = entities.set_index("title").loc["CELERY/APP/BASE.PY"]
        self.assertEqual(created["type"], "MODULE")
        self.assertIn("celery/app/base.py", created["description"])

    def test_a_directory_an_indexed_path_proves_is_kept_as_a_package(self):
        entities, _, _ = self.ground([
            ("CELERY/WORKER", "MODULE", "The worker subpackage."),
            ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
        ])
        row = entities.set_index("title").loc["CELERY.WORKER"]
        self.assertEqual(row["type"], "PACKAGE")

    def test_a_module_naming_no_indexed_file_is_reported_not_deleted(self):
        # The corpus is a subset of the repository, so "not indexed" is not
        # "does not exist". These carry relationships; verify splits them
        # against the checkout into leakage and invention.
        entities, _, report = self.ground([
            ("CELERY/WORKER/APP.PY", "MODULE", "A path assembled from two chunks."),
            ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
        ])
        self.assertEqual(report.ungrounded_modules, ["CELERY/WORKER/APP.PY"])
        self.assertIn("CELERY/WORKER/APP.PY", set(entities["title"]))

    def test_entities_that_are_not_module_shaped_are_left_alone(self):
        entities, _, _ = self.ground([
            ("KOMBU", "DEPENDENCY", "A messaging library."),
            ("CELERY/WORKER/STATE.PY", "MODULE", "Worker state."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
        ])
        self.assertEqual(entities.set_index("title").at["KOMBU", "type"], "DEPENDENCY")

    def test_an_empty_corpus_leaves_the_tables_untouched(self):
        report = GroundingReport()
        rows = [("CELERY.WORKER.STATE", "MODULE", "State.")]
        entities, _ = graph.ground_modules(Corpus(), entity_frame(rows), edge_frame(), report)
        self.assertEqual(list(entities["title"]), ["CELERY.WORKER.STATE"])
        self.assertEqual(report.merged, [])


class TestScopedModules(unittest.TestCase):
    def test_relative_imports_without_units_require_an_unambiguous_repository(self):
        indexed = Corpus(files=[
            CorpusFile(path=path, git_repo=f"https://example.com/{slug}",
                       git_slug=slug, multi_repo=True)
            for slug in ("org-a-main", "org-b-main")
            for path in ("celery/worker/heartbeat.py", "celery/worker/state.py")
        ])
        for title, expected in ((".STATE", ".STATE"),
                                ("ORG-A-MAIN::.STATE", "ORG-A-MAIN::CELERY/WORKER/STATE.PY")):
            with self.subTest(title=title):
                _, edges = graph.ground_modules(
                    indexed, entity_frame([(title, "MODULE", "State.")]),
                    edge_frame([("CALLER", title, "IMPORTS", 1.0)]), GroundingReport(),
                )
                self.assertEqual(list(edges["target"]), [expected])

    def test_relative_imports_keep_the_producing_repository_and_rewrite_edges(self):
        import pandas as pd

        for relative in (".STATE", "ORG-A-MAIN::.STATE"):
            with self.subTest(relative=relative):
                indexed = Corpus(files=[
                    CorpusFile(path=path, git_repo=f"https://example.com/{slug}",
                               git_slug=slug, multi_repo=True, document_id=f"{slug}-{i}")
                    for slug in ("org-a-main", "org-b-main")
                    for i, path in enumerate(("celery/worker/heartbeat.py", "celery/worker/state.py"))
                ])
                frame = entity_frame([(relative, "MODULE", "Worker state.")])
                frame["text_unit_ids"] = [["u0"]]
                units = pd.DataFrame([{"id": "u0", "document_ids": ["org-a-main-0"]}])
                report = GroundingReport()
                entities, edges = graph.ground_modules(
                    indexed, frame, edge_frame([("CALLER", relative, "IMPORTS", 1.0)]),
                    report, units, per_repository=True,
                )
                self.assertEqual(list(edges["target"]), ["ORG-A-MAIN::CELERY/WORKER/STATE.PY"])
                self.assertEqual(list(entities[entities["description"] == "Worker state."]["title"]),
                                 ["ORG-A-MAIN::CELERY/WORKER/STATE.PY"])
                self.assertEqual(report.ungrounded_modules, [])

    def test_scoped_spellings_merge_without_colliding_on_shared_paths(self):
        for per_repository, multi_repo in [(True, False), (False, True)]:
            with self.subTest(per_repository=per_repository, multi_repo=multi_repo):
                indexed = Corpus(files=[
                    CorpusFile(path="src/app.py", git_repo=f"https://example.com/{slug}",
                               git_slug=slug, multi_repo=multi_repo)
                    for slug in ["org-a-main", "org-b-main"]
                ])
                rows = [
                    ("ORG-A-MAIN::SRC.APP", "MODULE", "First app."),
                    ("ORG-A-MAIN::SRC/APP.PY", "MODULE", "First app with detail."),
                    ("ORG-B-MAIN::SRC.APP", "MODULE", "Second app."),
                    ("ORG-A-MAIN::SRC", "MODULE", "First package."),
                    ("ORG-B-MAIN::SRC", "MODULE", "Second package."),
                ]
                entities, edges, report = graph.ground(
                    indexed, entity_frame(rows),
                    edge_frame([("ORG-A-MAIN::SRC.APP", "ORG-B-MAIN::SRC.APP", "imports", 2.0)]),
                    per_repository=per_repository,
                )
                modules = entities[entities["type"] == "MODULE"].set_index("title")
                self.assertEqual(dict(modules["description"]), {
                    "ORG-A-MAIN::SRC/APP.PY": "First app with detail.",
                    "ORG-B-MAIN::SRC/APP.PY": "Second app.",
                })
                self.assertEqual(set(entities[entities["type"] == "PACKAGE"]["title"]),
                                 {"ORG-A-MAIN::SRC", "ORG-B-MAIN::SRC"})
                dependency = edges[edges["description"] == "imports"]
                self.assertEqual(list(zip(dependency["source"], dependency["target"])),
                                 [("ORG-A-MAIN::SRC/APP.PY", "ORG-B-MAIN::SRC/APP.PY")])
                self.assertEqual(report.ungrounded_modules, [])
                self.assertNotIn("SRC/APP.PY", report.created)
                again, _, second = graph.ground(indexed, entities, edges,
                                                per_repository=per_repository)
                self.assertEqual(list(again["title"]), list(entities["title"]))
                self.assertEqual(second.created, [])

    def test_missing_shared_paths_are_created_once_per_slug(self):
        for per_repository, multi_repo in [(True, False), (False, True)]:
            with self.subTest(per_repository=per_repository, multi_repo=multi_repo):
                indexed = Corpus(files=[
                    CorpusFile(path="pom.xml", git_repo=f"https://example.com/{slug}",
                               git_slug=slug, multi_repo=multi_repo)
                    for slug in ["org-a-main", "org-b-main"]
                ])
                entities, _, report = graph.ground(
                    indexed, entity_frame([]), edge_frame(), per_repository=per_repository,
                )
                self.assertEqual(list(entities[entities["type"] == "MODULE"]["title"]),
                                 ["ORG-A-MAIN::POM.XML", "ORG-B-MAIN::POM.XML"])
                self.assertEqual(report.created[:2],
                                 ["ORG-A-MAIN::POM.XML", "ORG-B-MAIN::POM.XML"])


class TestRelativeImports(unittest.TestCase):
    """The dots the prompt asks the model to keep, resolved after extraction.

    ``extract_graph.txt`` tells the model to leave a relative import's leading
    dots alone because resolving them needs the importing file's own path, and
    promises the calculation happens afterwards. These are that calculation.
    On the restored celery run, 19 of the 40 module entities counted as
    inventions were spellings of this kind.
    """

    PATHS = [
        "celery/worker/heartbeat.py",
        "celery/worker/state.py",
        "celery/app/base.py",
        "celery/app/task/base.py",
    ]

    def ground(self, rows, text_units=None, paths=None, facts=None):
        report = GroundingReport()
        entities, _ = graph.ground_modules(
            corpus(paths or self.PATHS), entity_frame(rows), edge_frame(), report,
            text_units, facts,
        )
        return entities, report

    def unit_frame(self, rows):
        import pandas as pd

        return pd.DataFrame(rows, columns=["id", "document_ids"])

    def test_a_unique_resolution_lands_on_the_indexed_file(self):
        # ``.STATE`` resolves to celery.worker.state from the only document
        # that can produce it, and the existing merge then gives it the header
        # spelling.
        entities, report = self.ground([(".STATE", "MODULE", "Worker state.")])
        self.assertIn("CELERY/WORKER/STATE.PY", set(entities["title"]))
        self.assertEqual(report.relative_resolved, [(".STATE", "CELERY.WORKER.STATE")])
        self.assertEqual(report.relative_unresolved, [])

    def test_an_ambiguous_name_is_left_alone_without_its_document(self):
        # ``..ABSTRACT`` means celery.abstract from celery/app/base.py and
        # celery.app.abstract from celery/app/task/base.py. Both are plausible
        # and only the producing document decides, so nothing is guessed.
        paths = [*self.PATHS, "celery/abstract.py", "celery/app/abstract.py"]
        entities, report = self.ground([("..ABSTRACT", "MODULE", "Abstract.")], paths=paths)
        self.assertIn("..ABSTRACT", set(entities["title"]))
        self.assertEqual(report.relative_unresolved, ["..ABSTRACT"])

    def test_the_producing_document_settles_the_ambiguity(self):
        paths = [*self.PATHS, "celery/abstract.py", "celery/app/abstract.py"]
        rows = [("..ABSTRACT", "MODULE", "Abstract.")]
        frame = entity_frame(rows)
        frame["text_unit_ids"] = [["u1"]]
        # Give the corpus the document ids GraphRAG would have written.
        indexed = Corpus(files=[
            replace(f, document_id=f"d{i}") for i, f in enumerate(corpus(paths).files)
        ])
        producing = next(f for f in indexed.files if f.path == "celery/app/task/base.py")
        units = self.unit_frame([("u1", [producing.document_id])])

        report = GroundingReport()
        entities, _ = graph.ground_modules(indexed, frame, edge_frame(), report, units)
        self.assertEqual(
            report.relative_resolved, [("..ABSTRACT", "CELERY.APP.ABSTRACT")],
        )
        self.assertIn("CELERY/APP/ABSTRACT.PY", set(entities["title"]))

    def test_a_symbol_shaped_name_is_not_forced_onto_a_path(self):
        # ``..UTILS.CACHED_PROPERTY`` resolves to celery.utils.cached_property,
        # which no indexed path backs, so it stays as the model wrote it.
        entities, report = self.ground(
            [("..UTILS.CACHED_PROPERTY", "MODULE", "A descriptor.")]
        )
        self.assertIn("..UTILS.CACHED_PROPERTY", set(entities["title"]))
        self.assertEqual(report.relative_unresolved, ["..UTILS.CACHED_PROPERTY"])

    def test_edges_follow_the_resolved_title(self):
        report = GroundingReport()
        edges = [(".STATE", "CELERY/APP/BASE.PY", "imports", 1.0)]
        _entities, relationships = graph.ground_modules(
            corpus(self.PATHS),
            entity_frame([(".STATE", "MODULE", "Worker state.")]),
            edge_frame(edges), report,
        )
        self.assertEqual(list(relationships["source"]), ["CELERY/WORKER/STATE.PY"])

    def test_the_checkout_can_contradict_a_corpus_only_answer(self):
        # The run that found this: ``..ABSTRACT`` has two candidates and only
        # ``celery/app/abstract.py`` was indexed, so corpus-only evidence made
        # the wrong one look unique. Every celery file that writes
        # ``from ..abstract import`` sits in celery/worker/ and means
        # ``celery.abstract``. The checkout knows that file is there.
        rows = [("..ABSTRACT", "MODULE", "Abstract.")]
        paths = [*self.PATHS, "celery/app/abstract.py"]

        _entities, corpus_only = self.ground(rows, paths=paths)
        self.assertEqual(
            corpus_only.relative_resolved, [("..ABSTRACT", "CELERY.APP.ABSTRACT")],
        )

        facts = RepoFacts(root="/tmp/celery", source_files=[
            *paths, "celery/abstract.py", "celery/worker/autoscale.py",
        ])
        entities, with_checkout = self.ground(rows, paths=paths, facts=facts)
        self.assertEqual(with_checkout.relative_resolved, [])
        self.assertEqual(with_checkout.relative_unresolved, ["..ABSTRACT"])
        self.assertIn("..ABSTRACT", set(entities["title"]))

    def test_the_checkout_settles_a_name_the_corpus_cannot(self):
        # ``..UTILS.TIMER2`` resolves to celery.utils.timer2 from any of the
        # indexed worker files. No indexed path backs it, so corpus-only
        # evidence refuses; the checkout has the file and the dots come off.
        rows = [("..UTILS.TIMER2", "MODULE", "A timer.")]

        _entities, corpus_only = self.ground(rows)
        self.assertEqual(corpus_only.relative_unresolved, ["..UTILS.TIMER2"])

        facts = RepoFacts(
            root="/tmp/celery", source_files=[*self.PATHS, "celery/utils/timer2.py"],
        )
        entities, with_checkout = self.ground(rows, facts=facts)
        self.assertEqual(
            with_checkout.relative_resolved, [("..UTILS.TIMER2", "CELERY.UTILS.TIMER2")],
        )
        # Resolved, not grounded: the name is now spelled correctly and the
        # module layer is free to report it as naming an unindexed file.
        self.assertIn("CELERY.UTILS.TIMER2", set(entities["title"]))


HEADER = (
    '"""This file is located at {path} from repository url '
    "https://github.com/celery/celery, repository slug celery-v2-5-5, "
    'multi_repo false, runtime Python 2.7"""\n'
)


def document_frame(rows):
    """A minimal GraphRAG ``documents`` table: a header plus a body.

    pandas is imported here rather than at module scope because
    ``conftest.real_dataframes`` only swaps the stub out once the module is
    already imported.
    """
    import pandas as pd

    return pd.DataFrame([
        {"title": path, "text": HEADER.format(path=path) + body} for path, body in rows
    ])


class TestGroundSymbols(unittest.TestCase):
    """Class and function entities filed under a module that does not declare them.

    On the restored celery run, 102 of 421 symbol entities named a real symbol
    and the wrong owner. The corpus names the right owner for most of them, so
    this is a join. What it must not do is move a symbol the corpus cannot
    vouch for, because the leaked-versus-invented split downstream reads the
    title the model wrote.
    """

    DOCUMENTS = [
        ("celery/worker/state.py", "def task_accepted(): pass\n\nclass LocalCache:\n"
                                   "    def get(self): pass\n"),
        ("celery/app/base.py", "class App:\n    def config_from_object(self): pass\n"),
    ]

    def ground(self, rows, edges=(), documents=None, facts=None):
        report = GroundingReport()
        entities, relationships = graph.ground_symbols(
            entity_frame(rows), edge_frame(edges), report,
            document_frame(documents or self.DOCUMENTS), facts,
        )
        return entities, relationships, report

    def test_a_misattributed_function_moves_to_the_module_that_declares_it(self):
        entities, _, report = self.ground(
            [("CELERY.APP.BASE.TASK_ACCEPTED", "FUNCTION", "Marks a task accepted.")]
        )
        self.assertEqual(list(entities["title"]), ["CELERY.WORKER.STATE.TASK_ACCEPTED"])
        self.assertEqual(list(entities["type"]), ["FUNCTION"])
        self.assertEqual(report.symbols_refiled, [
            ("CELERY.APP.BASE.TASK_ACCEPTED", "CELERY.WORKER.STATE.TASK_ACCEPTED"),
        ])

    def test_a_qualified_method_keeps_its_class(self):
        entities, _, report = self.ground(
            [("CELERY.APP.BASE.LOCALCACHE.GET", "FUNCTION", "Reads the cache.")]
        )
        self.assertEqual(list(entities["title"]), ["CELERY.WORKER.STATE.LOCALCACHE.GET"])
        self.assertEqual(len(report.symbols_refiled), 1)

    def test_a_correctly_filed_symbol_is_left_alone(self):
        entities, _, report = self.ground(
            [("CELERY.WORKER.STATE.TASK_ACCEPTED", "FUNCTION", "Correct already.")]
        )
        self.assertEqual(list(entities["title"]), ["CELERY.WORKER.STATE.TASK_ACCEPTED"])
        self.assertEqual(report.symbols_refiled, [])

    def test_a_name_the_corpus_cannot_vouch_for_is_left_alone(self):
        # Invention or leakage, and verify tells those apart by reading the
        # title. Renaming it here would destroy the evidence.
        entities, _, report = self.ground(
            [("CELERY.UTILS.NONESUCH", "FUNCTION", "Nothing declares this.")]
        )
        self.assertEqual(list(entities["title"]), ["CELERY.UTILS.NONESUCH"])
        self.assertEqual(report.symbols_refiled, [])

    def test_two_declaring_modules_make_the_answer_ambiguous(self):
        documents = [
            ("celery/worker/state.py", "def reset(): pass\n"),
            ("celery/app/base.py", "def reset(): pass\n"),
        ]
        entities, _, report = self.ground(
            [("CELERY.UTILS.RESET", "FUNCTION", "Resets something.")],
            documents=documents,
        )
        self.assertEqual(list(entities["title"]), ["CELERY.UTILS.RESET"])
        self.assertEqual(report.symbols_refiled, [])
        self.assertEqual(report.symbols_ambiguous, ["CELERY.UTILS.RESET"])

    def test_the_checkout_protects_a_symbol_from_an_indexed_namesake(self):
        # celery/utils/timer2.py declares ``apply_after`` and was never
        # indexed; an indexed module declares a function of the same name.
        # Without the checkout this is a rename onto the namesake, which is
        # the ``..ABSTRACT`` mistake one layer down.
        documents = [("celery/worker/state.py", "def apply_after(): pass\n")]
        rows = [("CELERY.UTILS.TIMER2.APPLY_AFTER", "FUNCTION", "Schedules work.")]

        _entities, _edges, without = self.ground(rows, documents=documents)
        self.assertEqual(without.symbols_refiled, [
            ("CELERY.UTILS.TIMER2.APPLY_AFTER", "CELERY.WORKER.STATE.APPLY_AFTER"),
        ])

        facts = RepoFacts(
            root="/tmp/celery",
            declared_symbols={"celery.utils.timer2": ["apply_after"]},
        )
        entities, _edges, with_checkout = self.ground(
            rows, documents=documents, facts=facts,
        )
        self.assertEqual(with_checkout.symbols_refiled, [])
        self.assertEqual(list(entities["title"]), ["CELERY.UTILS.TIMER2.APPLY_AFTER"])

    def test_a_correction_folds_into_the_row_that_was_already_right(self):
        rows = [
            ("CELERY.WORKER.STATE.TASK_ACCEPTED", "FUNCTION", "The full description."),
            ("CELERY.APP.BASE.TASK_ACCEPTED", "FUNCTION", "Stub."),
        ]
        entities, _, report = self.ground(rows)
        self.assertEqual(list(entities["title"]), ["CELERY.WORKER.STATE.TASK_ACCEPTED"])
        self.assertEqual(list(entities["description"]), ["The full description."])
        self.assertEqual(len(report.symbols_refiled), 1)

    def test_edges_follow_the_refiled_symbol(self):
        edges = [("CELERY.APP.BASE.TASK_ACCEPTED", "CELERY/APP/BASE.PY", "declared in", 1.0)]
        _entities, relationships, _report = self.ground(
            [("CELERY.APP.BASE.TASK_ACCEPTED", "FUNCTION", "Marks a task accepted.")],
            edges=edges,
        )
        self.assertEqual(
            list(relationships["source"]), ["CELERY.WORKER.STATE.TASK_ACCEPTED"]
        )

    def test_a_module_entity_is_not_a_symbol_and_is_not_touched(self):
        entities, _, report = self.ground(
            [("CELERY.APP.BASE.TASK_ACCEPTED", "MODULE", "Shaped like a symbol.")]
        )
        self.assertEqual(list(entities["title"]), ["CELERY.APP.BASE.TASK_ACCEPTED"])
        self.assertEqual(report.symbols_refiled, [])

    def test_without_indexed_declarations_nothing_moves(self):
        entities, _, report = self.ground(
            [("CELERY.APP.BASE.TASK_ACCEPTED", "FUNCTION", "Marks a task accepted.")],
            documents=[("requirements/default.txt", "kombu = 2.1.8\n")],
        )
        self.assertEqual(list(entities["title"]), ["CELERY.APP.BASE.TASK_ACCEPTED"])
        self.assertEqual(report.symbols_refiled, [])


class TestGroundRepository(unittest.TestCase):
    """One repository was indexed, so the graph gets exactly one repository."""

    def ground(self, rows, edges=(), runtime=None, slug=SLUG):
        report = GroundingReport()
        entities, relationships = graph.ground_repository(
            corpus(["celery/app/base.py"], runtime=runtime, slug=slug),
            entity_frame(rows), edge_frame(edges), report,
        )
        return entities, relationships, report

    def test_the_slug_from_the_header_names_the_entity(self):
        entities, _, report = self.ground([("CELERY-V2-5-5", "REPOSITORY", "The task queue.")])
        self.assertEqual(report.repository, "CELERY-V2-5-5")
        self.assertIn("CELERY-V2-5-5", set(entities["title"]))

    def test_the_duplicates_a_lost_header_produces_are_absorbed(self):
        # celery produced three: the correct one plus UNKNOWN and
        # UNKNOWN_REPO, from chunks where the model lost the header.
        entities, _, report = self.ground([
            ("UNKNOWN", "REPOSITORY", "A repository."),
            ("CELERY-V2-5-5", "REPOSITORY", "The task queue."),
            ("UNKNOWN_REPO", "REPOSITORY", "A repository."),
        ])
        self.assertEqual(report.repository_absorbed, ["UNKNOWN", "UNKNOWN_REPO"])
        self.assertEqual(list(entities["type"]).count("REPOSITORY"), 1)

    def test_edges_into_the_absorbed_duplicates_are_redirected(self):
        _, relationships, _ = self.ground(
            [("UNKNOWN_REPO", "REPOSITORY", "A repository."),
             ("CELERY/APP/BASE.PY", "MODULE", "Base.")],
            [("CELERY/APP/BASE.PY", "UNKNOWN_REPO", "belongs to", 10.0)],
        )
        self.assertEqual(list(relationships["target"]), ["CELERY-V2-5-5"])

    def test_the_url_and_runtime_are_written_in_from_the_header(self):
        entities, _, _ = self.ground(
            [("CELERY-V2-5-5", "REPOSITORY", "The distributed task queue.")],
            runtime="Python 2.7",
        )
        description = entities.set_index("title").at["CELERY-V2-5-5", "description"]
        self.assertEqual(description, f"Repository hosted at {REPO}. Runtime stack: "
                                      "Python 2.7. The distributed task queue.")

    def test_grounding_twice_does_not_repeat_the_identity_sentences(self):
        entities, relationships, _ = self.ground(
            [("CELERY-V2-5-5", "REPOSITORY", "The task queue.")], runtime="Python 2.7")
        report = GroundingReport()
        again, _ = graph.ground_repository(
            corpus(["celery/app/base.py"], runtime="Python 2.7"),
            entities, relationships, report,
        )
        description = again.set_index("title").at["CELERY-V2-5-5", "description"]
        self.assertEqual(description.count("Repository hosted at"), 1)
        self.assertEqual(description.count("Runtime stack"), 1)

    def test_a_repository_the_model_never_emitted_is_created(self):
        entities, _, report = self.ground([("CELERY/APP/BASE.PY", "MODULE", "Base.")])
        self.assertIn("CELERY-V2-5-5", report.created)
        self.assertEqual(
            entities.set_index("title").at["CELERY-V2-5-5", "description"],
            f"Repository hosted at {REPO}.",
        )

    def test_headers_with_no_slug_leave_the_entity_alone_and_say_so(self):
        with self.assertLogs("provenance.graph", level="WARNING"):
            entities, _, report = self.ground(
                [("CELERY", "REPOSITORY", "The task queue.")], slug="")
        self.assertIsNone(report.repository)
        self.assertEqual(list(entities["title"]), ["CELERY"])


class TestBelongsTo(unittest.TestCase):
    """The edge the prompt used to ask for, emitted from the join instead."""

    def ground(self, rows, edges=(), slug=SLUG, multi_repo=False):
        report = GroundingReport()
        entities, relationships = graph.ground_repository(
            corpus(["celery/app/base.py"], slug=slug, multi_repo=multi_repo),
            entity_frame(rows), edge_frame(edges), report,
        )
        return entities, relationships, report

    def test_every_module_gains_an_edge_to_the_repository(self):
        _, relationships, report = self.ground([
            ("CELERY-V2-5-5", "REPOSITORY", "The task queue."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
            ("CELERY.APP", "PACKAGE", "The app subpackage."),
        ])
        targets = relationships[relationships["target"] == "CELERY-V2-5-5"]
        self.assertEqual(sorted(targets["source"]), ["CELERY.APP", "CELERY/APP/BASE.PY"])
        self.assertEqual(report.belongs_to_added, 2)

    def test_classes_functions_and_dependencies_get_no_edge(self):
        # A class is reachable through its module, and an external library
        # belongs to nobody here.
        _, relationships, report = self.ground([
            ("CELERY-V2-5-5", "REPOSITORY", "The task queue."),
            ("CELERY.APP.BASE.APP", "CLASS", "The app class."),
            ("CELERY.APP.BASE.APP.TASK", "FUNCTION", "The task decorator."),
            ("KOMBU", "DEPENDENCY", "A messaging library."),
        ])
        self.assertEqual(report.belongs_to_added, 0)
        self.assertEqual(len(relationships), 0)

    def test_an_edge_the_model_already_emitted_is_not_duplicated(self):
        _, relationships, report = self.ground(
            [("CELERY-V2-5-5", "REPOSITORY", "The task queue."),
             ("CELERY/APP/BASE.PY", "MODULE", "Base.")],
            [("CELERY/APP/BASE.PY", "CELERY-V2-5-5", "BELONGS_TO", 10.0)],
        )
        self.assertEqual(report.belongs_to_added, 0)
        self.assertEqual(len(relationships), 1)

    def test_the_models_edge_counts_in_either_direction(self):
        _, _, report = self.ground(
            [("CELERY-V2-5-5", "REPOSITORY", "The task queue."),
             ("CELERY/APP/BASE.PY", "MODULE", "Base.")],
            [("CELERY-V2-5-5", "CELERY/APP/BASE.PY", "contains", 10.0)],
        )
        self.assertEqual(report.belongs_to_added, 0)

    def test_edges_are_produced_even_when_the_model_emitted_none(self):
        _, relationships, report = self.ground([
            ("CELERY-V2-5-5", "REPOSITORY", "The task queue."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
        ])
        self.assertEqual(report.belongs_to_added, 1)
        self.assertEqual(relationships.at[0, "weight"], graph.BELONGS_TO_WEIGHT)

    SIBLING = ("ORG-TIMETABLE-MAIN::COM.ORG.TIMETABLE.CLIENT", "MODULE", "The timetable client.")

    def test_other_repository_module_gets_no_belongs_to(self):
        entities, relationships, _ = self.ground([
            ("ORG-TRAIN-MAIN", "REPOSITORY", "The train service."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
            self.SIBLING,
        ], slug="org-train-main")
        edges = set(zip(relationships["source"], relationships["target"]))
        self.assertNotIn((self.SIBLING[0], "ORG-TRAIN-MAIN"), edges)
        self.assertIn(("CELERY/APP/BASE.PY", "ORG-TRAIN-MAIN"), edges)
        row = entities[entities["title"] == self.SIBLING[0]]
        self.assertEqual(
            [tuple(r) for r in row[["title", "type", "description"]].itertuples(index=False)],
            [self.SIBLING],
        )

    def test_own_slug_prefixed_module_still_gets_belongs_to(self):
        _, relationships, _ = self.ground([
            ("ORG-TRAIN-MAIN", "REPOSITORY", "The train service."),
            ("org-train-main::PKG.MOD", "MODULE", "Own module, prefixed."),
            ("::PKG.OTHER", "MODULE", "An empty prefix names no other repository."),
        ], slug="org-train-main")
        targets = relationships[relationships["target"] == "ORG-TRAIN-MAIN"]
        self.assertEqual(sorted(targets["source"]), ["::PKG.OTHER", "org-train-main::PKG.MOD"])

    def test_belongs_to_count_excludes_other_repository_modules(self):
        _, relationships, report = self.ground([
            ("ORG-TRAIN-MAIN", "REPOSITORY", "The train service."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
            self.SIBLING,
        ], slug="org-train-main")
        self.assertEqual(report.belongs_to_added, 1)
        self.assertEqual(report.belongs_to_added, len(relationships))

    def test_multi_repo_corpus_links_other_repository_module_as_before(self):
        _, relationships, report = self.ground([
            ("ORG-TRAIN-MAIN", "REPOSITORY", "The train service."),
            ("CELERY/APP/BASE.PY", "MODULE", "Base."),
            self.SIBLING,
        ], slug="org-train-main", multi_repo=True)
        edges = set(zip(relationships["source"], relationships["target"]))
        self.assertIn((self.SIBLING[0], "ORG-TRAIN-MAIN"), edges)
        self.assertEqual(report.belongs_to_added, 2)

    def test_language_namespaces_still_get_belongs_to(self):
        # Ruby and C++ write "::" themselves; a slug always contains "-", these never do.
        _, relationships, report = self.ground([
            ("ORG-TRAIN-MAIN", "REPOSITORY", "The train service."),
            ("MYAPP::UTILS", "MODULE", "A Ruby module."),
            ("BOOST::ASIO", "PACKAGE", "A C++ namespace."),
        ], slug="org-train-main")
        targets = relationships[relationships["target"] == "ORG-TRAIN-MAIN"]
        self.assertEqual(sorted(targets["source"]), ["BOOST::ASIO", "MYAPP::UTILS"])
        self.assertEqual(report.belongs_to_added, 2)


class TestGroundRepositoryPerRepository(unittest.TestCase):
    """A single-repo-with-context index holds every listed repository; each keeps its own."""

    FOCAL = ("https://github.com/org/train.git", "org-train-main")
    LIBRARY = ("https://github.com/org/timetable.git", "org-timetable-main")
    CONSUMER = ("https://github.com/org/notifier.git", "org-notifier-main")

    @staticmethod
    def files(repo, paths, runtime):
        url, slug = repo
        return [CorpusFile(path=p, git_repo=url, git_slug=slug, multi_repo=True, runtime=runtime)
                for p in paths]

    def ground(self, rows, edges=(), per_repository=True):
        # The focal repository has the most files, so it is the majority slug.
        indexed = Corpus(files=self.files(self.FOCAL, ["train/a.java", "train/b.java", "pom.xml"], "Java 11")
                         + self.files(self.LIBRARY, ["timetable/client.java", "pom.xml"], "Java 8")
                         + self.files(self.CONSUMER, ["notifier/consumer.py"], "Python 3.7"))
        report = GroundingReport()
        entities, relationships = graph.ground_repository(
            indexed, entity_frame(rows), edge_frame(edges), report, per_repository=per_repository)
        return entities, relationships, report

    def test_each_repository_keeps_its_own_entity_url_and_runtime(self):
        entities, _, _ = self.ground([("ORG-TRAIN-MAIN::TRAIN/A.JAVA", "MODULE", "A.")])
        repositories = entities[entities["type"] == "REPOSITORY"].set_index("title")["description"]
        self.assertEqual(dict(repositories), {
            "ORG-NOTIFIER-MAIN": "Repository hosted at https://github.com/org/notifier.git. "
                                 "Runtime stack: Python 3.7.",
            "ORG-TIMETABLE-MAIN": "Repository hosted at https://github.com/org/timetable.git. "
                                  "Runtime stack: Java 8.",
            "ORG-TRAIN-MAIN": "Repository hosted at https://github.com/org/train.git. "
                              "Runtime stack: Java 11.",
        })

    def test_a_sibling_repository_entity_is_not_absorbed_into_the_majority(self):
        _, relationships, report = self.ground(
            [("ORG-TIMETABLE-MAIN", "REPOSITORY", "The timetable library."),
             ("TIMETABLE", "REPOSITORY", "Hosted at https://github.com/org/timetable.git."),
             ("UNKNOWN_REPO", "REPOSITORY", "A repository."),
             ("ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA", "MODULE", "Client.")],
            [("TIMETABLE", "ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA", "contains", 1.0)])
        self.assertEqual(report.repository_absorbed, ["TIMETABLE", "UNKNOWN_REPO"])
        self.assertEqual(set(zip(relationships["source"], relationships["target"])),
                         {("ORG-TIMETABLE-MAIN", "ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA")})

    def test_modules_belong_to_the_repository_their_slug_names(self):
        _, relationships, report = self.ground([
            ("ORG-TRAIN-MAIN::TRAIN/A.JAVA", "MODULE", "A."),
            ("ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA", "MODULE", "Client."),
            ("ORG-NOTIFIER-MAIN::NOTIFIER/CONSUMER.PY", "MODULE", "Consumer."),
        ])
        self.assertEqual(set(zip(relationships["source"], relationships["target"])), {
            ("ORG-TRAIN-MAIN::TRAIN/A.JAVA", "ORG-TRAIN-MAIN"),
            ("ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA", "ORG-TIMETABLE-MAIN"),
            ("ORG-NOTIFIER-MAIN::NOTIFIER/CONSUMER.PY", "ORG-NOTIFIER-MAIN"),
        })
        self.assertEqual(report.belongs_to_added, 3)

    def test_an_unprefixed_entity_belongs_only_where_one_repository_has_the_file(self):
        _, relationships, _ = self.ground([
            ("NOTIFIER/CONSUMER.PY", "MODULE", "Created from the header."),
            ("POM.XML", "MODULE", "Two repositories have one."),
            ("UTILS", "MODULE", "No indexed file has this name."),
        ])
        self.assertEqual(set(zip(relationships["source"], relationships["target"])),
                         {("NOTIFIER/CONSUMER.PY", "ORG-NOTIFIER-MAIN")})

    def test_without_the_flag_a_multi_repo_index_is_grounded_exactly_as_before(self):
        entities, relationships, report = self.ground(
            [("ORG-TIMETABLE-MAIN", "REPOSITORY", "The timetable library."),
             ("ORG-NOTIFIER-MAIN::NOTIFIER/CONSUMER.PY", "MODULE", "Consumer.")],
            per_repository=False)
        self.assertEqual(list(entities[entities["type"] == "REPOSITORY"]["title"]), ["ORG-TRAIN-MAIN"])
        self.assertEqual(report.repository_absorbed, ["ORG-TIMETABLE-MAIN"])
        self.assertEqual(set(zip(relationships["source"], relationships["target"])),
                         {("ORG-NOTIFIER-MAIN::NOTIFIER/CONSUMER.PY", "ORG-TRAIN-MAIN")})

    def test_ground_passes_the_flag_through(self):
        indexed = Corpus(files=self.files(self.FOCAL, ["train/a.java", "train/b.java"], None)
                         + self.files(self.LIBRARY, ["timetable/client.java"], None))
        rows = [("ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA", "MODULE", "Client.")]
        entities, _, _ = graph.ground(indexed, entity_frame(rows), edge_frame(), per_repository=True)
        self.assertEqual(sorted(entities[entities["type"] == "REPOSITORY"]["title"]),
                         ["ORG-TIMETABLE-MAIN", "ORG-TRAIN-MAIN"])

    def test_contradictory_ownership_is_removed_but_dependencies_are_preserved(self):
        module = "ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA"
        _, relationships, _ = self.ground(
            [(module, "MODULE", "Client."),
             ("NOTIFIER/CONSUMER.PY", "MODULE", "Consumer."),
             ("POM.XML", "MODULE", "Ambiguous owner.")],
            [(module, "ORG-TRAIN-MAIN", "BELONGS_TO", 10.0),
             ("ORG-NOTIFIER-MAIN", module, "client belongs_to the notifier repository", 10.0),
             ("NOTIFIER/CONSUMER.PY", "ORG-TRAIN-MAIN", "BELONGS_TO", 10.0),
             ("POM.XML", "ORG-TRAIN-MAIN", "BELONGS_TO", 10.0),
             (module, "ORG-TRAIN-MAIN", "depends on train", 2.0),
             ("ORG-NOTIFIER-MAIN", module, "imports client", 3.0)],
        )
        self.assertEqual(set(zip(relationships["source"], relationships["target"],
                                 relationships["description"])), {
            (module, "ORG-TRAIN-MAIN", "depends on train"),
            ("ORG-NOTIFIER-MAIN", module, "imports client"),
            ("POM.XML", "ORG-TRAIN-MAIN", "BELONGS_TO"),
            (module, "ORG-TIMETABLE-MAIN", f"{module} BELONGS_TO the ORG-TIMETABLE-MAIN repository"),
            ("NOTIFIER/CONSUMER.PY", "ORG-NOTIFIER-MAIN",
             "NOTIFIER/CONSUMER.PY BELONGS_TO the ORG-NOTIFIER-MAIN repository"),
        })

    def test_overlapping_repository_urls_match_the_longest_prefix(self):
        indexed = Corpus(files=[
            CorpusFile(path="app.py", git_repo=url, git_slug=slug, multi_repo=True)
            for url, slug in [("https://example.com/org/train", "org-a-main"),
                              ("https://example.com/org/train-utils", "org-b-main")]
        ])
        _, relationships = graph.ground_repository(
            indexed,
            entity_frame([("UTILS", "REPOSITORY", "Hosted at https://example.com/org/train-utils/tree/main"),
                          ("ORG-B-MAIN::APP.PY", "MODULE", "App.")]),
            edge_frame([("UTILS", "ORG-B-MAIN::APP.PY", "contains", 1.0)]),
            GroundingReport(), per_repository=True,
        )
        self.assertEqual(list(zip(relationships["source"], relationships["target"])),
                         [("ORG-B-MAIN", "ORG-B-MAIN::APP.PY")])

    def test_repository_aliases_do_not_merge_bad_ownership_into_dependency_edges(self):
        module = "ORG-TIMETABLE-MAIN::TIMETABLE/CLIENT.JAVA"
        _, relationships, _ = self.ground(
            [(module, "MODULE", "Client."), ("UNKNOWN_REPO", "REPOSITORY", "Train.")],
            [(module, "UNKNOWN_REPO", "BELONGS_TO the repository owning this client", 10.0),
             (module, "ORG-TRAIN-MAIN", "imports train", 2.0)],
        )
        dependencies = relationships[relationships["target"] == "ORG-TRAIN-MAIN"]
        self.assertEqual(list(dependencies["description"]), ["imports train"])
        self.assertEqual(list(dependencies["weight"]), [2.0])

    def test_repository_urls_accept_git_suffix_variants_without_prefix_collisions(self):
        indexed = Corpus(files=[
            CorpusFile(path="app.py", git_repo=url, git_slug=slug, multi_repo=True)
            for url, slug in [("https://example.com/org/train", "org-a-main"),
                              ("https://example.com/org/train-utils.git/", "org-b-main")]
        ])
        for description, expected in (
            ("Hosted at https://example.com/org/train-utils/tree/main", "org-b-main"),
            ("Hosted at https://example.com/org/train-utils.git.", "org-b-main"),
            ("Hosted at https://example.com/org/train-extra", "unknown"),
        ):
            with self.subTest(description=description):
                self.assertEqual(graph._repository_slug(
                    "UTILS", description, {f.git_slug: f for f in indexed.files}, "unknown"), expected)


class TestGround(unittest.TestCase):
    """Both passes together, in the order the workflow runs them."""

    ROWS = [
        ("CELERY.WORKER.STATE", "MODULE", "State."),
        ("CELERY/WORKER/STATE.PY", "MODULE", "Tracks which tasks are running."),
        ("UNKNOWN_REPO", "REPOSITORY", "A repository."),
        ("KOMBU", "DEPENDENCY", "A messaging library."),
    ]

    def test_the_whole_reconciliation_runs_in_one_call(self):
        entities, relationships, report = graph.ground(
            corpus(["celery/worker/state.py"]), entity_frame(self.ROWS), edge_frame()
        )
        self.assertEqual(sorted(entities["title"]),
                         ["CELERY-V2-5-5", "CELERY/WORKER/STATE.PY", "KOMBU"])
        self.assertEqual(report.entities_before, 4)
        self.assertEqual(report.entities_after, 3)
        self.assertEqual(report.relationships_after, 1)

    def test_an_unparseable_corpus_leaves_the_graph_as_extracted(self):
        # No headers means nothing authoritative to reconcile against, and a
        # guess here would be worse than the extraction.
        with self.assertLogs("provenance.graph", level="WARNING"):
            entities, _, report = graph.ground(Corpus(), entity_frame(self.ROWS), edge_frame())
        self.assertEqual(len(entities), 4)
        self.assertEqual(report.entities_after, 0)

    def test_a_second_pass_changes_nothing(self):
        indexed = corpus(["celery/worker/state.py"])
        entities, relationships, _ = graph.ground(indexed, entity_frame(self.ROWS), edge_frame())
        again, edges_again, report = graph.ground(indexed, entities, relationships)
        self.assertEqual(list(again["title"]), list(entities["title"]))
        self.assertEqual(list(again["description"]), list(entities["description"]))
        self.assertEqual(len(edges_again), len(relationships))
        self.assertEqual(report.merged, [])
        self.assertEqual(report.created, [])

    def test_creating_an_entity_does_not_break_the_merge_that_follows(self):
        # Creating a row for an unextracted file adds frequency and
        # text_unit_ids columns the extracted rows never had, and concat
        # fills those with NaN. The repository merge runs next and used to
        # raise on the NaN, which took down the whole workflow.
        entities, _, report = graph.ground(
            corpus(["celery/worker/state.py", "celery/app/base.py"]),
            entity_frame(self.ROWS), edge_frame(),
        )
        self.assertEqual(report.created, ["CELERY/APP/BASE.PY"])
        row = entities.set_index("title").loc["CELERY-V2-5-5"]
        self.assertEqual(row["type"], "REPOSITORY")
        self.assertEqual(int(row["frequency"]), 0)

    def test_the_report_renders_without_a_dataframe(self):
        _, _, report = graph.ground(
            corpus(["celery/worker/state.py", "celery/app/base.py"]),
            entity_frame(self.ROWS), edge_frame(),
        )
        rendered = render(report)
        self.assertIn("CELERY-V2-5-5", rendered)
        self.assertIn("BELONGS_TO added:", rendered)
        self.assertIn("merged:", rendered)

    def test_synthesized_rows_carry_non_empty_text_unit_ids_when_units_exist(self):
        entities_in = entity_frame(self.ROWS)
        entities_in["text_unit_ids"] = [["tu-1"], ["tu-2"], ["tu-1"], ["tu-3"]]
        edges_in = edge_frame([("CELERY/WORKER/STATE.PY", "KOMBU", "imports", 1.0)])
        edges_in["text_unit_ids"] = [["tu-2"]]

        entities, relationships, _ = graph.ground(
            corpus(["celery/worker/state.py", "celery/app/base.py"]),
            entities_in,
            edges_in,
        )
        for ids in entities["text_unit_ids"]:
            self.assertIsInstance(ids, list)
            self.assertGreater(len(ids), 0)
            self.assertTrue(all(isinstance(u, str) for u in ids))
        for ids in relationships["text_unit_ids"]:
            self.assertIsInstance(ids, list)
            self.assertGreater(len(ids), 0)
            self.assertTrue(all(isinstance(u, str) for u in ids))


if __name__ == "__main__":
    unittest.main()
