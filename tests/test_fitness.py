from pathlib import Path

from docsagent.adapters import MarkdownAdapter
from docsagent.extract import ClassInfo, build_classes, build_graph
from docsagent.fitness import check

GRAPH = {"app": set(), "app.core": set(), "app.util": set()}
CLASSES = [ClassInfo("app.core", "Engine", [], ["start", "stop"]), ClassInfo("app.util", "Helper", [], [])]


def doc(text):
    return MarkdownAdapter().parse(text, "d.md")


def levels(findings):
    return sorted((f.level, f.rule) for f in findings)


def test_clean_docs_pass():
    f, cov = check([doc("`Engine` ve `Helper` var. `Engine.start()` çağrılır. `app.core` modülü.")], GRAPH, CLASSES)
    assert f == [] and cov == 1.0


def test_missing_class_method_and_module_are_errors():
    text = "`Ghost` sınıfı, `Engine.fly()` metodu, `app.nowhere` modülü."
    f, _ = check([doc(text)], GRAPH, CLASSES)
    errors = [x for x in f if x.level == "error"]
    assert len(errors) == 3 and any("Ghost" in x.message for x in errors)


def test_undocumented_class_is_warning_with_coverage():
    f, cov = check([doc("Sadece `Engine` anlatılır.")], GRAPH, CLASSES)
    assert [(x.level, x.rule) for x in f] == [("warning", "code-undocumented")]
    assert cov == 0.5


def test_code_blocks_member_refs_and_ignore():
    text = "```\n`Ghost`\n```\n\n`app.core.run_it()` üye sayılır. `Mystery` harici."
    f, _ = check([doc(text + " `Engine` `Helper`")], GRAPH, CLASSES, ignore=["Mystery"])
    assert f == []


def test_repo_documents_itself_consistently():
    root = Path(__file__).parent.parent
    from docsagent.adapters import load_docs
    f, cov = check(load_docs(root / "docs"), build_graph(root), build_classes(root))
    assert f == [] and cov == 1.0


def test_inherited_methods_and_file_names_are_not_errors():
    classes = [ClassInfo("app.core", "Base", [], ["run"]), ClassInfo("app.core", "Child", ["Base"], [])]
    text = "`Child.run()` miras alınır. Ayar dosyası `app.toml`. `Base` ve `Child`."
    assert check([doc(text)], GRAPH, classes)[0] == []


def test_builtins_and_package_exports_are_not_errors():
    text = "`RuntimeError` fırlatılır. `app.helper_fn()` paketten çağrılır."
    f, _ = check([doc(text + " `Engine` `Helper`")], GRAPH, CLASSES, exports={"app": {"helper_fn"}})
    assert f == []
