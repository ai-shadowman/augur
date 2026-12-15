import ast
import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from provenance import facts as facts_module
from provenance.models import Layer, Package, RepoFacts
from provenance.pipeline import FACTS_FILENAME
from utils.repo_catalog import (
    _annotate_code_file,
    annotate_focal_repo,
    build_repo_catalog,
    format_annotation,
    read_flat_metadata,
    require_focal_in_list,
    resolve_import,
    save_repo_catalog,
)

TRAIN = "https://github.com/org/train"
TIMETABLE = "https://github.com/org/timetable"
RAIL = "https://github.com/org/rail"


def generate_slug_from_repo(git_repo, git_branch):
    # Imported per call: utils.code_utils loads real pandas/mlflow, and doing that at
    # collection stops other test modules from installing their sys.modules stubs.
    from utils.code_utils import generate_slug_from_repo as slug

    return slug(git_repo, git_branch)


def write_meta(repo_dir, rel, **fields):
    import yaml

    path = Path(repo_dir) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(fields), encoding="utf-8")
    return str(path)


def header(path, slug, runtime=None):
    text = (f"This file is located at {path} from repository url https://github.com/{slug}, "
            f"repository slug {slug}, multi_repo true")
    return text + (f", runtime {runtime}" if runtime else "")


class RealYaml(unittest.TestCase):
    """Other test modules stub yaml in sys.modules at collection; use the real one, scoped per test."""

    def setUp(self):
        modules = self.enterContext(patch.dict(sys.modules))
        for name in [n for n in modules if n == "yaml" or n.startswith("yaml.")]:
            del modules[name]
        importlib.import_module("yaml")


class TestRequireFocalInList(unittest.TestCase):
    LIST = [{"git_repo": TRAIN, "git_branch": "main"},
            {"git_repo": TIMETABLE}]

    def test_returns_slug_of_listed_repo(self):
        self.assertEqual(require_focal_in_list(TRAIN, "main", self.LIST),
                         generate_slug_from_repo(TRAIN, "main"))

    def test_list_item_without_branch_means_main(self):
        self.assertEqual(require_focal_in_list(TIMETABLE, "main", self.LIST),
                         generate_slug_from_repo(TIMETABLE, "main"))

    def test_empty_focal_branch_means_main(self):
        for branch in ("", None):
            with self.subTest(branch=branch):
                self.assertEqual(require_focal_in_list(TIMETABLE, branch, self.LIST),
                                 "org-timetable-main")

    def test_empty_git_repo_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "GIT_REPO"):
            require_focal_in_list("", "main", self.LIST)

    def test_unlisted_repo_is_rejected_naming_both_sides(self):
        with self.assertRaises(ValueError) as ctx:
            require_focal_in_list("https://github.com/org/other", "main", self.LIST)
        self.assertIn(generate_slug_from_repo("https://github.com/org/other", "main"), str(ctx.exception))
        self.assertIn(generate_slug_from_repo(TRAIN, "main"), str(ctx.exception))
        self.assertIn(generate_slug_from_repo(TIMETABLE, "main"), str(ctx.exception))

    def test_other_branch_of_listed_repo_is_rejected(self):
        with self.assertRaises(ValueError):
            require_focal_in_list(TRAIN, "develop", self.LIST)

    def test_spelling_variants_follow_the_slug(self):
        # Review Focus 5: accepted exactly when generate_slug_from_repo agrees.
        for variant in (TRAIN + ".git", TRAIN + "/"):
            with self.subTest(variant=variant):
                same = generate_slug_from_repo(variant, "main") == generate_slug_from_repo(TRAIN, "main")
                if same:
                    require_focal_in_list(variant, "main", self.LIST)
                else:
                    with self.assertRaises(ValueError):
                        require_focal_in_list(variant, "main", self.LIST)


class TestReadFlatMetadata(RealYaml):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_regroups_lists_and_drops_empty_values(self):
        path = write_meta(self.tmp.name, "A_metadata.txt",
                          file_path="src/A.java", language="java", package="com.a", purpose="Does A.",
                          imports_0="a.b", imports_1="", classes_0="C", runtime_stack_0_name="")
        self.assertEqual(read_flat_metadata(path), {
            "file_path": "src/A.java", "language": "java", "package": "com.a",
            "purpose": "Does A.", "imports": ["a.b"], "classes": ["C"]})

    def test_list_items_are_ordered_by_numeric_index(self):
        fields = {f"imports_{i}": f"m{i}" for i in range(12)}
        path = write_meta(self.tmp.name, "A_metadata.txt", file_path="A.py", **fields)
        self.assertEqual(read_flat_metadata(path)["imports"], [f"m{i}" for i in range(12)])

    def test_empty_and_null_values_are_dropped(self):
        path = write_meta(self.tmp.name, "A_metadata.txt",
                          file_path="A.py", language=None, package="", purpose="", imports_0=None)
        self.assertEqual(read_flat_metadata(path), {"file_path": "A.py"})

    def test_non_string_scalars_are_coerced_to_str(self):
        path = write_meta(self.tmp.name, "A_metadata.txt", file_path="A.py", package=12, purpose=True, imports_0=5)
        self.assertEqual(read_flat_metadata(path),
                         {"file_path": "A.py", "package": "12", "purpose": "True", "imports": ["5"]})

    def test_file_without_file_path_is_none(self):
        path = write_meta(self.tmp.name, "A_metadata.txt", language="java", package="com.a")
        self.assertIsNone(read_flat_metadata(path))
        empty = write_meta(self.tmp.name, "B_metadata.txt", file_path="", package="com.a")
        self.assertIsNone(read_flat_metadata(empty))

    def test_non_mapping_yaml_is_none(self):
        path = Path(self.tmp.name) / "A_metadata.txt"
        path.write_text("- just\n- a list\n", encoding="utf-8")
        self.assertIsNone(read_flat_metadata(str(path)))
        path.write_text("plain text", encoding="utf-8")
        self.assertIsNone(read_flat_metadata(str(path)))

    def test_unreadable_file_is_none(self):
        self.assertIsNone(read_flat_metadata(os.path.join(self.tmp.name, "missing_metadata.txt")))
        bad = Path(self.tmp.name) / "bad_metadata.txt"
        bad.write_text("key: [unclosed", encoding="utf-8")
        self.assertIsNone(read_flat_metadata(str(bad)))


