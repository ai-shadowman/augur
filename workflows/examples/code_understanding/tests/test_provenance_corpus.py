"""Reading back the headers AUGUR itself wrote into every document.

The header is a record of what this pipeline put in front of the model, so
every value in it is known exactly before any call is made. These tests pin
the parse and the folding rules that let a model's spelling of a path be
recognised as the path.
"""

import unittest

from provenance.corpus import (
    Corpus,
    CorpusFile,
    canonical_key,
    from_documents,
    parse_header,
)

HEADER = ('This file is located at celery/worker/state.py from repository url '
          'https://github.com/celery/celery.git, repository slug celery-v2-5-5, '
          'multi_repo false')


def document_frame(rows):
    """GraphRAG's ``documents`` table, reduced to what the parser reads."""
    import pandas as pd

    return pd.DataFrame(rows, columns=["title", "text"])


def corpus_file(path, slug="celery-v2-5-5", repo="https://github.com/celery/celery.git",
                multi_repo=False, runtime=None):
    return CorpusFile(path=path, git_repo=repo, git_slug=slug,
                      multi_repo=multi_repo, runtime=runtime)


class TestCanonicalKey(unittest.TestCase):
    """Three spellings of one file, all produced in a single celery run."""

    CASES = [
        ("a path", "CELERY/WORKER/STATE.PY", "celery.worker.state"),
        ("a dotted name", "celery.worker.state", "celery.worker.state"),
        ("a path without its extension", "CELERY/WORKER/STATE", "celery.worker.state"),
        ("surrounding space", "  celery/worker/state.py  ", "celery.worker.state"),
        ("a leading separator", "/celery/worker/state.py", "celery.worker.state"),
        ("a doubled separator", "celery//worker/state.py", "celery.worker.state"),
        ("a non-source extension", "requirements/default.txt", "requirements.default"),
    ]

    def test_every_spelling_folds_to_one_key(self):
        for label, spelling, expected in self.CASES:
            with self.subTest(label):
                self.assertEqual(canonical_key(spelling), expected)

    def test_underscores_are_not_folded(self):
        # Folding "_" would collide celery.app.__init__ with celery.app.init,
        # and __init__ is a real and very common path segment.
        self.assertNotEqual(
            canonical_key("celery/app/__init__.py"), canonical_key("celery/app/init.py")
        )

    def test_only_the_trailing_extension_comes_off(self):
        self.assertEqual(canonical_key("docs/conf.py.txt"), "docs.conf.py")


