"""A janela "Como funcionamos?" não pode se descolar do software."""

import importlib
from pathlib import Path

from motorlab.ui.explicacoes import SECTIONS

TESTS_DIR = Path(__file__).resolve().parent
EXPECTED = {
    "convencoes",
    "escorregamento",
    "circuito",
    "thevenin",
    "perdas",
    "carga",
    "partida",
    "ensaios",
    "estimador",
    "refino",
    "limites",
    "auditoria",
}


def resolve(ref: str):
    module_name, _, attr_path = ref.partition(":")
    obj = importlib.import_module(module_name)
    for part in attr_path.split("."):
        obj = getattr(obj, part)
    return obj


def test_all_expected_topics_are_present_and_unique():
    ids = [s.id for s in SECTIONS]
    assert len(ids) == len(set(ids))
    assert set(ids) == EXPECTED


def test_every_section_is_complete():
    for s in SECTIONS:
        assert s.title.strip() and len(s.intro.strip()) > 80, s.id
        assert s.code, f"{s.id}: sem referência de código"
        assert s.tests, f"{s.id}: sem teste que proteja a explicação"


def test_every_code_reference_resolves():
    for s in SECTIONS:
        for ref in s.code:
            assert resolve(ref) is not None, f"{s.id}: {ref}"


def test_every_cited_test_exists():
    for s in SECTIONS:
        for ref in s.tests:
            filename, _, name = ref.partition("::")
            path = TESTS_DIR / filename
            assert path.exists(), f"{s.id}: arquivo {filename} não existe"
            assert f"def {name}(" in path.read_text(encoding="utf-8"), f"{s.id}: {ref}"


def test_latex_is_balanced_and_has_no_accents_in_math_mode():
    for s in SECTIONS:
        for eq in s.equations:
            tex = eq.latex
            assert tex.count("{") == tex.count("}"), f"{s.id}: chaves desbalanceadas em {eq.label}"
            assert tex.count(r"\left") == tex.count(r"\right"), (
                f"{s.id}: \\left/\\right em {eq.label}"
            )
            assert all(ord(c) < 128 for c in tex), f"{s.id}: caractere não ASCII em {eq.label}"


def test_key_equations_are_documented():
    text = "\n".join(eq.latex for s in SECTIONS for eq in s.equations)
    for fragment in (
        r"V_{Th}",
        r"s_{max}",
        r"T_{max}",
        r"P_{ag}",
        r"\eta",
        r"Y_2",
        r"X_{RB}",
        r"\rho(r)",
    ):
        assert fragment in text, fragment