class TestBuildRepoCatalog(RealYaml):
    LIST = [{"git_repo": TRAIN, "git_branch": "main"},
            {"git_repo": TIMETABLE}]

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent = self.tmp.name
        self.train = Path(self.parent) / generate_slug_from_repo(TRAIN, "main")
        self.timetable = Path(self.parent) / generate_slug_from_repo(TIMETABLE, "main")
        self.train.mkdir()
        self.timetable.mkdir()

    def build(self, git_repos=None):
        return build_repo_catalog(self.parent, git_repos or self.LIST)

    def test_rolls_up_packages_files_and_languages(self):
        write_meta(self.train, "src/Train_metadata.txt", file_path="src/Train.java", language="java",
                   package="com.org.train", purpose="Models a train.", classes_0="Train")
        write_meta(self.train, "src/Car_metadata.txt", file_path="src/Car.java", language="java",
                   package="com.org.train", purpose="Models a car.", classes_0="Car", classes_1="Wheel")
        write_meta(self.timetable, "app/main_metadata.txt", file_path="app/main.py", language="python",
                   package="app", purpose="Entry point.")
        write_meta(self.timetable, "web/index_metadata.txt", file_path="web/index.js",
                   language="javascript", package="web")

        self.assertEqual(self.build(), {"repos": [
            {"git_repo": TRAIN, "git_branch": "main", "git_slug": self.train.name,
             "languages": ["java"],
             "packages": [{"package": "com.org.train", "files": [
                 {"file_path": "src/Car.java", "purpose": "Models a car.", "classes": ["Car", "Wheel"]},
                 {"file_path": "src/Train.java", "purpose": "Models a train.", "classes": ["Train"]}]}]},
            {"git_repo": TIMETABLE, "git_branch": "main", "git_slug": self.timetable.name,
             "languages": ["javascript", "python"],
             "packages": [
                 {"package": "app", "files": [{"file_path": "app/main.py", "purpose": "Entry point."}]},
                 {"package": "web", "files": [{"file_path": "web/index.js"}]}]},
        ]})

    def test_files_without_package_are_left_out_of_packages(self):
        write_meta(self.train, "Train_metadata.txt", file_path="Train.java", language="java",
                   package="com.org.train")
        write_meta(self.train, "build_metadata.txt", file_path="build.gradle", language="groovy")
        repo = self.build()["repos"][0]
        self.assertEqual(repo["languages"], ["groovy", "java"])
        self.assertEqual(repo["packages"], [{"package": "com.org.train",
                                             "files": [{"file_path": "Train.java"}]}])

    def test_empty_package_value_is_never_a_package(self):
        # Review Focus 2: '' is absent, not a package named ''.
        write_meta(self.train, "A_metadata.txt", file_path="A.java", language="java", package="")
        write_meta(self.train, "B_metadata.txt", file_path="B.java", language="java", package=None)
        repo = self.build()["repos"][0]
        self.assertNotIn("packages", repo)
        self.assertEqual(repo["languages"], ["java"])

    def test_unusable_metadata_is_skipped_with_a_warning(self):
        (self.train / "bad_metadata.txt").write_text("key: [unclosed", encoding="utf-8")
        (self.train / "tokens_metadata.txt").write_text("{}", encoding="utf-8")
        write_meta(self.train, "A_metadata.txt", file_path="A.java", language="java", package="a")
        with self.assertLogs("utils.repo_catalog", "WARNING"):
            repo = self.build()["repos"][0]
        self.assertEqual(repo["packages"], [{"package": "a", "files": [{"file_path": "A.java"}]}])

    def test_runtime_and_libraries_come_from_provenance_json(self):
        def pkg(name, version):
            return Package(name=name, ecosystem="maven", layer=Layer.PACKAGE,
                           source_file="pom.xml", version=version)

        facts_module.write(RepoFacts(root="/train", runtime="Java 17", packages=[
            pkg("junit", "5.10.0"), pkg("guava", "33.0"), pkg("junit", "5.10.0"), pkg("slf4j", None)]),
            self.train / FACTS_FILENAME)
        (self.train / "Train.txt").write_text(header("Train.java", self.train.name, "Java 8"), encoding="utf-8")

        repo = self.build()["repos"][0]
        self.assertEqual(repo["runtime_stack"], ["Java 17"])
        self.assertEqual(repo["libraries"], [{"name": "guava", "version": "33.0"},
                                             {"name": "junit", "version": "5.10.0"},
                                             {"name": "slf4j"}])

    def test_runtime_falls_back_to_header_suffix(self):
        (self.train / "a.txt").write_text(
            header("A.java", self.train.name, "Java 17 / Maven 3.9") + "\n Package: com.a\n",
            encoding="utf-8")
        # A file with no metadata lines closes its comment on the header line.
        (self.train / "b.txt").write_text("/*" + header("B.java", self.train.name, "Java 17") + "*/\nclass B {}\n",
                                          encoding="utf-8")
        repo = self.build()["repos"][0]
        self.assertEqual(repo["runtime_stack"], ["Java 17", "Maven 3.9"])
        self.assertNotIn("libraries", repo)

    def test_header_below_line_three_is_ignored(self):
        (self.train / "a.txt").write_text(
            "/*\n\n\n" + header("A.java", self.train.name, "Java 17") + "*/\n", encoding="utf-8")
        self.assertNotIn("runtime_stack", self.build()["repos"][0])

    def test_unreadable_provenance_json_is_skipped_with_a_warning(self):
        (self.train / FACTS_FILENAME).write_text("not json", encoding="utf-8")
        with self.assertLogs("utils.repo_catalog", "WARNING"):
            repo = self.build()["repos"][0]
        self.assertNotIn("libraries", repo)

    def test_missing_optional_data_omits_the_keys(self):
        with self.assertLogs("utils.repo_catalog", "WARNING"):
            catalog = self.build()
        for repo in catalog["repos"]:
            self.assertEqual(set(repo), {"git_repo", "git_branch", "git_slug"})

    def test_missing_repo_directory_raises_naming_the_repo(self):
        missing = "https://github.com/org/absent"
        with self.assertRaisesRegex(RuntimeError, "org/absent"):
            self.build([{"git_repo": missing, "git_branch": "main"}])