class TestParseHeader(unittest.TestCase):
    def test_the_four_required_fields_are_read(self):
        parsed = parse_header(HEADER)
        self.assertEqual(parsed.path, "celery/worker/state.py")
        self.assertEqual(parsed.git_repo, "https://github.com/celery/celery.git")
        self.assertEqual(parsed.git_slug, "celery-v2-5-5")
        self.assertFalse(parsed.multi_repo)
        self.assertIsNone(parsed.runtime)

    def test_the_optional_runtime_is_read_when_present(self):
        self.assertEqual(parse_header(HEADER + ", runtime Python 2.7").runtime, "Python 2.7")

    def test_a_docstring_delimiter_does_not_end_up_in_the_runtime(self):
        text = f'"""{HEADER}, runtime Python 2.7"""\nimport os\n'
        self.assertEqual(parse_header(text).runtime, "Python 2.7")

    def test_non_python_comment_delimiters_do_not_break_header_parsing(self):
        for opener, closer in [
            ("/* ", " */"),
            ("<!-- ", " -->"),
            ("<%-- ", " --%>"),
            ("=begin\n", "\n=end"),
            ("{# ", " #}"),
        ]:
            with self.subTest(closer=closer.strip()):
                text = f"{opener}{HEADER}{closer}\npublic class Main {{}}\n"
                parsed = parse_header(text)
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed.path, "celery/worker/state.py")
                self.assertEqual(parsed.git_slug, "celery-v2-5-5")
                self.assertFalse(parsed.multi_repo)

    def test_flattened_yaml_metadata_sidecar_is_parsed(self):
        yaml_text = (
            "file_path: src/main/java/App.java\n"
            "git_repo: https://github.com/kfrankli/northpolesouthern-train.git\n"
            "git_slug: kfrankli-northpolesouthern-train-main\n"
            "language: java\n"
            "multi_repo: false\n"
        )
        parsed = parse_header(yaml_text)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.path, "src/main/java/App.java")
        self.assertEqual(parsed.git_repo, "https://github.com/kfrankli/northpolesouthern-train.git")
        self.assertEqual(parsed.git_slug, "kfrankli-northpolesouthern-train-main")
        self.assertFalse(parsed.multi_repo)

    def test_multi_repo_is_read_as_a_boolean(self):
        self.assertTrue(parse_header(HEADER.replace("multi_repo false", "multi_repo true")).multi_repo)

    def test_a_document_with_no_header_parses_to_nothing(self):
        self.assertIsNone(parse_header("import os\n\ndef f():\n    pass\n"))

    def test_the_phrase_appearing_late_in_a_file_is_not_treated_as_its_header(self):
        # A file documenting the convention would otherwise claim to be some
        # other file, and every entity in it would be grounded onto that one.
        self.assertIsNone(parse_header(("# padding\n" * 200) + HEADER))

    def test_a_redundant_segment_is_normalised_out_of_the_path(self):
        header = HEADER.replace("celery/worker/state.py", "celery//worker/state.py")
        self.assertEqual(parse_header(header).path, "celery/worker/state.py")


class TestCorpusFile(unittest.TestCase):
    def test_the_title_is_uppercased_to_match_what_graphrag_stores(self):
        # graph_extractor calls .upper() on every name as it parses the
        # model's output, so a title built here has to arrive uppercased or
        # it will never match a row in the table.
        self.assertEqual(corpus_file("celery/worker/state.py").title,
                         "CELERY/WORKER/STATE.PY")

    def test_the_key_is_the_folded_form_of_the_path(self):
        self.assertEqual(corpus_file("celery/worker/state.py").key, "celery.worker.state")


class TestCorpus(unittest.TestCase):
    def setUp(self):
        self.corpus = Corpus(files=[
            corpus_file("celery/app/base.py"),
            corpus_file("celery/worker/state.py"),
            corpus_file("setup.py"),
        ])

    def test_length_is_the_number_of_indexed_documents(self):
        self.assertEqual(len(self.corpus), 3)

    def test_keys_and_by_key_agree(self):
        self.assertEqual(self.corpus.keys, set(self.corpus.by_key()))

    def test_a_directory_proved_by_an_indexed_path_is_a_package_prefix(self):
        # celery/app/base.py being in the corpus is proof that celery and
        # celery/app exist, which is what separates a legitimate package
        # entity from an invented module.
        self.assertEqual(self.corpus.package_prefixes(), {"celery", "celery.app", "celery.worker"})

    def test_a_single_segment_path_contributes_no_prefix(self):
        self.assertNotIn("setup", self.corpus.package_prefixes())

    def test_the_identity_is_the_value_the_headers_agree_on(self):
        self.assertEqual(self.corpus.git_slug, "celery-v2-5-5")
        self.assertEqual(self.corpus.git_repo, "https://github.com/celery/celery.git")
        self.assertFalse(self.corpus.multi_repo)
        self.assertEqual(self.corpus.slugs(), {"celery-v2-5-5"})

    def test_a_runtime_no_header_states_is_none(self):
        self.assertIsNone(self.corpus.runtime)

    def test_disagreeing_headers_take_the_majority_and_say_so(self):
        corpus = Corpus(files=[
            corpus_file("a.py", slug="celery-v2-5-5"),
            corpus_file("b.py", slug="celery-v2-5-5"),
            corpus_file("c.py", slug="celery-main"),
        ])
        with self.assertLogs("provenance.corpus", level="WARNING") as logged:
            self.assertEqual(corpus.git_slug, "celery-v2-5-5")
        self.assertIn("disagree on git_slug", logged.output[0])

    def test_an_empty_corpus_has_no_identity_rather_than_a_guess(self):
        empty = Corpus()
        self.assertIsNone(empty.git_slug)
        self.assertIsNone(empty.git_repo)
        self.assertEqual(len(empty), 0)

    def test_one_multi_repo_header_makes_the_whole_index_multi_repo(self):
        corpus = Corpus(files=[corpus_file("a.py"), corpus_file("b.py", multi_repo=True)])
        self.assertTrue(corpus.multi_repo)