def one_repo_catalog(packages, runtime_stack=None):
    repo = {"git_repo": "https://github.com/org/lib", "git_branch": "main", "git_slug": "org-lib-main",
            "packages": packages}
    if runtime_stack:
        repo["runtime_stack"] = runtime_stack
    return {"repos": [repo]}


class TestResolveImport(unittest.TestCase):
    FOCAL = "org-timetable-main"
    CATALOG = {"repos": [
        {"git_repo": TIMETABLE, "git_branch": "main", "git_slug": "org-timetable-main",
         "packages": [{"package": "com.org.timetable",
                       "files": [{"file_path": "src/Model.java", "purpose": "Timetable model."}]}]},
        {"git_repo": TRAIN, "git_branch": "main", "git_slug": "org-train-main", "runtime_stack": ["Java 17"],
         "packages": [
             {"package": "com.org.train", "files": [
                 {"file_path": "src/Car.java", "purpose": "Models a car."},
                 {"file_path": "src/Train.java", "purpose": "Models a train."}]},
             {"package": "com.org.train.api", "files": [
                 {"file_path": "src/api/Routes.java", "purpose": "HTTP routes."}]}]},
        # Listed after org-train-main so the slug sort is observable.
        {"git_repo": RAIL, "git_branch": "main", "git_slug": "org-rail-main",
         "packages": [{"package": "com.org.train",
                       "files": [{"file_path": "src/Rail.java", "purpose": "Rail things."}]}]},
    ]}

    def resolve(self, import_name, catalog=None):
        return resolve_import(import_name, catalog or self.CATALOG, self.FOCAL)

    def by_slug(self, import_name):
        return {match["git_slug"]: match for match in self.resolve(import_name)}

    def test_exact_match(self):
        self.assertEqual([(m["git_slug"], m["package"]) for m in self.resolve("com.org.train.api")],
                         [("org-train-main", "com.org.train.api")])

    def test_prefix_match_with_dot(self):
        self.assertEqual(self.resolve("com.org.train.api.Routes"), [
            {"git_repo": TRAIN, "git_slug": "org-train-main", "package": "com.org.train.api",
             "purpose": "HTTP routes.", "runtime": "Java 17"}])

    def test_wildcard_import(self):
        self.assertEqual([(m["git_slug"], m["package"]) for m in self.resolve("com.org.train.api.*")],
                         [("org-train-main", "com.org.train.api")])

    def test_longest_package_wins(self):
        self.assertEqual([m["package"] for m in self.resolve("com.org.train.api.Routes")],
                         ["com.org.train.api"])

    def test_tie_returns_both_sorted_by_slug(self):
        matches = self.resolve("com.org.train.Train")
        self.assertEqual([m["git_slug"] for m in matches], ["org-rail-main", "org-train-main"])
        self.assertEqual({m["package"] for m in matches}, {"com.org.train"})

    def test_string_prefix_that_is_not_a_path_prefix_does_not_match(self):
        # Review Focus 1.
        self.assertEqual(self.resolve("com.org.trainer.Core"), [])
        self.assertEqual(self.resolve("trainer.core", one_repo_catalog(
            [{"package": "train", "files": [{"file_path": "train/core.py"}]}])), [])

    def test_slash_and_double_colon_separators(self):
        catalog = one_repo_catalog([
            {"package": "lib/train", "files": [{"file_path": "lib/train/car.go"}]},
            {"package": "train", "files": [{"file_path": "src/car.rs"}]}])
        self.assertEqual([m["package"] for m in self.resolve("lib/train/car", catalog)], ["lib/train"])
        self.assertEqual([m["package"] for m in self.resolve("train::car", catalog)], ["train"])

    def test_own_package_never_matches(self):
        self.assertEqual(self.resolve("com.org.timetable.Model"), [])

    def focal_and_sibling(self, focal_package, sibling_package):
        repos = [(TIMETABLE, self.FOCAL, focal_package), (TRAIN, "org-train-main", sibling_package)]
        return {"repos": [{"git_repo": url, "git_branch": "main", "git_slug": slug,
                           "packages": [{"package": package, "files": [{"file_path": "src/X.java"}]}]}
                          for url, slug, package in repos]}

    def test_own_package_vetoes_a_shorter_sibling_package(self):
        self.assertEqual(self.resolve("com.org.timetable.Model",
                                      self.focal_and_sibling("com.org.timetable", "com.org")), [])

    def test_own_package_vetoes_an_equal_sibling_package(self):
        self.assertEqual(self.resolve("app.models", self.focal_and_sibling("app", "app")), [])

    def test_longer_sibling_package_still_beats_own_package(self):
        matches = self.resolve("com.org.train.Train", self.focal_and_sibling("com.org", "com.org.train"))
        self.assertEqual([(m["git_slug"], m["package"]) for m in matches], [("org-train-main", "com.org.train")])

    def test_relative_import_never_resolves(self):
        self.assertEqual(self.resolve("..train"), [])

    def test_empty_import_never_resolves(self):
        self.assertEqual(self.resolve(""), [])

    def test_no_match(self):
        self.assertEqual(self.resolve("org.junit.Test"), [])

    def test_matching_is_case_sensitive(self):
        self.assertEqual(self.resolve("com.org.Train.api"), [])

    def test_file_purpose_used_when_last_segment_names_a_file(self):
        matches = self.by_slug("com.org.train.Car")
        self.assertEqual(matches["org-train-main"]["purpose"], "Models a car.")
        self.assertEqual(matches["org-rail-main"]["purpose"], "Rail things.")

    def test_package_purpose_joins_first_three_files(self):
        self.assertEqual(self.by_slug("com.org.train.*")["org-train-main"]["purpose"],
                         "Models a car.; Models a train.")
        catalog = one_repo_catalog([{"package": "pkg", "files": [
            {"file_path": "pkg/d.py", "purpose": "D."}, {"file_path": "pkg/a.py", "purpose": "A."},
            {"file_path": "pkg/b.py"}, {"file_path": "pkg/c.py", "purpose": "C."}]}])
        self.assertEqual(self.resolve("pkg", catalog)[0]["purpose"], "A.; C.")

    def test_purpose_is_one_line_and_at_most_200_chars(self):
        text = "Line one.\n  Line\ttwo.  " + "x" * 300
        catalog = one_repo_catalog([{"package": "pkg", "files": [{"file_path": "pkg/a.py", "purpose": text}]}])
        purpose = self.resolve("pkg.a", catalog)[0]["purpose"]
        self.assertEqual(purpose, ("Line one. Line two. " + "x" * 300)[:200])
        self.assertEqual(len(purpose), 200)

    def test_runtime_joined(self):
        self.assertEqual(self.by_slug("com.org.train.Train")["org-train-main"]["runtime"], "Java 17")
        catalog = one_repo_catalog([{"package": "pkg", "files": [{"file_path": "pkg/a.py"}]}],
                                   ["Python 3.12", "pip 24"])
        self.assertEqual(self.resolve("pkg", catalog)[0]["runtime"], "Python 3.12 / pip 24")

    def test_unknown_purpose_and_runtime_are_empty(self):
        match = self.resolve("lib.x", one_repo_catalog([{"package": "lib", "files": [{"file_path": "lib/x.py"}]}]))[0]
        self.assertEqual((match["purpose"], match["runtime"]), ("", ""))


class TestFormatAnnotation(unittest.TestCase):
    TRAIN_MATCH = {"git_repo": TRAIN, "git_slug": "org-train-main",
                   "package": "com.org.train", "purpose": "Models a train.", "runtime": "Java 17"}

    def test_full(self):
        self.assertEqual(
            format_annotation([self.TRAIN_MATCH]),
            "(provided by repository https://github.com/org/train, slug org-train-main; "
            "purpose: Models a train.; runtime: Java 17)")

    def test_omits_empty_purpose_and_runtime(self):
        self.assertEqual(format_annotation([dict(self.TRAIN_MATCH, purpose="", runtime="")]),
                         "(provided by repository https://github.com/org/train, slug org-train-main)")
        self.assertEqual(format_annotation([dict(self.TRAIN_MATCH, purpose="")]),
                         "(provided by repository https://github.com/org/train, slug org-train-main; "
                         "runtime: Java 17)")

    def test_two_matches_are_two_groups_separated_by_a_space(self):
        rail = {"git_repo": RAIL, "git_slug": "org-rail-main", "package": "com.org.train",
                "purpose": "Rail things.", "runtime": ""}
        self.assertEqual(
            format_annotation([rail, self.TRAIN_MATCH]),
            "(provided by repository https://github.com/org/rail, slug org-rail-main; purpose: Rail things.) "
            "(provided by repository https://github.com/org/train, slug org-train-main; "
            "purpose: Models a train.; runtime: Java 17)")

    def test_no_matches_is_empty_string(self):
        self.assertEqual(format_annotation([]), "")


class TestAnnotateCodeFile(unittest.TestCase):
    ANNOTATION = "(provided by repository https://github.com/org/train, slug org-train-main)"

    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "Model.txt"

    def generated_header(self, language, import_name):
        from pipelines.base.data_generation import generate_code_comment

        file_path = "src/Model.java" if language == "java" else "src/model.py"
        return generate_code_comment({
            "file_path": file_path, "language": language, "git_repo": TIMETABLE,
            "git_slug": "org-timetable-main", "multi_repo": True, "imports": [import_name],
        }, file_path)

    def assert_generated_header_annotated(self, language, import_name, end):
        header = self.generated_header(language, import_name)
        self.assertTrue(header.endswith(f"- [import] {import_name}{end}"))
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                text = (header + "\nunchanged source: café\n").replace("\n", newline)
                self.path.write_bytes(text.encode("utf-8"))

                _annotate_code_file(self.path, {import_name: self.ANNOTATION})

                expected = text.replace(
                    f"- [import] {import_name}{end}",
                    f"- [import] {import_name} {self.ANNOTATION}{end}", 1)
                self.assertEqual(self.path.read_bytes(), expected.encode("utf-8"))

    def test_java_imports_only_header_is_annotated_before_comment_end(self):
        self.assert_generated_header_annotated("java", "com.org.train.Train", "*/")

    def test_python_imports_only_header_is_annotated_before_comment_end(self):
        self.assert_generated_header_annotated("python", "pkg.mod", '"""')

    def test_longer_import_sharing_an_annotation_prefix_is_not_annotated(self):
        text = self.generated_header("java", "com.org.train.TrainUtils") + "\r\n"
        self.path.write_bytes(text.encode("utf-8"))
        os.utime(self.path, ns=(1_000_000_000, 1_000_000_000))

        _annotate_code_file(self.path, {"com.org.train.Train": self.ANNOTATION})

        self.assertEqual(self.path.read_bytes(), text.encode("utf-8"))
        self.assertEqual(self.path.stat().st_mtime_ns, 1_000_000_000)