class TestFromDocuments(unittest.TestCase):
    def test_every_parseable_header_becomes_a_file(self):
        corpus = from_documents(document_frame([
            ("d0", f'"""{HEADER}"""\nimport os\n'),
            ("d1", f'"""{HEADER.replace("worker/state", "app/base")}"""\n'),
        ]))
        self.assertEqual([f.path for f in corpus.files],
                         ["celery/worker/state.py", "celery/app/base.py"])
        self.assertEqual(corpus.unparsed, [])

    def test_metadata_sidecar_does_not_duplicate_primary_document(self):
        yaml_sidecar = (
            "file_path: celery/worker/state.py\n"
            "git_repo: https://github.com/celery/celery.git\n"
            "git_slug: celery-v2-5-5\n"
            "multi_repo: false\n"
        )
        corpus = from_documents(document_frame([
            ("state.txt", f"/* {HEADER} */\npublic class State {{}}\n"),
            ("state_metadata.txt", yaml_sidecar),
        ]))
        self.assertEqual([f.path for f in corpus.files], ["celery/worker/state.py"])
        self.assertEqual(corpus.unparsed, [])

    def test_sidecars_with_shared_paths_are_deduplicated_within_each_slug(self):
        for sidecars_first in [False, True]:
            with self.subTest(sidecars_first=sidecars_first):
                primary = [("state.txt", HEADER)]
                sidecars = [
                    (f"{slug}_metadata.txt", f"file_path: celery/worker/state.py\n"
                     f"git_repo: https://example.com/{slug}\ngit_slug: {slug}\nmulti_repo: false\n")
                    for slug in ["celery-v2-5-5", "other-main"]
                ]
                indexed = from_documents(document_frame(
                    sidecars + primary if sidecars_first else primary + sidecars,
                ))
                self.assertEqual([(f.git_slug, f.path) for f in indexed.files], [
                    ("celery-v2-5-5", "celery/worker/state.py"),
                    ("other-main", "celery/worker/state.py"),
                ])
                self.assertEqual(indexed.files[0].git_repo, "https://github.com/celery/celery.git")

    def test_an_unparseable_document_is_named_rather_than_dropped(self):
        # A document with no header is one the grounding pass cannot speak
        # for, and that is worth knowing before concluding its entities were
        # invented.
        with self.assertLogs("provenance.corpus", level="WARNING"):
            corpus = from_documents(document_frame([
                ("good.py", HEADER),
                ("mystery.py", "import os\n"),
            ]))
        self.assertEqual(corpus.unparsed, ["mystery.py"])
        self.assertEqual(len(corpus), 1)

    def test_a_table_without_a_text_column_yields_an_empty_corpus(self):
        import pandas as pd

        self.assertEqual(len(from_documents(pd.DataFrame({"id": [1]}))), 0)

    def test_documents_are_numbered_when_the_table_has_no_titles(self):
        import pandas as pd

        with self.assertLogs("provenance.corpus", level="WARNING"):
            corpus = from_documents(pd.DataFrame({"text": ["no header here"]}))
        self.assertEqual(corpus.unparsed, ["0"])


if __name__ == "__main__":
    unittest.main()