class TestAnnotateFocalRepo(RealYaml):
    FOCAL = TestResolveImport.FOCAL
    CATALOG = TestResolveImport.CATALOG
    HEADER = "/*This file is located at src/Model.java from repository url U, repository slug S, multi_repo true\n"
    REST = ("\n Package: com.org.timetable\n\nDependencies:\n"
            "- [import] com.org.train.Train\n- [import] java.util.List\n- [library] junit 5\n*/\n"
            "import com.org.train.Train;\n// - [import] com.org.train.Train\n")
    ANNOTATION = format_annotation(resolve_import("com.org.train.Train", CATALOG, FOCAL))
    ANNOTATED = "- [import] com.org.train.Train " + ANNOTATION

    def setUp(self):
        super().setUp()
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source, self.dest = tmp / "source", tmp / "dest"
        self.write_code(self.HEADER + self.REST)
        write_meta(self.source, "src/Model_metadata.txt", file_path="src/Model.java", package="com.org.timetable",
                   multi_repo="true", imports_0="com.org.train.Train", imports_1="java.util.List")
        (self.source / FACTS_FILENAME).write_text('{"runtime": "Java 17"}\n', encoding="utf-8")

    def write_code(self, text):
        path = self.source / "src" / "Model.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())

    def annotate(self):
        return annotate_focal_repo(str(self.source), str(self.dest), self.CATALOG, self.FOCAL)

    def code(self, root=None):
        return ((root or self.dest) / "src" / "Model.txt").read_bytes().decode()

    def lines(self):
        return self.code().split("\n")

    def snapshot(self, root):
        return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def test_first_line_flag_is_preserved(self):
        self.annotate()
        self.assertEqual(self.lines()[0], self.HEADER.rstrip("\n"))

    def test_flag_already_false_is_left_false(self):
        header = self.HEADER.replace("multi_repo true", "multi_repo false")
        self.write_code(header + self.REST)
        self.annotate()
        self.assertEqual(self.lines()[0], header.rstrip("\n"))

    def test_resolved_import_line_gets_the_annotation(self):
        self.assertIn("provided by repository", self.ANNOTATION)
        self.annotate()
        self.assertEqual(self.lines()[5], self.ANNOTATED)

    def test_unresolved_import_and_library_lines_are_byte_identical(self):
        self.annotate()
        self.assertEqual(self.lines()[6:8], ["- [import] java.util.List", "- [library] junit 5"])

    def test_only_resolved_import_lines_differ(self):
        self.annotate()
        before, after = self.code(self.source).split("\n"), self.lines()
        self.assertEqual(len(before), len(after))
        self.assertEqual([i for i, (a, b) in enumerate(zip(before, after)) if a != b], [5])
        self.assertTrue(self.code().endswith("// - [import] com.org.train.Train\n"))

    def test_line_endings_and_missing_final_newline_are_kept(self):
        self.write_code((self.HEADER + self.REST).replace("\n", "\r\n").removesuffix("\r\n"))
        self.annotate()
        self.assertEqual(self.code(), (self.HEADER + self.REST)
                         .replace("- [import] com.org.train.Train\n", self.ANNOTATED + "\n", 1)
                         .replace("\n", "\r\n").removesuffix("\r\n"))

    def test_header_line_on_second_line_is_still_found(self):
        self.write_code("/*\n" + self.HEADER.removeprefix("/*") + self.REST)
        self.annotate()
        lines = self.lines()
        self.assertEqual(lines[0], "/*")
        self.assertIn("repository slug S, multi_repo true", lines[1])
        self.assertEqual(lines[6], self.ANNOTATED)

    def test_header_lookalike_in_code_body_is_not_rewritten(self):
        # Review Focus 3.
        body = "This file is located at X, multi_repo true\nDependencies:\n- [import] com.org.train.Train\n"
        self.write_code(self.HEADER + self.REST + body)
        self.annotate()
        self.assertEqual(self.lines()[9:], ["import com.org.train.Train;", "// - [import] com.org.train.Train",
                                            *body.split("\n")])

    def test_header_below_line_three_keeps_its_flag(self):
        self.write_code("/*\n\n\n" + self.HEADER.removeprefix("/*") + self.REST)
        self.annotate()
        self.assertIn("multi_repo true", self.lines()[3])
        self.assertEqual(self.lines()[8], self.ANNOTATED)

    def test_file_without_dependencies_block_is_unchanged(self):
        text = self.HEADER + "\n Package: com.org.timetable*/\nimport com.org.train.Train;\n- [import] com.org.train.Train\n"
        self.write_code(text)
        self.annotate()
        self.assertEqual(self.code(), text)

    def test_metadata_file_keeps_flag_and_gets_annotated_import(self):
        import yaml

        self.annotate()
        data = yaml.safe_load((self.dest / "src" / "Model_metadata.txt").read_text(encoding="utf-8"))
        self.assertEqual(data["multi_repo"], "true")
        self.assertEqual(data["imports_0"], "com.org.train.Train " + self.ANNOTATION)
        self.assertEqual(data["imports_1"], "java.util.List")
        self.assertEqual((data["file_path"], data["package"]), ("src/Model.java", "com.org.timetable"))

    def test_annotated_copy_parses_as_multi_repo(self):
        from provenance.corpus import parse_header

        write_meta(self.source, "src/Model_metadata.txt", file_path="src/Model.java", git_repo="U", git_slug="S",
                   multi_repo="true", imports_0="com.org.train.Train")
        self.annotate()
        for name in ("Model.txt", "Model_metadata.txt"):
            with self.subTest(name=name):
                self.assertIs(parse_header((self.dest / "src" / name).read_text(encoding="utf-8")).multi_repo, True)

    def test_combined_index_copy_keeps_multi_repo_and_annotates_imports(self):
        import yaml

        from provenance.corpus import parse_header

        write_meta(self.source, "src/Model_metadata.txt", file_path="src/Model.java", git_repo="U", git_slug="S",
                   multi_repo="true", imports_0="com.org.train.Train")
        annotate_focal_repo(str(self.source), str(self.dest), self.CATALOG, self.FOCAL)
        code = (self.dest / "src" / "Model.txt").read_text(encoding="utf-8")
        self.assertEqual(code, (self.HEADER + self.REST).replace("- [import] com.org.train.Train\n",
                                                                self.ANNOTATED + "\n", 1))
        meta = (self.dest / "src" / "Model_metadata.txt").read_text(encoding="utf-8")
        self.assertEqual(yaml.safe_load(meta)["imports_0"], "com.org.train.Train " + self.ANNOTATION)
        for text in (code, meta):
            self.assertIs(parse_header(text).multi_repo, True)

    def test_metadata_without_code_file_is_still_rewritten(self):
        import yaml

        (self.source / "src" / "Model.txt").unlink()
        self.assertEqual(self.annotate()["files"], 1)
        data = yaml.safe_load((self.dest / "src" / "Model_metadata.txt").read_text(encoding="utf-8"))
        self.assertEqual(data["multi_repo"], "true")
        self.assertEqual(data["imports_0"], "com.org.train.Train " + self.ANNOTATION)

    def test_files_without_resolved_imports_keep_bytes_and_modification_times(self):
        self.write_code(self.HEADER + "\nDependencies:\n- [import] java.util.List\n*/\n")
        meta = self.source / "src" / "Model_metadata.txt"
        meta.write_text("# keep this comment and formatting\nfile_path: src/Model.java\n"
                        "multi_repo: true\nimports_0: 'java.util.List'\n", encoding="utf-8")
        for path in (meta, self.source / "src" / "Model.txt"):
            os.utime(path, ns=(1_000_000_000, 1_000_000_000))

        self.assertEqual(self.annotate(), {"files": 1, "resolved_imports": 0, "unresolved_imports": 1})

        for path in (meta, self.source / "src" / "Model.txt"):
            copied = self.dest / path.relative_to(self.source)
            self.assertEqual(copied.read_bytes(), path.read_bytes())
            self.assertEqual(copied.stat().st_mtime_ns, 1_000_000_000)

    def test_source_dir_is_not_modified(self):
        before = self.snapshot(self.source)
        self.annotate()
        self.assertEqual(self.snapshot(self.source), before)

    def test_other_files_are_copied_untouched(self):
        # tokens_metadata.txt is a telemetry sidecar, not source metadata: the pair is skipped.
        (self.source / "tokens.txt").write_text("{}", encoding="utf-8")
        (self.source / "tokens_metadata.txt").write_text("{}", encoding="utf-8")
        with self.assertLogs("utils.repo_catalog", "WARNING"):
            self.assertEqual(self.annotate()["files"], 1)
        for name in (FACTS_FILENAME, "tokens.txt", "tokens_metadata.txt"):
            self.assertEqual((self.dest / name).read_bytes(), (self.source / name).read_bytes())

    def test_existing_dest_dir_is_replaced(self):
        self.dest.mkdir()
        (self.dest / "stale.txt").write_text("old", encoding="utf-8")
        self.annotate()
        self.assertFalse((self.dest / "stale.txt").exists())
        self.assertTrue((self.dest / "src" / "Model.txt").is_file())

    def test_dest_overlapping_source_is_rejected(self):
        before = self.snapshot(self.source)
        for dest in (self.source, self.source / "out", self.source.parent):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                annotate_focal_repo(str(self.source), str(dest), self.CATALOG, self.FOCAL)
        self.assertEqual(self.snapshot(self.source), before)

    def test_counts(self):
        self.assertEqual(self.annotate(), {"files": 1, "resolved_imports": 1, "unresolved_imports": 1})

    def test_missing_source_dir_raises(self):
        with self.assertRaises(RuntimeError):
            annotate_focal_repo(str(self.source.parent / "absent"), str(self.dest), self.CATALOG, self.FOCAL)

    def test_source_dir_without_txt_files_raises(self):
        empty = self.source.parent / "empty"
        empty.mkdir()
        (empty / FACTS_FILENAME).write_text("{}", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            annotate_focal_repo(str(empty), str(self.dest), self.CATALOG, self.FOCAL)
        self.assertFalse(self.dest.exists())


class TestSaveRepoCatalog(unittest.TestCase):
    CATALOG = {"repos": [{"git_slug": "org-train-main", "git_repo": TRAIN, "git_branch": "main"}]}
    TAGS = {"category": "data-generation", "multi_repo": "True", "repo-catalog": "true"}

    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.loader = self.enterContext(patch("loaders.default_asset_loader.DefaultAssetLoader"))

    def test_writes_json_and_returns_path(self):
        path = save_repo_catalog(self.CATALOG, self.tmp)
        self.assertEqual(path, os.path.join(self.tmp, "repo_catalog.json"))
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), self.CATALOG)
        self.assertEqual(Path(path).read_text(encoding="utf-8"),
                         json.dumps(self.CATALOG, indent=2, sort_keys=True))

    def test_logs_under_multi_repo_metadata_path_with_tags(self):
        path = save_repo_catalog(self.CATALOG, self.tmp)
        self.loader.get_log_results_artifact_path.assert_called_once_with(
            self.loader.RESULTS_PATH_PREFIX_METADATA, git_slug=None, multi_repo=True)
        self.loader.return_value.log_results.assert_called_once_with(
            path, artifact_path=self.loader.get_log_results_artifact_path.return_value, tags=self.TAGS)

    def test_logging_failure_does_not_raise(self):
        self.loader.return_value.log_results.side_effect = RuntimeError("tracking server down")
        with self.assertLogs("utils.repo_catalog", "WARNING"):
            path = save_repo_catalog(self.CATALOG, self.tmp)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), self.CATALOG)


class TestExtractGraphPromptRule(unittest.TestCase):
    # The rule is added to the run's copy of the prompt in single-repo-with-context mode only.
    ASSET = (Path(__file__).resolve().parents[1] / "assets/graphrag/extract_graph.txt").read_text()

    def setUp(self):
        from utils.prompt_utils import _CONTEXT_RULES

        anchor, rule = _CONTEXT_RULES["extract_graph.txt"]
        self.PROMPT = self.ASSET.replace(anchor, rule + anchor, 1)

    def test_shared_asset_has_no_annotation_rule(self):
        self.assertNotIn("provided by repository", self.ASSET)
        self.assertNotEqual(self.PROMPT, self.ASSET)

    def test_prompt_recognises_the_annotation_format_annotation_writes(self):
        annotation = format_annotation([{"git_repo": "U", "git_slug": "S", "package": "p",
                                         "purpose": "", "runtime": ""}])
        self.assertTrue(annotation.startswith("(provided by repository "))
        self.assertIn("(provided by repository <url>, slug <slug>", self.PROMPT)

    def test_rule_names_the_relationship_and_the_no_annotation_guard(self):
        self.assertIn("An import line with no annotation is\n  unaffected by this rule.", self.PROMPT)
        rule = self.PROMPT[self.PROMPT.index("(provided by repository <url>"):]
        self.assertIn("CROSS_REPO_IMPORTS", rule[:700])


class TestPrepareContextCodebase(RealYaml):
    LIST = [{"git_repo": TRAIN, "git_branch": "main"}, {"git_repo": TIMETABLE}]

    def setUp(self):
        # Slugs first: utils.code_utils loads numpy, which cannot be reloaded once RealYaml's scope drops it.
        train, focal = (generate_slug_from_repo(repo, "main") for repo in (TRAIN, TIMETABLE))
        super().setUp()
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.train_slug, self.focal_slug = train, focal
        self.parent, self.dest = tmp / "target", tmp / "target-single-repo-with-context"
        focal = self.parent / focal
        write_meta(self.parent / train, "src/Train_metadata.txt",
                   file_path="src/Train.java", language="java", package="com.org.train", purpose="Models a train.")
        write_meta(focal, "src/Model_metadata.txt", file_path="src/Model.java", language="java",
                   package="com.org.timetable", imports_0="com.org.train.Train", imports_1="java.util.List")
        (focal / "src" / "Model.txt").write_text(TestAnnotateFocalRepo.HEADER + TestAnnotateFocalRepo.REST,
                                                 encoding="utf-8")
        self.enterContext(patch("loaders.default_asset_loader.DefaultAssetLoader"))

    def prepare(self, git_repo):
        from utils.repo_catalog import prepare_context_codebase

        return prepare_context_codebase(git_repo, "main", self.LIST, str(self.parent), str(self.dest))

    def test_copies_every_repository_and_annotates_the_focal_one_in_place(self):
        source = (self.parent / self.focal_slug / "src" / "Model.txt").read_text(encoding="utf-8")
        self.assertEqual(self.prepare(TIMETABLE), {"files": 1, "resolved_imports": 1, "unresolved_imports": 1})
        self.assertTrue((self.parent / "repo_catalog.json").is_file())
        annotated = (self.dest / self.focal_slug / "src" / "Model.txt").read_text(encoding="utf-8")
        self.assertIn(f"- [import] com.org.train.Train (provided by repository {TRAIN}, slug ", annotated)
        # The combined index keeps every header multi-repo, so the model still prefixes names with slugs.
        self.assertIn("multi_repo true", annotated)
        self.assertNotIn("multi_repo false", annotated)
        self.assertTrue((self.dest / self.train_slug / "src" / "Train_metadata.txt").is_file())
        # The data generation output other runs read is left as it was.
        self.assertEqual((self.parent / self.focal_slug / "src" / "Model.txt").read_text(encoding="utf-8"), source)

    def test_a_second_run_replaces_the_previous_copy(self):
        self.prepare(TIMETABLE)
        (self.dest / "stale.txt").write_text("from an earlier run", encoding="utf-8")
        self.prepare(TIMETABLE)
        self.assertFalse((self.dest / "stale.txt").exists())

    def test_only_listed_repositories_and_root_telemetry_and_catalog_are_copied(self):
        write_meta(self.parent / "org-removed-main", "Removed_metadata.txt", file_path="Removed.java")
        (self.parent / "unrelated.txt").write_text("out-of-scope evidence", encoding="utf-8")
        (self.parent / "unrelated.json").write_text("{}", encoding="utf-8")
        telemetry = {f"{name}{suffix}" for name in
                     ("durations", "tokens", "project_metrics", "benchmark_results")
                     for suffix in (".json", ".txt", "_metadata.txt")}
        for name in telemetry:
            (self.parent / name).write_text("{}\n", encoding="utf-8")

        self.prepare(TIMETABLE)

        self.assertEqual({path.name for path in self.dest.iterdir()},
                         {self.focal_slug, self.train_slug, "repo_catalog.json", *telemetry})
        for name in telemetry | {"repo_catalog.json"}:
            self.assertEqual((self.dest / name).read_bytes(), (self.parent / name).read_bytes())
        catalog = json.loads((self.dest / "repo_catalog.json").read_text(encoding="utf-8"))
        self.assertEqual({repo["git_slug"] for repo in catalog["repos"]},
                         {"org-train-main", "org-timetable-main"})

    def test_focal_tree_is_copied_once(self):
        import shutil

        with patch("shutil.copytree", wraps=shutil.copytree) as copytree:
            self.prepare(TIMETABLE)

        self.assertEqual(sum(Path(call.args[0]) == self.parent / self.focal_slug
                             for call in copytree.call_args_list), 1)
        code = (self.dest / self.focal_slug / "src" / "Model.txt").read_text(encoding="utf-8")
        self.assertEqual(code.count("provided by repository"), 1)

    def test_duplicate_and_equivalent_repos_copy_each_slug_once_and_preserve_scope(self):
        import shutil

        self.LIST = [*self.LIST, {"git_repo": TRAIN}, {"git_repo": TRAIN + ".git"},
                     {"git_repo": TIMETABLE + "/"}]
        write_meta(self.parent / "org-unlisted-main", "Other_metadata.txt", file_path="Other.java")
        source = (self.parent / self.focal_slug / "src" / "Model.txt").read_bytes()
        with patch("shutil.copytree", wraps=shutil.copytree) as copytree:
            self.prepare(TIMETABLE)

        self.assertEqual({path.name for path in self.dest.iterdir()},
                         {self.focal_slug, self.train_slug, "repo_catalog.json"})
        for slug in (self.focal_slug, self.train_slug):
            self.assertEqual(sum(Path(call.args[0]) == self.parent / slug
                                 for call in copytree.call_args_list), 1)
        catalog = json.loads((self.dest / "repo_catalog.json").read_text(encoding="utf-8"))
        self.assertEqual([repo["git_repo"] for repo in catalog["repos"]],
                         [repo["git_repo"] for repo in self.LIST])
        self.assertEqual((self.parent / self.focal_slug / "src" / "Model.txt").read_bytes(), source)
        annotated = (self.dest / self.focal_slug / "src" / "Model.txt").read_text(encoding="utf-8")
        self.assertIn("provided by repository", annotated)
        self.assertIn("multi_repo true", annotated)

    def test_unlisted_focal_fails_before_anything_is_written(self):
        with self.assertRaises(ValueError):
            self.prepare(RAIL)
        self.assertFalse((self.parent / "repo_catalog.json").exists())
        self.assertFalse(self.dest.exists())


class TestPrepareIndexingConfigContextRules(unittest.TestCase):
    ASSETS = Path(__file__).resolve().parents[1] / "assets/graphrag"
    NAMES = ("extract_graph.txt", "community_report.txt", "summarize_descriptions.txt",
             "global_search_reduce_system_prompt.txt")

    def prepare(self, git_branch="main", multi_repo=True, **kwargs):
        from utils.prompt_utils import prepare_indexing_config

        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (tmp / "prompts").mkdir()
        for name in self.NAMES:
            (tmp / "prompts" / name).write_text((self.ASSETS / name).read_text())
        cwd = os.getcwd()
        os.chdir(tmp)
        self.addCleanup(os.chdir, cwd)
        with patch("loaders.default_asset_loader.DefaultAssetLoader"):
            prepare_indexing_config(str(tmp / "graph"), generate_slug_from_repo(TRAIN, git_branch), TRAIN, multi_repo,
                                    git_repos=[{"git_repo": TRAIN, "git_branch": git_branch}], **kwargs)
        read = lambda folder: {name: (folder / name).read_text() for name in self.NAMES}  # noqa: E731
        return read(tmp / "graph" / "prompts"), read(tmp / "prompts")

    def test_all_runs_get_supplied_scope_without_modifying_shared_assets(self):
        for kwargs in ({}, {"scan_mode": "something-else"}):
            copied, shared = self.prepare(**kwargs)
            for name in self.NAMES:
                self.assertIn("--- BEGIN AUTHORITATIVE REPOSITORY ARGUMENTS ---", copied[name])
                self.assertIn(TRAIN, copied[name])
                self.assertTrue(copied[name].endswith((self.ASSETS / name).read_text()), name)
                self.assertEqual(shared[name], (self.ASSETS / name).read_text(), name)

    def test_context_runs_get_the_rules_in_their_own_copy_only(self):
        copied, shared = self.prepare(scan_mode="single-repo-with-context")
        self.assertIn("(provided by repository <url>, slug <slug>", copied["extract_graph.txt"])
        self.assertIn("An external repository is not an excluded repository.", copied["community_report.txt"])
        # The working-directory prompts are reused by later runs, so they stay as the assets.
        for name in self.NAMES:
            self.assertEqual(shared[name], (self.ASSETS / name).read_text(), name)

    def test_nonmain_indexing_prompt_keeps_only_the_resolved_branch(self):
        for multi_repo in (False, True):
            with self.subTest(multi_repo=multi_repo):
                copied, _ = self.prepare(git_branch="develop", multi_repo=multi_repo)
                scope = copied["extract_graph.txt"].split(
                    "--- BEGIN AUTHORITATIVE REPOSITORY ARGUMENTS ---", 1)[1].split(
                    "--- END AUTHORITATIVE REPOSITORY ARGUMENTS ---", 1)[0]
                self.assertIn("org-train-develop: https://github.com/org/train", scope)
                self.assertNotIn("org-train-main", scope)

    def test_branch_braces_are_sanitized_before_graphrag_formats_prompts(self):
        from collections import defaultdict

        copied, _ = self.prepare(git_branch="release/{v2}")
        for name, prompt in copied.items():
            rendered = prompt.format_map(defaultdict(lambda: "test-input"))
            self.assertIn("org-train-release--v2--b6e3ce7f", rendered, name)

    def test_a_prompt_without_its_anchor_fails_instead_of_dropping_the_rule(self):
        from utils.prompt_utils import add_context_rules

        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in self.NAMES:
            (tmp / name).write_text("customised prompt\n")
        with self.assertRaises(ValueError):
            add_context_rules(str(tmp))


class TestOrchestratorWiring(unittest.TestCase):
    SRC = (Path(__file__).resolve().parents[1] / "pipelines/orchestrator.py").read_text()

    def test_pipeline_is_defined_and_registered(self):
        tree = ast.parse(self.SRC)
        self.assertIn("single_repo_with_context_pipeline",
                      [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)])
        self.assertIn('"single_repo_with_context"', self.SRC)
        self.assertIn('name="single-repo-with-context-pipeline"', self.SRC)

    def test_existing_pipelines_are_still_registered(self):
        for key in ('"single_repo"', '"multi_repo"', '"data_generation"', '"indexing"', '"analysis"'):
            self.assertIn(key, self.SRC)


class TestRunScriptFlag(unittest.TestCase):
    SH = (Path(__file__).resolve().parents[1] / "scripts/run_pipelines.sh").read_text()

    def test_flag_and_pipeline_name(self):
        self.assertIn('--single-repo-with-context) MODE="single_repo_with_context"', self.SH)
        self.assertIn('trigger_pipeline "single_repo_with_context"', self.SH)
        self.assertIn('MODE="multi"\n', self.SH)  # default unchanged


if __name__ == "__main__":
    unittest.main()
